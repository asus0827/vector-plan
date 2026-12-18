"""全部实验：python experiments/run_all.py [规模]。规模 1 = 正式（几分钟），0.1 = 快速自检。
结果写进 experiments/results.json（理论 PDF 里的每个数字都从这里读），图由 figures.py 画进 docs/fig/。"""
import copy
import json
import math
import random
import sys
import time
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments import figures, gen  # noqa: E402
from wuwen import tools  # noqa: E402
from wuwen.engine import Timeline, glance, simulate  # noqa: E402
from wuwen.kernel import Kernel, Linear  # noqa: E402
from wuwen.model import Subject, Task  # noqa: E402
from wuwen.tools import INF  # noqa: E402

K = Kernel().load(ROOT / "extensions", disabled=("x02_example",))  # 扩展样板里的方法不参加实验
M, COG = K.methods, K.cognitions
SCALE = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
KEYS = ("hard", "kept", "soft", "early", "fit", "sw", "span")
Fallacy = type(COG["fallacy"])


def n(count):
    return max(10, int(count * SCALE))


def cases(kind, count, seed):
    rng = random.Random(seed)
    for j in range(count):
        yield (j,) + gen.instance(kind, rng)


def sim(method, s, ts, cog=(), seed=0, **change):
    """执行一次。change = 对主体的临时改动（z、kappa、tau、off ……）。"""
    s = copy.deepcopy(s)
    for key, val in change.items():
        if key == "off":
            s.x["off"] = val
        else:
            setattr(s, key, val)
    tl = Timeline(s)
    return simulate(method, tl.bind(ts), s, tl, cog, seed)


def go(*a, **k):
    plan = sim(*a, **k)
    ends = [t.C if t.C is not None else len(plan.slots) for t in plan.tasks.values() if not t.anchor]
    return dict(plan.r, kept=float(not plan.r["late"]), span=max(ends, default=0))


def avg(rows):
    return {k: round(fmean(r[k] for r in rows), 4) for k in KEYS}


def logbook(plan):
    """从一次试跑里抄出完成记录：(估计, 实际用了几格)。"""
    used = {}
    for lane in plan.lanes:
        for i in plan.assign[lane]:
            if i is not None:
                used[i] = used.get(i, 0) + 1
    return [(t.p, used[i]) for i, t in plan.tasks.items() if not t.anchor and t.C is not None and i in used]


def learn(kind, cog, seed, shape=lambda s: s):
    """先“过”30 周，用攒下的完成记录算校准系数和摆幅（复盘那一步）。"""
    pairs = []
    for j, s, ts in cases(kind, 30, seed):
        pairs += logbook(sim(M["wuwen"], shape(s), ts, cog, 9000 + j))
    kappa, spread = tools.calibrate(pairs)
    return round(kappa, 2), round(max(spread, 0.1), 2), pairs


# ---------- E1 方法擂台（纸面世界：估计准确、没有走神） ----------
def e1():
    out = {}
    for k, kind in enumerate(gen.KINDS):
        rows, clock = {m: [] for m in M}, dict.fromkeys(M, 0.0)
        for _, s, ts in cases(kind, n(300), 100 + k):
            for m in M:
                t0 = time.perf_counter()
                rows[m].append(go(M[m], s, ts))
                clock[m] += time.perf_counter() - t0
        out[kind] = {m: dict(avg(rows[m]), ms=round(1000 * clock[m] / len(rows[m]), 2)) for m in M}
    return out


def e1b():
    """倒排离“穷举最优”有多远：6～10 件事，一半带硬期限，四成带一条三步的依赖链。"""
    rng, names = random.Random(200), ("倒排", "截止优先", "密度优先")
    stat = {k: dict(feasible=0, exact=0, gaps=[]) for k in names}
    count = n(2000)
    for _ in range(count):
        ids = list(range(rng.randint(6, 10)))
        v, p, pred, succ = {i: rng.randint(0, 9) for i in ids}, {i: rng.randint(1, 5) for i in ids}, {}, {}
        if rng.random() < 0.4:
            a, b, c = rng.sample(ids, 3)
            pred, succ = {b: [a], c: [b]}, {a: [b], b: [c]}
        t, D = 0, {}
        for i in tools.topo(rng.sample(ids, len(ids)), pred):  # 随便一个合法顺序的完成时刻（加一点富余）当期限：一定守得住
            t += p[i]
            D[i] = t + rng.randint(0, 3) if rng.random() < 0.5 else INF
        best = tools.optimum(ids, v, p, D, pred)[1]
        Db = tools.backprop(ids, D, p, succ)
        greedy, left = [], set(ids)
        while left:  # 密度优先：能做的里面挑密度最高的，不看期限
            i = max((i for i in ids if i in left and all(a not in left for a in pred.get(i, ()))), key=lambda i: tools.density(v[i], p[i]))
            greedy.append(i)
            left.remove(i)
        orders = dict(zip(names, (tools.backward_order(ids, v, p, Db, Db, pred, succ), sorted(tools.topo(ids, pred), key=Db.get), greedy)))
        for name, order in orders.items():
            t, ok = 0, True
            for i in order:
                t += p[i]
                ok = ok and t <= D[i]
            if ok:
                gap = tools.cost(order, v, p) / best - 1 if best else 0.0
                stat[name]["feasible"] += 1
                stat[name]["exact"] += gap < 1e-9
                stat[name]["gaps"].append(gap)
    return {k: dict(feasible=round(s["feasible"] / count, 4), exact=round(s["exact"] / count, 4), gap=round(fmean(s["gaps"]), 4), worst=round(max(s["gaps"]), 4)) for k, s in stat.items()}


