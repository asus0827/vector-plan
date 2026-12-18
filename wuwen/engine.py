"""按格推进引擎：把任何“方法”（现在该做哪件）沿时间线一格一格地执行，得到计划和结果向量。"""
from __future__ import annotations

import copy
import datetime as dt
import random
from dataclasses import dataclass, field

from . import tools
from .tools import INF


def _minutes(clock: str) -> int:
    parts = clock.strip().split(":")
    if len(parts) != 2:
        raise ValueError("时刻格式应为 HH:MM")
    h, m = int(parts[0]), int(parts[1])
    if not (0 <= m < 60 and (0 <= h <= 23 or (h == 24 and m == 0))):
        raise ValueError("时刻超出范围")
    return h * 60 + m


def has_clock(text: str) -> bool:
    """时间写法是否带了具体时刻（HH:MM）。"""
    _, sep, clock = text.strip().partition(" ")
    return bool(sep and clock.strip())


def format_fixed(fixed: str, fixed_end: str = "", p: float = 0.0, step: int = 30) -> str:
    """把定时开始/结束格式化成紧凑文本，如 '+2 14:00–15:30'。"""
    s = fixed.strip()
    if not s:
        return ""
    e = fixed_end.strip()
    if e:
        s_day, _, _ = s.partition(" ")
        e_day, sep, e_clock = e.partition(" ")
        if sep and e_day == s_day:
            return "%s–%s" % (s, e_clock.strip())
        return "%s–%s" % (s, e)
    if has_clock(s) and p > 0:
        try:
            _, _, clock = s.partition(" ")
            total = _minutes(clock) + round(p * step)
            if total <= 1440:
                return "%s–%02d:%02d" % ((s,) + divmod(total, 60))
        except ValueError:
            pass
    return s


@dataclass(frozen=True, kw_only=True)
class FixedWindow:
    """定时事务的真实起止窗口（独立于自由时间块）。"""

    start_day: int
    start_min: int
    end_day: int
    end_min: int
    date: dt.date

    @property
    def start_abs(self) -> int:
        return self.start_day * 1440 + self.start_min

    @property
    def end_abs(self) -> int:
        return self.end_day * 1440 + self.end_min

    def day_slices(self) -> list[tuple[int, int, int]]:
        """展开为 [(day, start_min, end_min), ...]，半开区间。"""
        if self.end_abs <= self.start_abs:
            return []
        out = []
        for d in range(self.start_day, self.end_day + 1):
            a = self.start_min if d == self.start_day else 0
            b = self.end_min if d == self.end_day else 1440
            if b > a:
                out.append((d, a, b))
        return out

    def overlaps(self, other: "FixedWindow") -> bool:
        return self.start_abs < other.end_abs and other.start_abs < self.end_abs


def fixed_conflicts(tasks, lanes: list[str] | None = None) -> list[tuple[object, object]]:
    """找出同一时间线上时间重叠的定时事务对（要求已绑定 W）。"""
    single = lanes is not None and len(lanes) == 1
    anchors = [t for t in tasks if not t.done and not t.inbox and t.fixed and getattr(t, "W", None) is not None]
    out = []
    for idx, a in enumerate(anchors):
        for b in anchors[idx + 1 :]:
            same_lane = single or (a.who == b.who and (a.who != "" or lanes is None))
            if same_lane and a.W.overlaps(b.W):
                out.append((a, b))
    return out


@dataclass
class Slot:
    u: int  # 全局可用格序号
    day: int
    clock: str
    minute: int
    energy: int  # 1 低 / 2 中 / 3 高
    first: bool  # 一个时间块的第一格：自然的“重新决定”点
    date: dt.date


