"""五问一线法（本项目提出的方法）：先保底、再择优、后省心。

每到一个决定点（一件事做完、一个时间块开始、来了新事务、余量告急），按四步回答“现在做哪件”：
  1 止损  余量账上有检查点破产 → 放弃“值/量”最低的那件硬事务，直到账面可行；
  2 倒排  用保守期限（期限 − 缓冲）从队尾往前排，能垫底的里密度最低者垫底 → 得到“一线”；
  3 配位  取线的前缀装满今天 → 今天之内，把更好的精力留给更费力的事；
  4 守恒  只有“余量付得起”的事才上今日清单（硬约束用掩码），付不起就先做最早的硬期限。
"""
from wuwen import tools
from wuwen.kernel import Method
from wuwen.tools import INF

MANIFEST = dict(name="五问一线法", ver="1.0", desc="本项目提出的方法：余量账保底 → 倒排择优 → 今日配位")


def off(st, step):
    """消融开关：subject.x["off"] 里列出要关掉的步骤（止损 / 倒排 / 配位），做实验时用。"""
    return step in st.subject.x.get("off", ())


def triage(st):
    """止损：返回决定不再保底的硬事务 id。"""

    def build():
        if off(st, "止损"):
            return frozenset()
        byid = {t.id: t for t in st.everyone}
        origins = [t for t in st.everyone if t.hard and t.D is not None]

        def family(i, seen):  # 一件硬事务连同它的全部前置
            seen.add(i)
            for a in byid[i].deps:
                if a in byid and a not in seen:
                    family(a, seen)
            return seen

        drop = frozenset()
        while True:
            rows = st.ledger(drop)[0]
            bad = next((n for n, r in enumerate(rows) if r["raw"] < 0), None)
            if bad is None:
                return drop
            keys = {r["key"] for r in rows[: bad + 1]}
            load = {o.id: sum(byid[i].hat for i in family(o.id, set()) & keys) for o in origins if o.id not in drop}
            cands = [o for o in origins if load.get(o.id)]
            if not cands:
                return drop
            drop |= {min(cands, key=lambda o: (o.v / load[o.id], -st.raw(o), -o.idx)).id}

    return st.memo("triage", build)


def line(st, trace=None):
    """一线：这条时间线上所有已知事务的推荐顺序。trace 给一个列表，就记下倒排的每一步（给视图讲解用）。"""

    def build():
        ks, drop = st.known, triage(st)
        ids = [t.id for t in ks]
        v = {t.id: t.v for t in ks}
        p = {t.id: t.hat for t in ks}
        eff = {r["key"]: r["eff"] for r in st.ledger(drop)[0]}
        Dh = {i: eff.get(i, INF) for i in ids}
        Ds = {i: st.until(t, drop=drop) for i, t in zip(ids, ks)}
        pred = {t.id: [a for a in t.deps if a in v] for t in ks}
        succ = {i: [j for j in st.succ.get(i, ()) if j in v] for i in ids}
        if off(st, "倒排"):  # 对照：只按期限先后排（截止优先 + 缓冲）
            return sorted(tools.topo(ids, pred), key=lambda i: min(Dh[i], Ds[i]))
        return tools.backward_order(ids, v, p, Dh, Ds, pred, succ, trace)

    return build() if trace is not None else st.memo("line", build)


def leeway(st):
    """线上富余：现在先做某件事，最多能做几格，而不让线上排在它前面的事误了（线本来守得住的）期限。"""

    def build():
        drop, byid = triage(st), {t.id: t for t in st.known}
        out, P, low = {}, 0.0, INF
        for i in line(st):
            out[i] = low
            P += byid[i].hat
            gap = st.until(byid[i], drop=drop) - P
            if gap >= 0:  # 线已经放弃的软期限不再拦人
                low = min(low, gap)
        return out

    return st.memo("leeway", build)