ABLATE = {"完整": {}, "去掉止损": dict(off=["止损"]), "去掉倒排": dict(off=["倒排"]), "去掉配位": dict(off=["配位"]), "去掉缓冲": dict(z=0)}


def e1c():
    out = {}
    for k, kind in enumerate(("student", "office", "overload")):
        rows = {a: [] for a in ABLATE}
        for _, s, ts in cases(kind, n(300), 300 + k):
            for a, change in ABLATE.items():
                rows[a].append(go(M["wuwen"], s, ts, **change))
        out[kind] = {a: avg(rows[a]) for a in ABLATE}
    return out


def e1d():
    """方法向量“密 + w·急”：w 从 0（密度优先）调到很大（趋近截止优先），看线性方法这一族能走到哪。场景与 E1 相同。"""
    arms = {"密 + %g 急" % w: Linear("mix", "混合", {"密": 1, "急": w}) for w in (0.5, 1, 2, 4, 8)}
    out = {}
    for k, kind in enumerate(gen.KINDS):
        rows = {a: [] for a in arms}
        for _, s, ts in cases(kind, n(300), 100 + k):
            for a, m in arms.items():
                rows[a].append(go(m, s, ts))
        out[kind] = {a: avg(rows[a]) for a in arms}
    ws = K.reg["scenario"]["xiaolin"]["fn"]()  # 同一族方法在贯穿算例上的表现
    ws.start = "2026-03-02"
    tl = ws.timeline()
    row = lambda r: dict(hard=round(r["hard"], 4), early=round(r["early"], 4), fit=round(r["fit"], 4), late=len(r["late"]))  # noqa: E731
    one = {a: row(simulate(m, ws.tasks, ws.subject, tl).r) for a, m in arms.items()}
    # 五问一线法在这个算例上为“缓冲”和“配位”各付了多少提前度
    for a, z, off in (("五问一线（不配位）", 1.65, ("配位",)), ("五问一线（z = 0）", 0, ()), ("五问一线（z = 0，不配位）", 0, ("配位",))):
        ws.subject.z, ws.subject.x["off"] = z, off
        one[a] = row(simulate(M["wuwen"], ws.tasks, ws.subject, tl).r)
    return dict(kinds=out, xiaolin=one)


# ---------- E2 缓冲（有噪声的世界：实际用时 = 估计 × 随机摆动） ----------
def e2a():
    """汇集缓冲给出的准时率，对照“每件事各自加垫”。"""
    rng, sigma, rows = random.Random(400), 0.3, []
    s = math.sqrt(math.exp(sigma**2) - 1)  # 对数正态摆动的标准差 ≈ 0.31
    trials = n(20000)
    for m in (1, 4, 9, 16):
        for z in (0, 0.5, 1, 1.65, 2.33):
            hit = pad = B = Q = 0
            for _ in range(trials):
                ps = [rng.randint(1, 6) for _ in range(m)]
                actual = sum(x * math.exp(rng.gauss(0, sigma) - sigma**2 / 2) for x in ps)
                b, q = z * s * math.sqrt(sum(x * x for x in ps)), z * s * sum(ps)
                hit, pad, B, Q = hit + (actual <= sum(ps) + b), pad + (actual <= sum(ps) + q), B + b, Q + q
            rows.append(dict(n=m, z=z, pooled=round(hit / trials, 4), padded=round(pad / trials, 4), B=round(B / trials, 2), Q=round(Q / trials, 2)))
    return dict(s=round(s, 3), rows=rows, phi={str(z): round(0.5 * (1 + math.erf(z / math.sqrt(2))), 4) for z in (0, 0.5, 1, 1.65, 2.33)})


ZS = (0, 0.5, 1, 1.65, 2.5, 4)