class Timeline:
    """一线：把若干天的自由时段展开成一串可用格。只数可用格，期限就成了一个整数。"""

    def __init__(self, subject, start=None, days=None, clock="00:00"):
        self.start = start or dt.date.today()
        self.step = subject.slot_min
        self.slots: list[Slot] = []
        self.m0 = _minutes(clock)
        for day in range(days or subject.days):
            date = self.start + dt.timedelta(days=day)
            if date.weekday() in subject.off:
                continue
            for b_start, n, energy in subject.blocks:
                first = True
                for i in range(int(n)):
                    minute = _minutes(b_start) + i * self.step
                    if day == 0 and minute < self.m0:
                        continue
                    self.slots.append(Slot(len(self.slots), day, "%02d:%02d" % divmod(minute, 60), minute, int(energy), first, date))
                    first = False
        self.per_day = sum(int(n) for _, n, _ in subject.blocks) or 1

    def when(self, text):
        """把 "YYYY-MM-DD HH:MM" 或相对写法 "+2 17:00" 解析成 (第几天, 当天第几分钟)。"""
        day_s, _, clock = text.strip().partition(" ")
        day = int(day_s[1:]) if day_s.startswith("+") else (dt.date.fromisoformat(day_s) - self.start).days
        return day, (_minutes(clock) if clock.strip() else 24 * 60)

    def D(self, due):
        """期限 → 截止时刻之前还有几个可用格。"""
        mark = self.when(due)
        return sum(1 for s in self.slots if (s.day, s.minute + self.step) <= mark)

    def due_at(self, u):
        """反过来：哪个时刻之前恰好有 u 个可用格（写成相对写法）。"""
        if u <= 0:
            return "+0 00:00"
        s = self.slots[min(u, len(self.slots)) - 1]
        return "+%d %02d:%02d" % ((s.day,) + divmod(s.minute + self.step, 60))

    def fixed_window(self, fixed: str, p: float, fixed_end: str = "") -> FixedWindow | None:
        """定时起止 → 真实窗口（独立于自由时间块）。缺少开始时刻时返回 None。"""
        if not fixed or not has_clock(fixed):
            return None
        start_day, start_min = self.when(fixed)
        fe = (fixed_end or "").strip()
        if fe:
            if " " not in fe and ":" in fe and not fe.startswith("+"):
                end_day, end_min = start_day, _minutes(fe)
            else:
                if not has_clock(fe):
                    raise ValueError("定时结束必须写具体时刻")
                end_day, end_min = self.when(fe)
        else:
            total_end = start_min + round(p * self.step)
            if total_end <= 1440:
                end_day, end_min = start_day, total_end
            else:
                d_off, end_min = divmod(total_end, 1440)
                end_day = start_day + d_off
        return FixedWindow(
            start_day=start_day,
            start_min=start_min,
            end_day=end_day,
            end_min=end_min,
            date=self.start + dt.timedelta(days=start_day),
        )

    def span(self, fixed, p, fixed_end=""):
        """定时 → 它与自由时间块重叠、从而占用的可用格序号。"""
        w = self.fixed_window(fixed, p, fixed_end)
        if w is None or w.end_abs <= w.start_abs:
            return []
        a, b = w.start_abs, w.end_abs
        return [s.u for s in self.slots if s.day * 1440 + s.minute < b and s.day * 1440 + s.minute + self.step > a]

    def bind(self, tasks):
        """把事务上的日期写法折算成格与定时窗口。"""
        for t in tasks:
            if t.fixed:
                t.D = None
                try:
                    t.W = self.fixed_window(t.fixed, t.p, getattr(t, "fixed_end", ""))
                    t.F = self.span(t.fixed, t.p, getattr(t, "fixed_end", ""))
                except ValueError:
                    t.W, t.F = None, []
            else:
                t.W, t.F = None, None
                try:
                    t.D = self.D(t.due) if t.due else None
                except ValueError:
                    t.D = None
        return tasks


@dataclass
class Plan:
    """投影的结果：一条时间线上每一格做什么，以及由此算出的结果向量。"""

    method: str
    slots: list
    lanes: list
    assign: dict  # 时间线 → 每格所做事务的 id（None = 空着）
    tasks: dict  # id → 事务（带运行结果：C 完成于第几格末，began 开工于第几格）
    why: dict  # id → 为什么排在这里
    switches: int = 0
    r: dict = field(default_factory=dict)  # 结果向量


