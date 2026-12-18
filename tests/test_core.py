"""核心检验：每条定理、每个工具、内核的每个承诺，各有一个可运行的检验。运行：python -m pytest tests -q"""
import datetime as dt
import random
import sys
from pathlib import Path
from statistics import pstdev

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from experiments import gen  # noqa: E402
from wuwen import tools  # noqa: E402
from wuwen.engine import Timeline, glance, simulate  # noqa: E402
from wuwen.kernel import Kernel, Workspace  # noqa: E402
from wuwen.model import Subject, Task  # noqa: E402
from wuwen.tools import INF  # noqa: E402

K = Kernel().load(ROOT / "extensions")


def scenario(id):
    return K.reg["scenario"][id]["fn"]()


def run(method, subject, tasks, cog=(), seed=0):
    tl = Timeline(subject)
    return simulate(K.methods[method], tl.bind(tasks), subject, tl, [K.cognitions[c] for c in cog], seed).r


def rand(rng, n, unit=False):
    ids = list(range(n))
    return ids, {i: rng.randint(0, 9) for i in ids}, {i: 1 if unit else rng.randint(1, 5) for i in ids}


# ---------- 工具 ----------
def test_smith_rule():
    """定理 1：没有期限和依赖时，按密度从大到小排，加权等待最小。"""
    rng = random.Random(1)
    for _ in range(100):
        ids, v, p = rand(rng, rng.randint(2, 8))
        free = dict.fromkeys(ids, INF)
        best = tools.optimum(ids, v, p, free, {})[1]
        assert tools.cost(sorted(ids, key=lambda i: -tools.density(v[i], p[i])), v, p) == pytest.approx(best)
        assert tools.cost(tools.backward_order(ids, v, p, free, free, {}, {}), v, p) == pytest.approx(best)


def test_backward_order_keeps_deadlines():
    """定理 4：只要期限守得住，倒排出来的顺序就守得住；每件事一样长时，它就是最优解。"""
    rng = random.Random(2)
    for case in range(300):
        unit = case % 2 == 0
        ids, v, p = rand(rng, rng.randint(2, 9), unit)
        order, t, D = ids[:], 0, {}
        rng.shuffle(order)
        for i in order:  # 随便排一个顺序，把其中一部分事的完成时刻（加一点富余）当作期限：一定守得住
            t += p[i]
            D[i] = t + rng.randint(0, 3) if rng.random() < 0.6 else INF
        line, t = tools.backward_order(ids, v, p, D, D, {}, {}), 0
        for i in line:
            t += p[i]
            assert t <= D[i]
        best, got = tools.optimum(ids, v, p, D, {})[1], tools.cost(line, v, p)
        assert got >= best - 1e-9
        if unit:
            assert got == pytest.approx(best)
        same = dict.fromkeys(ids, 5)  # 另一个特例（Smith 1956）：各件事的值都相等时，倒排也恰好是最优解
        assert tools.cost(tools.backward_order(ids, same, p, D, D, {}, {}), same, p) == pytest.approx(tools.optimum(ids, same, p, D, {})[1])


def test_backward_order_respects_dependencies():
    rng = random.Random(3)
    for _ in range(100):
        ids, v, p = rand(rng, rng.randint(3, 9))
        pred = {i: [a for a in ids[:k] if rng.random() < 0.3] for k, i in enumerate(ids)}
        succ = {}
        for i, before in pred.items():
            for a in before:
                succ.setdefault(a, []).append(i)
        free = dict.fromkeys(ids, INF)
        pos = {i: k for k, i in enumerate(tools.backward_order(ids, v, p, free, free, pred, succ))}
        assert all(pos[a] < pos[i] for i in ids for a in pred[i])