class WuWen(Method):
    id = "wuwen"
    name = "五问一线法"
    desc = "余量账保底 → 倒排择优 → 今日配位。本项目提出的方法。"
    spec = dict(升="五问全读：值 限 量 力 依", 筛="止损 + 余量守恒（掩码）", 排="倒排：能垫底的里密度最低者垫底", 放="今日前缀内按精力配位，在手不过限", 馈="校准系数、缓冲、错配率")

    def rank(self, st):
        drop, order = triage(st), line(st)
        pos = {i: n for n, i in enumerate(order)}
        byid = {t.id: t for t in st.known}
        ready = sorted(st.cands, key=lambda t: pos[t.id])
        # 配位：沿线分层取件装满今天，再把“力”从高到低的工作配给“精力”从高到低的格
        slots, E = st.energy_left(), st.slot.energy
        take = tools.allot(order, {i: t.hat for i, t in byid.items()}, {i: t.e for i, t in byid.items()}, slots)
        lo = sum(n for e, n in slots.items() if e > E)  # 今天后面还有这么多更好的格：最费力的这些工作留给它们
        hi, acc, here, below, above = lo + slots[E], 0.0, [], [], []
        for i in sorted(take, key=lambda i: (-byid[i].e, pos[i])):
            (above if acc + take[i] <= lo else below if acc >= hi else here).append(byid[i])
            acc += take[i]
        prefer = ready if off(st, "配位") else [t for t in here + below + above[::-1] if t in st.cands]
        started = [t for t in st.known if t.began is not None]
        if len(started) >= st.subject.wip:  # 在手已满：先收尾，不开新的
            prefer = [t for t in prefer if t.began is not None] or [t for t in ready if t.began is not None] or prefer
        block, free = st.left_block(), leeway(st)
        safe = [t for t in prefer if min(st.room(t, drop), free[t.id]) >= min(t.hat, block)]
        if safe:
            first = safe[0]
            st.note = "择优：线上最靠前" if first is ready[0] else "配位：此刻精力 %d，它的力是 %d" % (st.slot.energy, first.e)
            return safe
        some = [t for t in ready if min(st.room(t, drop), free[t.id]) >= 1]
        if some:
            st.note = "择优：余量只够先做一段"
            return some[:1]
        Dh = st.horizon(drop)[0]
        st.note = "保底：余量不够付别的，先做最早的硬期限"
        return sorted(ready, key=lambda t: (Dh[t.id], pos[t.id]))[:1]

    def interrupt(self, st):
        """保底插队：再做一格就会伤到某个硬期限时，停下来重新决定。"""
        return st.room(st.current, triage(st)) < 1


CARD = """五问一线法 · 速查卡（可以抄在本子的第一页）

五问：把一行待办升成一个向量
  ① 为了啥　→ 值 v（0～9；项目的中间步骤填 0，值记在最后一步）
  ② 何时止　→ 限 D（硬期限 / 软期限 / 定时）
  ③ 要多久　→ 量 p（几格；估不出来就拆小）
  ④ 费多大劲 → 力 e（1 机械 / 2 一般 / 3 深度）
  ⑤ 靠啥　　→ 依（前置事务、情境）

一线：每到决定点（做完一件 / 新的一块时间开始 / 来了新事 / 余量告急）做四步
  1 止损　余量账上有负数 → 放弃“值 ÷ 量”最低的硬事务，直到账面转正
  2 倒排　从最后一个位置往前排：能垫底的事里，密度（值 ÷ 量）最低的垫底
  3 配位　今天要做的事里，最费力的配给精力最好的格
  4 守恒　做没有期限的事，花的格数不超过“最小净余量”

三张表
  余量账　　净余量 = 截止前可用格 D − 累计量 P − 缓冲 B，其中 B = z · s · √(Σ量²)
  一线　　　推荐的先后顺序
  今日清单　今天每一格做什么（照着做，不再临时决定）

三条原则：先保底，再择优，后省心。
每周复盘：校准系数 κ = Σ实际 ÷ Σ估计；错配率 = ½ Σ|目标占比 − 时间占比|。
"""


def card(app):
    """菜单命令：弹出速查卡。"""
    import tkinter as tk

    win = tk.Toplevel(app.root)
    win.title("五问一线法 · 速查卡")
    text = tk.Text(win, width=78, height=26, font=app.font, padx=14, pady=10, relief="flat")
    text.insert("1.0", CARD)
    text.config(state="disabled")
    text.pack(fill="both", expand=True)
    return win


def register(api):
    api.add_method(WuWen())
    api.add_command("card", "五问一线法速查卡", card)
