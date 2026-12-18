"""数学工具箱：每个函数对应理论 PDF 里的一个公式，都是纯函数，都能用纸笔照着算。"""
from __future__ import annotations

import math
from statistics import pstdev

INF = float("inf")


# ---------- 工具二：密度 ----------
def density(v, p):
    """密度 ρ = 值 / 量：每投入一格能兑现多少价值。"""
    return v / p if p > 0 else 0.0


def bundle(i, v, p, nbr, alive, pick):
    """捆绑密度：沿依赖链把事务捆成一串再算密度。
    nbr 取后继表、pick=max：带着后继算（首步不该因为“自己不值钱”被搁置）；
    nbr 取前置表、pick=min：带着前置算（倒排时用）。"""
    best, stack, n = density(v[i], p[i]), [(i, v[i], p[i])], 0
    while stack and n < 2000:  # shortcut: 只沿单条链捆绑并限 2000 步，依赖图很大很密时改用最大密度闭包
        j, V, P = stack.pop()
        n += 1
        best = pick(best, density(V, P))
        stack.extend((a, V + v[a], P + p[a]) for a in nbr.get(j, ()) if a in alive)
    return best


# ---------- 工具三：余量账 ----------
def cal(p, kappa=1.0):
    """校准：估计量 × 校准系数，四舍五入，至少 1 格。"""
    return max(1, math.floor(kappa * p + 0.5))


def buffer(ps, z=1.65, spread=0.3):
    """汇集缓冲 B = z·s·√(Σp²)：把每件事的摆动汇到一起，只需按“平方和开根”留一份。"""
    if z <= 0 or spread <= 0 or not ps:
        return 0
    return math.ceil(z * spread * math.sqrt(sum(x * x for x in ps)) - 1e-9)


def ledger(items, z=0.0, spread=0.0):
    """余量账：硬事务按期限排队，逐个检查“累计量 ≤ 截止前可用格”。
    items = [(名, D 截止前可用格, p 量)]，返回 (行, 最小净余量)。
    每行：P 累计量，raw 毛余量 = D − P，B 缓冲，S 净余量 = raw − B，eff 让出缓冲后的保守期限。"""
    rows, P, ps = [], 0.0, []
    for key, D, p in sorted(items, key=lambda x: x[1]):
        P += p
        ps.append(p)
        B = buffer(ps, z, spread)
        raw = D - P
        rows.append(dict(key=key, D=D, p=p, P=P, raw=raw, B=B, S=raw - B, eff=D - min(B, max(0, raw))))
    return rows, min((r["S"] for r in rows), default=INF)


def backprop(ids, D, p, succ):
    """期限回传：前置事务的期限 ≤ 后继的期限 − 后继的量。"""
    out = dict(D)
    for _ in range(len(ids) + 1):  # 无环时至多 n 轮收敛；有环也不会死循环
        changed = False
        for i in ids:
            for j in succ.get(i, ()):
                if j in out and out[j] - p[j] < out[i]:
                    out[i], changed = out[j] - p[j], True
        if not changed:
            break
    return out


# ---------- 工具四：倒排 ----------
def backward_order(ids, v, p, Dh, Ds, pred, succ, trace=None):
    """倒排：从队尾往前排。每一步，在“放到最后也没事”的事务里，把最不划算的那件放到当前队尾。
    “没事” = 它的后继都已排在后面，且它的期限不早于当前总量 P。Dh 硬期限、Ds 软期限（没有就是 INF）。
    trace 给一个列表，就把每一步的 (P, 能垫底的, 选中的) 记下来。"""
    left, P, out = set(ids), sum(p[i] for i in ids), []
    idx = {i: n for n, i in enumerate(ids)}
    while left:
        tails = [i for i in left if not any(j in left for j in succ.get(i, ()))] or list(left)
        ok = [i for i in tails if Dh[i] >= P and Ds[i] >= P]
        ok = ok or [i for i in tails if Dh[i] >= P]  # 软期限守不住，就先放弃软期限
        ok = ok or [max(tails, key=lambda i: (Dh[i], Ds[i]))]  # 硬期限也守不住：让期限最晚的垫底
        last = min(ok, key=lambda i: (bundle(i, v, p, pred, left, min), -Dh[i], -idx[i]))
        if trace is not None:
            trace.append((P, sorted(ok, key=idx.get), last))
        out.append(last)
        left.remove(last)
        P -= p[last]
    return out[::-1]


def optimum(ids, v, p, Dh, pred):
    """穷举对照（子集动态规划）：守住硬期限的前提下，Σ v·C 最小的顺序。只用于 n ≤ 15 的检验。"""
    n, pos = len(ids), {i: k for k, i in enumerate(ids)}
    full = 1 << n
    P = [0.0] * full
    for S in range(1, full):
        low = S & -S
        P[S] = P[S ^ low] + p[ids[low.bit_length() - 1]]
    need = [sum(1 << pos[a] for a in pred.get(i, ()) if a in pos) for i in ids]
    best, arg = [INF] * full, [-1] * full
    best[0] = 0.0
    for S in range(full):
        if best[S] == INF:
            continue
        for k in range(n):
            bit = 1 << k
            if S & bit or (need[k] & S) != need[k]:
                continue
            C = P[S] + p[ids[k]]
            if C > Dh[ids[k]] + 1e-9:
                continue
            cost = best[S] + v[ids[k]] * C
            if cost < best[S | bit] - 1e-12:
                best[S | bit], arg[S | bit] = cost, k
    if best[-1] == INF:
        return None, INF
    order, S = [], full - 1
    while S:
        k = arg[S]
        order.append(ids[k])
        S ^= 1 << k
    return order[::-1], best[-1]