def test_conservation_law():
    """定理 3（余量守恒律）：先做别的事 x 格，只要 x 不超过“期限更早的检查点里最小的净余量”，账面就不破产；多一格就破产。"""
    rng, safe, broke = random.Random(4), 0, 0
    for _ in range(3000):
        items = [(i, rng.randint(3, 40), rng.randint(1, 6)) for i in range(rng.randint(2, 6))]
        rows, low = tools.ledger(items, 1.65, 0.3)
        if low < 0:
            continue
        key, D, p = rng.choice(items)
        room = min((r["S"] for r in rows if r["D"] < D), default=INF)

        def after(x):
            moved = [(i, d - x, q - x if i == key else q) for i, d, q in items]
            return tools.ledger([m for m in moved if m[2] > 0], 1.65, 0.3)[1]

        if min(p, room) >= 1:
            assert after(min(p, room)) >= 0
            safe += 1
        if room + 1 <= p:
            assert after(room + 1) < 0
            broke += 1
    assert safe > 300 and broke > 100


def test_pooled_buffer():
    """定理 2（汇集缓冲）：n 件同样大小的事，汇集后的缓冲只需逐件加垫总量的 1/√n。"""
    assert tools.buffer([], 1.65, 0.3) == 0
    assert tools.buffer([4], 1.65, 0.3) == 2  # 1.65 × 0.3 × 4 = 1.98 → 2
    assert tools.buffer([4] * 9, 1.65, 0.3) == 6  # 1.98 × √9 = 5.94 → 6；逐件加垫要 9 × 2 = 18
    rng = random.Random(5)
    for _ in range(200):
        ps = [rng.randint(1, 8) for _ in range(rng.randint(1, 8))]
        assert tools.buffer(ps[:-1]) <= tools.buffer(ps) <= sum(tools.buffer([x]) for x in ps)


def test_ledger_by_hand():
    """小林开局的余量账：和 PDF 里手算的那张表逐格相同。"""
    rows, low = tools.ledger([("f", 12, 3), ("e", 14, 4), ("g", 18, 3)], 1.65, 0.3)
    assert [(r["P"], r["raw"], r["B"], r["S"], r["eff"]) for r in rows] == [(3, 9, 2, 7, 10), (7, 7, 3, 4, 11), (10, 8, 3, 5, 15)]
    assert low == 4
    assert tools.backprop(["a1", "a2", "a3"], dict(a1=INF, a2=INF, a3=32), dict(a1=3, a2=5, a3=2), dict(a1=["a2"], a2=["a3"])) == dict(a1=25, a2=30, a3=32)


def test_attention():
    w = tools.softmax([3, 2, 1], 0.5)
    assert sum(w) == pytest.approx(1) and w[0] > w[1] > w[2]
    assert tools.softmax([3, 2, 1], 0) == [1, 0, 0]
    assert tools.n_eff([1, 0, 0]) == pytest.approx(1) and tools.n_eff([0.25] * 4) == pytest.approx(4)
    assert tools.n_eff(tools.softmax([3, 2, 1], 0.2)) < tools.n_eff(tools.softmax([3, 2, 1], 2))


def test_matching_follows_rearrangement_inequality():
    rng = random.Random(6)
    for _ in range(100):
        n = rng.randint(2, 7)
        E, F = [rng.randint(1, 3) for _ in range(n)], [rng.randint(1, 3) for _ in range(n)]
        perm = rng.sample(range(n), n)
        assert sum(E[i] * F[j] for i, j in tools.match(E, F)) >= sum(E[i] * F[perm[i]] for i in range(n))


def test_allot_fills_today_by_tiers():
    hat, e = dict(a=4, b=2, c=2, d=3), dict(a=3, b=1, c=2, d=2)
    # a 是深度工作，今天只有 2 个高能格；b 填低能格，c 填中能格；d 留给明天
    assert tools.allot(list("abcd"), hat, e, {3: 2, 2: 2, 1: 2}) == dict(a=2, b=2, c=2)
    assert tools.allot(["a"], hat, e, {3: 2, 1: 2}) == dict(a=4)  # 宁可错配，不可空转


def test_cpm_and_pert():
    p = dict(A=3, B=2, C=4, D=1, E=2)
    t = tools.cpm(list(p), p, dict(C=["A"], D=["B"], E=["C", "D"]))
    assert t["E"] == (7, 9, 7, 9, 0) and t["B"] == (0, 2, 4, 6, 4) and t["D"] == (2, 3, 6, 7, 4)
    assert [i for i in p if t[i][4] == 0] == ["A", "C", "E"]
    assert tools.cpm(list(p), p, {}, end=12)["A"] == (0, 3, 9, 12, 9)
    assert tools.pert(2, 4, 12) == (5, pytest.approx(10 / 6))