class State:
    """主体此刻的处境（注意力机制里的“查询”）：方法据此回答“现在做哪件”。"""

    def __init__(self, sim, u, lane, cands, current):
        self.sim, self.t, self.lane, self.cands, self.current = sim, u, lane, cands, current
        self.slot = sim.tl.slots[u]
        self.subject = sim.subject
        self.prev = sim.prev[lane]  # 上一格做的事务
        self.per_day = sim.tl.per_day
        self.succ = sim.succ
        self.note = ""  # 方法在这里写下“为什么选它”
        self._memo = {}

    def memo(self, key, fn):
        if key not in self._memo:
            self._memo[key] = fn()
        return self._memo[key]

    @property
    def everyone(self):
        """所有时间线上已知且未完成的事务（包括还被前置挡着的）。"""
        return self.memo("all", lambda: [t for t in self.sim.ts if t.C is None and t.r <= self.t])

    @property
    def known(self):
        """这条时间线上已知且未完成的事务。"""
        return self.memo("known", lambda: [t for t in self.everyone if t.who == self.lane])

    def _free(self, a, b, lane=None):
        f = self.sim.free[lane or self.lane]
        return f[b] - f[a]

    def raw(self, task):
        """这件事自己的期限离现在还有几个空闲格（没有期限是 INF）。"""
        if task.D is None:
            return INF
        return self._free(self.t, min(max(task.D, self.t), self.sim.U), task.who)

    def horizon(self, drop=frozenset()):
        """期限回传后，每件事离期限还有几个空闲格：返回 (只看硬期限, 看全部期限)。drop = 已决定不再保底的硬事务。"""

        def build():
            ks = self.everyone
            ids = [t.id for t in ks]
            p = {t.id: t.hat for t in ks}
            # shortcut: 跨时间线的依赖按“两条线空闲格相同”近似，各线定时安排差别很大时需逐线换算
            raw = {t.id: self.raw(t) for t in ks}
            hard = {t.id: (raw[t.id] if t.hard and t.id not in drop else INF) for t in ks}
            return tools.backprop(ids, hard, p, self.succ), tools.backprop(ids, raw, p, self.succ)

        return self.memo(("hz", drop), build)

    def until(self, task, hard=False, drop=frozenset()):
        """从现在到这件事（回传后的）期限，还有几个空闲的可用格。"""
        return self.horizon(drop)[0 if hard else 1][task.id]

    def ledger(self, drop=frozenset()):
        """此刻的余量账：这条时间线上的硬事务（含被硬期限回传到的前置）按期限排队。返回 (行, 最小净余量)。"""

        def build():
            Dh = self.horizon(drop)[0]
            items = [(t.id, Dh[t.id], t.hat) for t in self.known if Dh[t.id] < INF]
            return tools.ledger(items, self.subject.z, self.subject.spread)

        return self.memo(("ledger", drop), build)

    def room(self, task, drop=frozenset()):
        """现在做这件事，最多能做几格而不伤保底：期限比它早的各检查点里，最小的净余量。"""
        mine = self.horizon(drop)[0][task.id]
        return min((r["S"] for r in self.ledger(drop)[0] if r["D"] < mine), default=INF)

    def left_today(self):
        return self._free(self.t, self.sim.day_end[self.t])

    def left_block(self):
        return self._free(self.t, self.sim.block_end[self.t])

    def energy_left(self):
        """今天从现在起，各精力档还剩几个空闲格。"""
        held, slots, out = self.sim.held[self.lane], self.sim.tl.slots, {}
        for u in range(self.t, self.sim.day_end[self.t]):
            if u not in held:
                out[slots[u].energy] = out.get(slots[u].energy, 0) + 1
        return out

    def rho(self, task):
        """有效密度：带着后继捆绑算出的密度。"""

        def build():
            alive = {t.id: t for t in self.everyone}
            v = {i: t.v for i, t in alive.items()}
            p = {i: t.hat for i, t in alive.items()}
            return {i: tools.bundle(i, v, p, self.succ, alive, max) for i in alive}

        return self.memo("rho", build)[task.id]