def e2b():
    """保费曲线：缓冲倍数 z 从 0 调到 4，保底率和提前度怎么此消彼长。估计没有偏差，只有摆动；先复盘 30 周得到校准系数和摆幅。"""
    noise, refs, out = [Fallacy(bias=1.0, sigma=0.3)], ("edf", "wspt", "list"), {}
    for k, kind in enumerate(("student", "office", "project")):
        kappa, spread, _ = learn(kind, noise, 520 + k)
        rows = {key: [] for key in ZS + refs}
        for j, s, ts in cases(kind, n(200), 500 + k):
            for z in ZS:
                rows[z].append(go(M["wuwen"], s, ts, noise, j, z=z, kappa=kappa, spread=spread))
            for m in refs:
                rows[m].append(go(M[m], s, ts, noise, j))
        out[kind] = dict(kappa=kappa, spread=spread, z={str(z): avg(rows[z]) for z in ZS}, ref={m: avg(rows[m]) for m in refs})
    return out


# ---------- E3 注意力 ----------
TAUS = (0, 0.3, 0.6, 1.0, 1.5, 2.5)


def e3a():
    """走神温度 τ 从 0 升到 2.5：只给看“安全的事”的清单（掩码），和给看全部的清单，谁更经得起走神。"""
    arms, out = ("wuwen", "edf", "kanban", "gtd", "ivylee", "list"), {}
    for k, kind in enumerate(("student", "office")):
        rows = {(m, t): [] for m in arms for t in TAUS}
        for j, s, ts in cases(kind, n(150), 600 + k):
            for m in arms:
                for t in TAUS:
                    rows[m, t].append(go(M[m], s, ts, [COG["wander"]], j, tau=t))
        out[kind] = {m: {str(t): avg(rows[m, t]) for t in TAUS} for m in arms}
    return out


def e3b():
    """专注对轮流：同样六件事，同时推进 1～4 件，切换损耗 0 或 1/3 格。"""
    rng, Juggle = random.Random(700), type(M["juggle"])
    arms = {1: M["wspt"], **{k: Juggle("juggle%d" % k, "", {"密": 1}, k=k) for k in (2, 3, 4)}}
    s, deltas = Subject(blocks=[["08:00", 8, 2]], days=6), (0, 0.33)
    rows = {(k, d): [] for k in arms for d in deltas}
    for j in range(n(200)):
        ts = [Task(id="t%d" % i, name="", v=rng.randint(1, 9), p=rng.randint(2, 6)) for i in range(6)]
        for k, m in arms.items():
            for d in deltas:
                rows[k, d].append(go(m, s, ts, [COG["switch"]], j, delta=d))
    return {str(k): {str(d): avg(rows[k, d]) for d in deltas} for k in arms}


# ---------- E4 校准（人总是低估：真实用时 = 估计 × 1.4 × 摆动） ----------
def roomy(extra):
    def shape(s):
        s = copy.deepcopy(s)
        s.blocks = [[b, k + extra, e] for b, k, e in s.blocks]  # 每个时间块多几格，让“按真实用时算”的负荷仍然排得下
        return s

    return shape


def e4():
    bias, out, pairs = [Fallacy(bias=1.4, sigma=0.3)], {}, []
    for k, (kind, extra) in enumerate((("student", 1), ("office", 3))):
        shape = roomy(extra)
        kappa, spread, pairs = learn(kind, bias, 800 + k, shape)
        arms = {"未校准": (M["wuwen"], {}), "只校准系数": (M["wuwen"], dict(kappa=kappa)), "系数和摆幅都校准": (M["wuwen"], dict(kappa=kappa, spread=spread)), "截止优先": (M["edf"], {}), "密度优先": (M["wspt"], {})}
        rows = {a: [] for a in arms}
        for j, s, ts in cases(kind, n(200), 810 + k):
            for a, (m, change) in arms.items():
                rows[a].append(go(m, shape(s), ts, bias, j, **change))
        out[kind] = dict(kappa=kappa, spread=spread, arms={a: avg(rows[a]) for a in arms})
    rng, conv = random.Random(820), []
    truth = tools.calibrate(pairs)[0]
    for m in (3, 5, 10, 20, 40):  # 记了 m 件事之后，校准系数离真值还差多少
        conv.append(dict(n=m, err=round(fmean(abs(tools.calibrate(rng.choices(pairs, k=m))[0] - truth) for _ in range(n(3000))), 4)))
    return dict(kinds=out, conv=conv, truth=round(truth, 3))