def test_alignment():
    goal = {"学业": 3, "健康": 1}
    assert tools.misalloc(goal, {"学业": 6, "健康": 2}) == pytest.approx(0)
    assert tools.misalloc(goal, {"学业": 2, "健康": 2}) == pytest.approx(0.25)
    assert tools.misalloc(goal, {"杂务": 5}) == pytest.approx(1)
    assert tools.angle(goal, {"学业": 6, "健康": 2}) == pytest.approx(0, abs=1e-4)
    assert tools.angle(goal, {"杂务": 5}) == pytest.approx(90)


def test_calibration():
    kappa, spread = tools.calibrate([(2, 3), (4, 6), (2, 3), (4, 5), (2, 4)])
    assert kappa == pytest.approx(21 / 14) and spread == pytest.approx(pstdev([1.5, 1.5, 1.5, 1.25, 2.0]))
    assert tools.calibrate([(2, 3)])[1] is None
    assert tools.cal(3, 1.5) == 5 and tools.cal(0.2) == 1


# ---------- 引擎 ----------
def test_timeline():
    s = Subject(blocks=[["08:00", 2, 3], ["14:00", 2, 2]], days=3)
    tl = Timeline(s, dt.date(2026, 3, 2))  # 周一
    assert len(tl.slots) == 12 and tl.per_day == 4
    assert tl.D("+0 09:00") == 2 and tl.D("+1 14:30") == 7 and tl.D("2026-03-04 23:00") == 12
    assert all(tl.D(tl.due_at(u)) == u for u in range(13))
    assert tl.span("+1 14:00", 2) == [6, 7]
    assert len(Timeline(Subject(blocks=s.blocks, days=7, off=[5, 6]), dt.date(2026, 3, 2)).slots) == 20


@pytest.mark.parametrize("sc", list(K.reg["scenario"]))
def test_every_method_gives_a_valid_plan(sc):
    """任何方法排出的计划都合法：定时的事在它的时刻，前置做完才开工，每件事恰好占它的量。"""
    ws = scenario(sc)
    tl = ws.timeline()
    for mid in K.methods:
        plan = K.plan(ws, mid, tl=tl)
        used = {}
        for lane in plan.lanes:
            for u, i in enumerate(plan.assign[lane]):
                if i is not None:
                    used.setdefault(i, []).append(u)
        for i, t in plan.tasks.items():
            if t.anchor:
                assert used[i] == t.F
            elif t.C is not None:
                assert len(used[i]) == t.p and used[i][-1] + 1 == t.C, (mid, i)
                assert all(plan.tasks[a].C <= used[i][0] for a in t.deps), (mid, i)
    assert K.plan(ws, "wuwen", tl=tl).r["done"] == 1 and K.plan(ws, "wuwen", tl=tl).r["late"] == []


def test_method_vectors():
    ws = scenario("xiaolin")
    first = lambda mid: next(i for i in K.plan(ws, mid).assign["我"] if i)  # noqa: E731
    assert first("list") == "a1"  # 清单法 = 零向量：照写下的顺序
    assert first("edf") == "f"  # 最早到期的是高数作业
    assert first("spt") in ("h", "i")  # 最短的是一格的小事
    assert first("wspt") == "i"  # 密度最高：给家里打电话（值 4 / 量 1）


def test_ledger_at_a_glance():
    ws = scenario("xiaolin")
    rows, low = glance(ws.tasks, ws.subject, ws.timeline()).ledger()
    assert [r["key"] for r in rows] == ["f", "e", "g", "a1", "h", "a2", "a3"] and low == 4


def test_inbox_items_wait_for_the_five_questions():
    ws = scenario("xiaolin")
    ws.tasks.append(Task(id="z", name="突然想到的事", inbox=True))
    assert "z" not in K.plan(ws, "wuwen").tasks