class _Sim:
    def __init__(self, method, tasks, subject, tl, cog=(), seed=0, probe=None):
        self.method, self.subject, self.tl, self.cog, self.probe = method, subject, tl, list(cog), probe
        self.rng = random.Random(seed)
        self.U = len(tl.slots)
        self.lanes = list(subject.lanes) or ["我"]
        self.ts = []
        for n, t in enumerate(tasks):
            if t.done or t.inbox:  # 没回答五问的事务还是一行字，不能投影
                continue
            t = copy.copy(t)
            t.idx, t.C, t.anchor = n, None, bool(t.fixed)
            t.began = -1 if t.spent > 0 else None  # 之前已经动过手的算“在手”
            t.hat = float(t.p) if t.anchor else float(tools.cal(t.p, subject.kappa))  # 我以为还要几格
            t.true = float(t.p) if self.cog and not t.anchor else t.hat  # 实际还要几格：排计划时当估计是准的；试跑时由认知机制决定
            self.ts.append(t)
        self.byid = {t.id: t for t in self.ts}
        for t in self.ts:
            for c in self.cog:
                if not t.anchor and hasattr(c, "duration"):
                    t.true = c.duration(t, subject, self.rng)
        self.succ = {}
        for t in self.ts:
            for a in t.deps:
                if a in self.byid:
                    self.succ.setdefault(a, []).append(t.id)
        for t in self.ts:
            t.imp = self._imp(t.id, ())
        self._assign_lanes()
        self.held = {l: {} for l in self.lanes}  # 定时锚点先占自由格；自由时间外的定时仍按真实结束时刻解锁后继
        for t in self.ts:
            if t.anchor:
                for u in t.F or []:
                    self.held[t.who].setdefault(u, t)
                if getattr(t, "W", None) is not None:
                    end_abs = t.W.end_abs
                    t.C = sum(1 for s in self.tl.slots if s.day * 1440 + s.minute < end_abs)
                else:
                    t.C = t.F[-1] + 1 if t.F else 0
        self.free = {l: [0] * (self.U + 1) for l in self.lanes}  # 前缀和：第 u 格之前共有几个空闲格
        for l in self.lanes:
            for u in range(self.U):
                self.free[l][u + 1] = self.free[l][u] + (u not in self.held[l])
        self.day_end, self.block_end = [self.U] * self.U, [self.U] * self.U
        for u in range(self.U - 2, -1, -1):
            nxt = tl.slots[u + 1]
            self.day_end[u] = u + 1 if nxt.day != tl.slots[u].day else self.day_end[u + 1]
            self.block_end[u] = u + 1 if nxt.first else self.block_end[u + 1]
        self.prev = dict.fromkeys(self.lanes)

    def _imp(self, i, seen):
        """重要度：自己的值与所有后继的值中最大的那个（前置事务继承后继的重要性）。"""
        return max([self.byid[i].v] + [self._imp(j, seen + (i,)) for j in self.succ.get(i, ()) if j not in seen])

    def _assign_lanes(self):
        """分工：已指派的照办；未指派的按期限先后，交给当时负荷最小（且定时不重叠）的时间线。"""
        load = dict.fromkeys(self.lanes, 0.0)
        fixed_on = {l: [] for l in self.lanes}
        for t in self.ts:
            if t.who in load:
                load[t.who] += t.hat
                if t.anchor and getattr(t, "W", None) is not None:
                    fixed_on[t.who].append(t.W)
        for t in sorted(self.ts, key=lambda t: (t.D is None, t.D or 0, t.idx)):
            if t.who not in load:
                cands = self.lanes
                if t.anchor and getattr(t, "W", None) is not None:
                    clear = [l for l in self.lanes if not any(t.W.overlaps(w) for w in fixed_on[l])]
                    cands = clear or self.lanes
                t.who = min(cands, key=lambda l: load[l])
                load[t.who] += t.hat
                if t.anchor and getattr(t, "W", None) is not None:
                    fixed_on[t.who].append(t.W)

    def _ready(self, t, u):
        for a in t.deps:
            if a in self.byid and (self.byid[a].C is None or self.byid[a].C > u):
                return False
        return True

    def run(self):
        slots, lanes = self.tl.slots, self.lanes
        assign = {l: [None] * self.U for l in lanes}
        cur, last_rank, why, switches = dict.fromkeys(lanes), dict.fromkeys(lanes, []), {}, 0
        for u in range(self.U):
            for lane in lanes:
                if u in self.held[lane]:
                    self.prev[lane] = self.held[lane][u]
                    assign[lane][u] = self.prev[lane].id
                    continue
                cands = [t for t in self.ts if t.C is None and t.r <= u and t.who == lane and self._ready(t, u)]
                if not cands:
                    cur[lane] = None
                    continue
                current = cur[lane] if any(t is cur[lane] for t in cands) else None
                st = State(self, u, lane, cands, current)
                news = any(t.r == u and u > 0 for t in self.ts)  # 有新事务到达：所有方法都重新决定
                if current is None or slots[u].first or news or self.method.interrupt(st):
                    ranked = list(self.method.rank(st)) or cands
                else:  # 专注：没做完就接着做
                    ranked = [current] + [t for t in last_rank[lane] if t is not current and t.C is None and t in cands]
                pick = ranked[0]
                for c in self.cog:
                    if hasattr(c, "perceive"):
                        pick = c.perceive(st, ranked, self.rng)
                if self.probe:
                    self.probe(st, ranked, pick)
                prev = self.prev[lane]
                switched = prev is not None and prev is not pick and prev.C is None and not slots[u].first
                prog = 1.0
                for c in self.cog:
                    if hasattr(c, "progress"):
                        prog = c.progress(st, pick, prog, switched)
                switches += switched
                if pick.began is None:
                    pick.began = u
                pick.true -= prog
                pick.hat -= prog
                if pick.true <= 1e-9:
                    pick.C, cur[lane] = u + 1, None
                else:
                    if pick.hat <= 1e-9:
                        pick.hat = 1.0  # 估计用完了却没做完：只能相信“再一格就好”
                    cur[lane] = pick
                self.prev[lane], last_rank[lane] = pick, ranked
                assign[lane][u] = pick.id
                why.setdefault(pick.id, st.note if pick is ranked[0] else "走神")
        plan = Plan(self.method.id, slots, lanes, assign, self.byid, why, switches)
        plan.r = measure(plan)
        return plan