def cost(order, v, p):
    """加权等待 Σ v·C：每件事在完成之前，每一格都在“欠”它的价值。"""
    t = total = 0.0
    for i in order:
        t += p[i]
        total += v[i] * t
    return total


# ---------- 工具五：注意力 ----------
def softmax(scores, tau=1.0):
    """注意力权重：分数越高权重越大，总和为 1。温度 τ 越低越专注，τ→0 时全部权重给第一名。"""
    if not scores:
        return []
    m = max(scores)
    if tau <= 0:
        k = scores.index(m)
        return [1.0 if i == k else 0.0 for i in range(len(scores))]
    w = [math.exp((s - m) / tau) for s in scores]
    z = sum(w)
    return [x / z for x in w]


def n_eff(weights):
    """有效并行数 = 1 / Σa²：权重全给一件事是 1，平均分给 n 件事是 n。"""
    s = sum(x * x for x in weights)
    return 1.0 / s if s > 0 else 0.0


# ---------- 工具六：精力匹配 ----------
def match(energies, demands):
    """重排不等式：精力最高的格配最费力的事务。返回 [(格序号, 事务序号)]。"""
    es = sorted(range(len(energies)), key=lambda i: -energies[i])
    ds = sorted(range(len(demands)), key=lambda j: -demands[j])
    return list(zip(es, ds))


def allot(order, hat, e, slots):
    """分层取件：沿线往下取事，装满今天。slots = {精力档: 格数}。
    力为 L 的事只占“精力 ≥ L”的格（力 3 的累计不超过高能格数，力 ≥ 2 的累计不超过高 + 中能格数）；
    取不满，再不分档补满（宁可错配，不可空转）。返回 {id: 今天做几格}。"""
    levels = sorted(set(slots) | {e[i] for i in order})
    cap = {L: sum(n for E, n in slots.items() if E >= L) for L in levels}
    used = dict.fromkeys(levels, 0.0)  # used[L] = 已取的“力 ≥ L”的格数
    take = {}
    for i in order:
        mine = [L for L in levels if L <= e[i]]
        x = min([hat[i]] + [cap[L] - used[L] for L in mine])
        if x > 0:
            take[i] = x
            for L in mine:
                used[L] += x
    rest = sum(slots.values()) - sum(take.values())
    for i in order:
        if rest <= 0:
            break
        x = min(hat[i] - take.get(i, 0), rest)
        if x > 0:
            take[i] = take.get(i, 0) + x
            rest -= x
    return take


# ---------- 工具七：校准与对齐 ----------
def calibrate(pairs):
    """校准系数 κ = Σ实际 / Σ估计；摆幅 s = 各件比值的标准差（不足 5 件时返回 None）。"""
    est = sum(a for a, _ in pairs)
    kappa = sum(b for _, b in pairs) / est if est > 0 else 1.0
    ratios = [b / a for a, b in pairs if a > 0]
    return kappa, (pstdev(ratios) if len(ratios) >= 5 else None)


def share(d):
    """把一组非负数化成占比（和为 1）。"""
    total = sum(d.values())
    return {k: (x / total if total else 0.0) for k, x in d.items()}


def misalloc(goal, time):
    """错配率 = ½ Σ|目标占比 − 时间占比|：要挪动多大比例的时间，才能让时间分配与目标一致。"""
    g, t = share(goal), share(time)
    return 0.5 * sum(abs(g.get(k, 0.0) - t.get(k, 0.0)) for k in set(g) | set(t))


def angle(goal, time):
    """知行夹角：目标向量与时间向量的夹角（度）。0° 完全一致，90° 完全无关。"""
    keys = set(goal) | set(time)
    dot = sum(goal.get(k, 0.0) * time.get(k, 0.0) for k in keys)
    ng = math.sqrt(sum(x * x for x in goal.values()))
    nt = math.sqrt(sum(x * x for x in time.values()))
    if ng == 0 or nt == 0:
        return 90.0
    return math.degrees(math.acos(max(-1.0, min(1.0, dot / (ng * nt)))))


# ---------- 项目管理：关键路径 ----------
def topo(ids, pred):
    """拓扑排序（前置在前）；有环时把剩下的照原序接在后面。"""
    left, out = list(ids), []
    done = set()
    while left:
        ready = [i for i in left if all(a in done or a not in ids for a in pred.get(i, ()))]
        if not ready:
            out.extend(left)
            break
        out.extend(ready)
        done.update(ready)
        left = [i for i in left if i not in done]
    return out


def cpm(ids, p, pred, due=None, end=None):
    """关键路径法：返回 {id: (最早开始, 最早完成, 最晚开始, 最晚完成, 总时差)}。
    due 给出个别事务的期限；没有期限的事务最晚做到 end（缺省 = 工期，即最长路径的长度）。"""
    due = due or {}
    order = topo(ids, pred)
    ES, EF = {}, {}
    for i in order:
        ES[i] = max((EF[a] for a in pred.get(i, ()) if a in EF), default=0)
        EF[i] = ES[i] + p[i]
    T = max(max(EF.values(), default=0), end or 0)
    succ = {}
    for i in ids:
        for a in pred.get(i, ()):
            succ.setdefault(a, []).append(i)
    LS, LF = {}, {}
    for i in reversed(order):
        LF[i] = min([LS[j] for j in succ.get(i, ()) if j in LS] + [due.get(i, T)])
        LS[i] = LF[i] - p[i]
    return {i: (ES[i], EF[i], LS[i], LF[i], LS[i] - ES[i]) for i in order}


def pert(a, m, b):
    """PERT 三点估计：期望 (a+4m+b)/6，标准差 (b−a)/6。"""
    return (a + 4 * m + b) / 6, (b - a) / 6