# ---------- 五问一线法 ----------
@pytest.mark.parametrize("kind", ["student", "project"])
def test_guarantee_theorem(kind):
    """定理 5（保底）：开始时毛余量非负、估计准确、没有新事务 → 五问一线守住全部硬期限。"""
    rng = random.Random(11)
    for _ in range(40):
        s, ts = gen.instance(kind, rng)
        assert run("wuwen", s, ts)["late"] == []


def test_wuwen_against_deadline_first():
    """同样守住全部硬期限，五问一线把价值兑现得更早、精力用得更对；临时来事也大多接得住。"""
    rng, w, e = random.Random(12), [], []
    for kind in ("student", "office"):
        for _ in range(30):
            s, ts = gen.instance(kind, rng)
            w.append(run("wuwen", s, ts))
            e.append(run("edf", s, ts))
    mean = lambda rs, k: sum(r[k] for r in rs) / len(rs)  # noqa: E731
    assert mean(w, "hard") >= 0.99 and mean(w, "soft") >= mean(e, "soft") - 0.02
    assert mean(w, "early") > mean(e, "early") + 0.05 and mean(w, "fit") > mean(e, "fit") + 0.05


def test_triage_under_overload():
    """超载时止损：放弃最不值的那件，守住其余，比“谁先到期先做谁”的连环迟到强。"""
    rng, w, e = random.Random(13), 0, 0
    for _ in range(40):
        s, ts = gen.instance("overload", rng)
        w += run("wuwen", s, ts)["hard"]
        e += run("edf", s, ts)["hard"]
    assert w > e + 4


def test_focus_beats_juggling():
    """定理 6（专注不亏）：同样的事、同样的时间，轮流做不会让加权等待更小；有切换损耗时更糟。"""
    rng = random.Random(14)
    s = Subject(blocks=[["08:00", 8, 2]], days=6)
    for _ in range(30):
        ts = [Task(id="t%d" % i, name="", v=rng.randint(1, 9), p=rng.randint(2, 6)) for i in range(6)]
        focus, juggle = run("wspt", s, ts)["wait"], run("juggle", s, ts)["wait"]
        assert focus <= juggle <= run("juggle", s, ts, ["switch"])["wait"]


def test_no_wandering_at_zero_temperature():
    ws = scenario("xiaolin")
    ws.subject.tau = 0
    assert K.plan(ws, "wuwen").assign == K.plan(ws, "wuwen", cog=["wander"], seed=3).assign


# ---------- 内核 ----------
def test_extensions_load():
    assert all(e["ok"] for e in K.exts), [e["error"] for e in K.exts if not e["ok"]]
    assert {"wuwen", "list", "edf", "quadrant", "gtd", "cpm", "kanban"} <= set(K.methods)
    assert all(m.spec.keys() == {"升", "筛", "排", "放", "馈"} for m in K.methods.values())


def test_bad_extension_is_isolated(tmp_path):
    (tmp_path / "a_bad.py").write_text("def register(api):\n    api.add_scenario('ghost', '幽灵', dict)\n    raise RuntimeError('坏扩展')\n", encoding="utf-8")
    (tmp_path / "b_good.py").write_text("MANIFEST = dict(name='好扩展')\n\ndef register(api):\n    api.add_scenario('ok', '正常', dict)\n", encoding="utf-8")
    (tmp_path / "c_off.py").write_text("def register(api):\n    api.add_scenario('off', '停用', dict)\n", encoding="utf-8")
    bad, good, off = Kernel().load(tmp_path, disabled=["c_off"]).exts
    assert not bad["ok"] and "坏扩展" in bad["error"] and good["ok"] and good["name"] == "好扩展" and not off["enabled"]
    assert set(Kernel().load(tmp_path, disabled=["c_off"]).reg["scenario"]) == {"ok"}


def test_workspace_roundtrip_and_calibration(tmp_path):
    ws = scenario("xiaolin")
    ws.save(tmp_path / "w.json")
    again = Workspace.load(tmp_path / "w.json")
    assert [t.to_dict() for t in again.tasks] == [t.to_dict() for t in ws.tasks]
    assert again.subject.to_dict() == ws.subject.to_dict()
    for i, actual in (("f", 5), ("e", 6), ("g", 4)):  # 三件事都比估计多花了时间：10 格估成了 15 格
        again.complete(again.get(i), actual)
    assert again.subject.kappa == 1.5 and len(again.log) == 3 and all(again.get(i).done for i in "feg")