def measure(plan):
    """结果向量：保底率、软期限按时率、价值提前度、完成值占比、切换次数、精力匹配率。"""
    U = len(plan.slots)
    work = [t for t in plan.tasks.values() if not t.anchor]
    hard = [t for t in work if t.hard and t.D is not None]
    soft = [t for t in work if not t.hard and t.D is not None]

    def ontime(t):
        return t.C is not None and t.C <= t.D

    def rate(ts):  # 按重要度加权：守住一件重要的，比守住一件不重要的更算数
        w = [t.imp for t in ts] if any(t.imp for t in ts) else [1.0] * len(ts)
        return sum(x for x, t in zip(w, ts) if ontime(t)) / sum(w) if ts else 1.0

    V = sum(t.v for t in work)
    wait = sum(t.v * (t.C if t.C is not None else U) for t in work)  # 加权等待 Σ v·C，没做完的按期末算
    used = [(plan.slots[u], plan.tasks[i]) for l in plan.lanes for u, i in enumerate(plan.assign[l]) if i is not None and not plan.tasks[i].anchor]
    return dict(
        hard=rate(hard),
        soft=rate(soft),
        early=1 - wait / (V * U) if V and U else 0.0,
        done=sum(t.v for t in work if t.C is not None) / V if V else 1.0,
        sw=plan.switches,
        fit=sum(1 for s, t in used if s.energy >= t.e) / len(used) if used else 1.0,
        wait=wait,
        late=[t.id for t in hard if not ontime(t)],
    )


def time_by_goal(plan):
    """计划把时间花在了哪些目标上：{目标: 格数}（没写目标的事务记在“未分目标”名下）。"""
    out = {}
    for lane in plan.lanes:
        for i in plan.assign[lane]:
            if i is not None:
                goal = plan.tasks[i].goal or "未分目标"
                out[goal] = out.get(goal, 0) + 1
    return out


def simulate(method, tasks, subject, tl, cog=(), seed=0, probe=None):
    """沿时间线执行一个方法。cog = 认知机制（排计划时为空）；probe(st, ranked, pick) 在每一格被调用，供视图观察。"""
    return _Sim(method, tasks, subject, tl, cog, seed, probe).run()


def glance(tasks, subject, tl, lane=None):
    """此刻的处境（不推进时间）：给视图和诊断用。没有空闲格时返回 None。"""
    sim = _Sim(None, tasks, subject, tl)
    lane = lane or sim.lanes[0]
    u = next((u for u in range(sim.U) if u not in sim.held[lane]), None)
    if u is None:
        return None
    return State(sim, u, lane, [t for t in sim.ts if t.C is None and t.who == lane and sim._ready(t, u)], None)