# ---------- E5 配位（精力有起伏的世界：精力低于事务所需的力时按比例降速） ----------
def e5():
    out = {}
    for k, kind in enumerate(("student", "office")):
        kappa, spread, _ = learn(kind, [COG["energy"]], 900 + k)
        rows = {a: [] for a in ("纸面·配位", "纸面·不配位", "实做·配位", "实做·不配位")}
        for j, s, ts in cases(kind, n(200), 910 + k):
            for world, cog, change in (("纸面", (), {}), ("实做", [COG["energy"]], dict(kappa=kappa, spread=spread))):
                rows[world + "·配位"].append(go(M["wuwen"], s, ts, cog, j, **change))
                rows[world + "·不配位"].append(go(M["wuwen"], s, ts, cog, j, off=["配位"], **change))
        out[kind] = dict(kappa=kappa, spread=spread, arms={a: avg(r) for a, r in rows.items()})
    return out


# ---------- E6 多条时间线：三人小组，期限从紧到松（只有一个示例，不是大样本） ----------
def e6():
    noise = [Fallacy(bias=1.0, sigma=0.3)]
    out = {}
    for label, days in (("紧", 5), ("中", 6), ("松", 7)):
        arms = {}
        for arm, m, z in (("五问一线", "wuwen", 1.65), ("五问一线（z = 0）", "wuwen", 0.0), ("截止优先", "edf", 1.65), ("关键路径法", "cpm", 1.65), ("看板", "kanban", 1.65), ("密度优先", "wspt", 1.65)):
            ws = K.reg["scenario"]["team"]["fn"]()
            ws.start, ws.subject.days, ws.subject.z = "2026-03-02", days, z
            ws.get("g8").due = "+%d 17:00" % (days - 1)
            tl = ws.timeline()
            paper = simulate(M[m], ws.tasks, ws.subject, tl).r
            noisy = [simulate(M[m], ws.tasks, ws.subject, tl, noise, j).r for j in range(n(300))]
            arms[arm] = dict(hard=paper["hard"], early=round(paper["early"], 4), kept=round(fmean(not r["late"] for r in noisy), 4), nearly=round(fmean(r["early"] for r in noisy), 4))
        out[label] = dict(days=days, D=tl.D(ws.get("g8").due), arms=arms)
    return out


# ---------- 贯穿算例：小林的一周（PDF 里手算的每一步都从这里取数，保证纸面和程序一致） ----------
def example():
    ws = K.reg["scenario"]["xiaolin"]["fn"]()
    ws.start = "2026-03-02"  # 固定从一个周一开始
    tl = ws.timeline()
    st = glance(ws.tasks, ws.subject, tl)
    wm = sys.modules["wuwen_ext_m01_wuwen"]
    trace = []
    order = wm.line(st, trace)
    fin = lambda x: None if x == INF else x  # noqa: E731
    plans = {}
    for m in M:
        plan = K.plan(ws, m, tl=tl)
        time_by_goal = {}
        for i in plan.assign["我"]:
            if i is not None:
                g = plan.tasks[i].goal
                time_by_goal[g] = time_by_goal.get(g, 0) + 1
        plans[m] = dict(grid=plan.assign["我"], why=plan.why, r={k: plan.r[k] for k in ("hard", "soft", "early", "fit", "sw", "late")},
                        C={i: t.C for i, t in plan.tasks.items()}, misalloc=round(tools.misalloc(ws.subject.goals, time_by_goal), 3), time=time_by_goal)
    return dict(
        tasks=[dict(t.to_dict(), D=t.D, F=t.F) for t in ws.tasks],
        slots=[dict(u=s.u, day=s.day, clock=s.clock, energy=s.energy) for s in tl.slots],
        goals=ws.subject.goals,
        ledger=st.ledger()[0],
        until={t.id: [fin(st.until(t, hard=True)), fin(st.until(t))] for t in st.everyone},
        rho={t.id: round(st.rho(t), 3) for t in st.everyone},
        line=order,
        trace=[dict(P=P, ok=ok, pick=pick) for P, ok, pick in trace],
        leeway={i: fin(x) for i, x in wm.leeway(st).items()},
        plans=plans,
    )


def main():
    t0, out = time.time(), dict(scale=SCALE, names={m: M[m].name for m in M}, spec={m: M[m].spec for m in M}, kinds=gen.KINDS)
    for name, fn in (("e1", e1), ("e1b", e1b), ("e1c", e1c), ("e1d", e1d), ("e2a", e2a), ("e2b", e2b), ("e3a", e3a), ("e3b", e3b), ("e4", e4), ("e5", e5), ("e6", e6), ("example", example)):
        t1 = time.time()
        out[name] = fn()
        print("%-8s %5.1f 秒" % (name, time.time() - t1), flush=True)
    path = ROOT / "experiments" / ("results.json" if SCALE >= 1 else "results_quick.json")
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    figures.draw(out, ROOT / "docs" / ("fig" if SCALE >= 1 else "fig_quick"))
    print("共 %.0f 秒 → %s" % (time.time() - t0, path))


if __name__ == "__main__":
    main()