def test_timeline_grows_to_cover_deadlines():
    ws = Workspace(subject=Subject(days=3), tasks=[Task(id="a", name="远期", due="+10 17:00", hard=True)], fromnow=False)
    assert ws.timeline().slots[-1].day == 10 and ws.tasks[0].D is not None


def test_fixed_outside_and_partial_free_blocks():
    """定时事务可落在自由时间之外或部分重叠：不占多余自由格、正确解锁后继、重叠自排自动避让。"""
    s = Subject(blocks=[["08:00", 4, 3], ["14:00", 4, 2]], days=1)  # 08:00-10:00 (0..3), 14:00-16:00 (4..7)
    tasks = [
        Task(id="cls", name="高数课", v=3, p=3, fixed="+0 10:00", fixed_end="11:30"),  # 全在自由时间外
        Task(id="mtg", name="短会", v=2, p=2, fixed="+0 13:30", fixed_end="14:30"),  # 半重叠：只占 14:00 那 1 格（slot 4）
        Task(id="hw", name="课后作业", v=5, p=2, deps=["cls"]),  # 依赖高数课，必须等 11:30 后（且避开 14:00-14:30）
        Task(id="pre", name="预习", v=4, p=2),
    ]
    tl = Timeline(s, dt.date(2026, 3, 2))
    tl.bind(tasks)
    assert tasks[0].F == [] and tasks[1].F == [4]
    plan = simulate(K.methods["wuwen"], tasks, s, tl)
    assert plan.assign["我"][4] == "mtg"
    hw_slots = [u for u, i in enumerate(plan.assign["我"]) if i == "hw"]
    assert hw_slots == [5, 6]  # 跳过上午自由格和 14:00 会议重叠格，14:30 开工
    assert [u for u, i in enumerate(plan.assign["我"]) if i == "pre"] == [0, 1]


def test_fixed_conflict_detection():
    from wuwen.engine import fixed_conflicts

    s = Subject(blocks=[["08:00", 2, 3]], days=1, lanes=["甲", "乙"])
    a = Task(id="a", name="课1", fixed="+0 10:00", fixed_end="11:30", who="甲")
    b = Task(id="b", name="课2", fixed="+0 11:00", fixed_end="12:00", who="甲")
    c = Task(id="c", name="课3", fixed="+0 11:00", fixed_end="12:00", who="乙")
    tl = Timeline(s, dt.date(2026, 3, 2))
    tl.bind([a, b, c])
    assert fixed_conflicts([a, b, c], s.lanes) == [(a, b)]


def test_complete_reopen_and_review_roundtrip(tmp_path):
    ws = scenario("xiaolin")
    f, k = ws.get("f"), ws.get("k")
    ws.complete(f, 5, note="第一遍推导卡壳")
    ws.complete(k, k.p, calibrate=False, note="准时完成")
    assert f.done and f.p0 == 3 and f.spent == 5 and f.done_at and f.done_note == "第一遍推导卡壳"
    assert k.done and k.p == 2 and ws.log[-1]["est"] == 0 and ws.log[-1]["note"] == "准时完成"
    ws.update_review(f, actual=4, note="复查：实际 4 格")
    assert f.spent == 4 and ws.log[0]["act"] == 4 and ws.log[0]["note"] == "复查：实际 4 格"
    ws.save(tmp_path / "r.json")
    loaded = Workspace.load(tmp_path / "r.json")
    assert loaded.get("f").done_note == "复查：实际 4 格" and loaded.get("f").done_at == f.done_at
    loaded.reopen(loaded.get("f"))
    assert not loaded.get("f").done and loaded.get("f").p == 3 and len(loaded.log) == 1
    loaded.reopen(loaded.get("k"))
    assert not loaded.get("k").done and loaded.get("k").p == 2 and len(loaded.log) == 0

