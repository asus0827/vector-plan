"""诊断：把常见的“计划病”写成规则。每条规则给出证据（怎么看出来的）和处方（怎么办）。
规则是扩展点：别的扩展可以用 api.add_advisor(id, fn) 再加；fn(ctx) 返回若干条 dict(level, title, why, fix)。"""
import sys
import tkinter as tk
from tkinter import ttk

from wuwen import tools
from wuwen.engine import fixed_conflicts, format_fixed, time_by_goal

MANIFEST = dict(name="诊断", ver="1.0", desc="十五条计划病症规则（证据 + 处方）与诊断视图")


def F(level, title, why, fix):
    return dict(level=level, title=title, why=why, fix=fix)


def live(ctx):
    return [t for t in ctx.ws.tasks if not t.done and not t.inbox]


def names(ts, limit=5):
    return "、".join(t.name for t in ts[:limit]) + (" 等 %d 件" % len(ts) if len(ts) > limit else "")


def lane(ctx, st):
    return "（%s）" % st.lane if len(ctx.plan.lanes) > 1 else ""


def broke(ctx):
    return any(r["raw"] < 0 for st in ctx.sts for r in st.ledger()[0])


def bankrupt(ctx):
    """事情比时间多：余量账上有检查点是负的。"""
    wm, out = sys.modules.get("wuwen_ext_m01_wuwen"), []
    for st in ctx.sts:
        bad = next((r for r in st.ledger()[0] if r["raw"] < 0), None)
        if bad:
            name = {t.id: t.name for t in st.everyone}
            drop = wm.triage(st) if wm else ()
            fix = "止损：放弃或重谈“%s”——它每格换来的价值最低。越早开口越好谈。" % "”“".join(name[i] for i in drop) if drop else "砍掉一件带硬期限的事，或者现在就去重谈期限。"
            out.append(F("危", "事情比时间多：硬期限已经做不完" + lane(ctx, st), "到“%s”的期限为止要做 %g 格，却只有 %g 格可用。这是算术，不是态度问题，熬夜也补不上。" % (name[bad["key"]], bad["P"], bad["D"]), fix))
    return out


def thin(ctx):
    """守得住，但缓冲被占用了。"""
    out = []
    for st in ctx.sts:
        rows, low = st.ledger()
        if rows and low < 0 and all(r["raw"] >= 0 for r in rows):
            worst = min(rows, key=lambda r: r["S"])
            name = next(t.name for t in st.everyone if t.id == worst["key"])
            out.append(F("警", "硬期限守得住，但已经没有犯错的余地" + lane(ctx, st), "到“%s”的期限为止，毛余量只有 %g 格，按你的估时摆幅应留 %g 格缓冲。" % (name, worst["raw"], worst["B"]), "这几天只做带期限的事；别人再塞事情进来，先说“不”。"))
    return out


def late(ctx):
    """时间够，但当前方法的先后顺序会误期。"""
    r = ctx.plan.r
    if not r["late"] or broke(ctx):  # 本来就做不完的，归“事情比时间多”管
        return []
    m = ctx.kernel.methods.get(ctx.plan.method)
    fix = "把这些事的前置提前，或者换一个人负责。" if ctx.plan.method == "wuwen" else "换成“五问一线法”（左上角的方法下拉框）；或者现在就先做这些事。"
    return [F("危", "按“%s”做，会误 %d 个硬期限" % (m.name if m else "当前方法", len(r["late"])), "会误期的是：%s。时间其实是够的，是先后顺序出了问题。" % names([ctx.plan.tasks[i] for i in r["late"]]), fix)]


def overflow(ctx):
    left = [t for t in ctx.plan.tasks.values() if t.C is None]
    if not left:
        return []
    return [F("警", "这条时间线排不下全部事务", "排到最后还有 %d 件没做完（共差 %g 格）：%s。" % (len(left), sum(t.hat for t in left), names(left)), "没有期限的事排不下是常态。挑出真正想做的，其余的删掉或移出清单——别让清单变成愧疚的来源。")]


def inbox(ctx):
    n = sum(1 for t in ctx.ws.tasks if t.inbox and not t.done)
    if n < 3:
        return []
    return [F("提示", "收件箱里有 %d 件事还没回答五问" % n, "只有名字的事排不进时间线，却一直占着脑子。", "每天固定清一次：一格之内能做完的立刻做；其余的回答五问，或者删掉。")]


def big(ctx):
    xs = [t for t in live(ctx) if not t.fixed and t.p > ctx.tl.per_day]
    if not xs:
        return []
    return [F("提示", "有 %d 件事太大（超过一天的可用格）" % len(xs), "%s。大块的事估不准，也最容易拖。" % names(xs), "拆成不超过 4 格的步骤，用“前置”连起来，值记在最后一步。拆不动，说明还没想清楚第一步是什么。")]


def mismatch(ctx):
    goals, time = ctx.ws.subject.goals, time_by_goal(ctx.plan)
    if not goals or not sum(time.values()) or tools.misalloc(goals, time) <= 0.3:
        return []
    g, t = tools.share(goals), tools.share(time)
    keys = set(g) | set(t)
    over = max(keys, key=lambda k: t.get(k, 0) - g.get(k, 0))
    under = max(keys, key=lambda k: g.get(k, 0) - t.get(k, 0))
    why = "“%s”占了 %.0f%% 的时间，按权重只该占 %.0f%%；“%s”该占 %.0f%%，只排了 %.0f%%。" % (over, 100 * t.get(over, 0), 100 * g.get(over, 0), under, 100 * g.get(under, 0), 100 * t.get(under, 0))
    return [F("警", "时间没有花在你在乎的事上（错配率 %.0f%%）" % (100 * tools.misalloc(goals, time)), why, "给“%s”加一件值得做的事并排进本周；或者承认它没那么重要，把权重调低。两头都不改，就是自己骗自己。" % under)]


def energy(ctx):
    out = []
    for st in ctx.sts:
        need = sum(t.hat for t in st.known if t.e >= 3 and not t.anchor)
        have = sum(1 for s, i in zip(ctx.plan.slots, ctx.plan.assign[st.lane]) if s.energy >= 3 and not (i and ctx.plan.tasks[i].anchor))
        if need > have:
            out.append(F("提示", "深度工作比高能时段多" + lane(ctx, st), "费力（力 3）的事共 %g 格，高精力的格只有 %d 个。" % (need, have), "把高能时段全部留给它们（别拿早上回消息）；或者在“主体设置”里如实地多划一块高精力时间。"))
    return out


def wip(ctx):
    started = [t for t in live(ctx) if t.spent > 0 and not t.fixed]
    limit = ctx.ws.subject.wip * len(ctx.plan.lanes)
    if len(started) <= limit:
        return []
    return [F("警", "同时开了 %d 件事（在手上限 %d）" % (len(started), limit), "开了工没做完的：%s。" % names(started), "先收尾，再开新的。轮流做不会让任何一件更早完成，只会让每一件都更晚，还要多付切换的代价。")]


def calib(ctx):
    s = ctx.ws.subject
    n = sum(1 for r in ctx.ws.log if r.get("est", 0) > 0)
    if n < 3:
        return [F("提示", "还没有校准记录（%d / 3）" % n, "不知道自己估得准不准，缓冲就只能靠猜。", "做完一件事点“完成”，如实填实际用了几格。满 3 件，系统开始自动校准。")]
    if s.kappa >= 1.3:
        return [F("提示", "你平均要花估计的 %.2f 倍时间" % s.kappa, "最近 %d 笔记录：实际用时之和 ÷ 估计之和 = %.2f。" % (min(n, 20), s.kappa), "系统排计划时已经替你乘上了这个系数。估计时多问一句：上次类似的事花了多久？")]
    return []


def fixed_conflict(ctx):
    """两个定时事务在同一时间线上时间重叠。"""
    step = ctx.ws.subject.slot_min
    out = []
    for a, b in fixed_conflicts(ctx.plan.tasks.values(), ctx.plan.lanes):
        ta = format_fixed(a.fixed, getattr(a, "fixed_end", ""), a.p, step)
        tb = format_fixed(b.fixed, getattr(b, "fixed_end", ""), b.p, step)
        out.append(F("危", "定时事务时间冲突", "“%s”（%s）与“%s”（%s）时间重叠。" % (a.name, ta, b.name, tb), "修改其中一项的定时起止时刻，或指派给不同执行者。"))
    return out


def schedule_conflict(ctx):
    """旧数据或手工编辑导致定时与自排期限冲突，或定时缺少有效起止时刻。"""
    out = []
    both = [t for t in live(ctx) if t.fixed and t.due]
    if both:
        out.append(F("警", "有 %d 项事务同时设置了定时和自排期限" % len(both), "%s：定时会覆盖自排期限，两者语义冲突。" % names(both), "双击这些事务，在“安排方式”里二选一（自排或定时）。"))
    bad_fixed = [t for t in live(ctx) if t.fixed and (getattr(t, "W", None) is None or t.W.end_abs <= t.W.start_abs)]
    if bad_fixed:
        out.append(F("警", "有 %d 项定时事务缺少有效的起止时刻" % len(bad_fixed), "%s：定时必须写具体开始和结束时刻（如 +2 14:00 到 15:30），否则无法落位。" % names(bad_fixed), "双击这些事务，补全定时开始与结束时刻，或改为自排。"))
    return out


def idle(ctx):
    goals = ctx.ws.subject.goals
    used, top = {t.goal for t in live(ctx)}, max(goals.values(), default=0)
    xs = [g for g, w in goals.items() if w * 2 >= top and g not in used]
    if not xs or not live(ctx):
        return []
    return [F("提示", "目标“%s”很重要，清单上却没有一件为它做的事" % "”“".join(xs), "没有事务的目标只是愿望：它永远不会出现在时间线上。", "为它排一件本周就能做完的小事（哪怕只有一格）。")]


def pointless(ctx):
    needed = {a for t in live(ctx) for a in t.deps}
    xs = [t for t in live(ctx) if t.v <= 0 and t.id not in needed and not t.fixed]
    if not xs:
        return []
    return [F("提示", "有 %d 件事既没有价值，也不通向任何事" % len(xs), "%s：值是 0，也不是别的事的前置。" % names(xs), "删掉它们；或者回答第一问“为了啥”，把值填上。")]


def softlate(ctx):
    xs = [t for t in ctx.plan.tasks.values() if not t.anchor and not t.hard and t.D is not None and (t.C is None or t.C > t.D)]
    if not xs:
        return []
    return [F("提示", "%d 个软期限会被挤掉" % len(xs), "%s。" % names(xs), "软期限不买保险，被挤掉是设计如此。真的不能误，就把它标成硬期限——系统会为它留缓冲，代价是别的事更晚。")]


RULES = (bankrupt, thin, late, fixed_conflict, schedule_conflict, overflow, inbox, big, mismatch, energy, wip, calib, idle, pointless, softlate)
COLOR = {"危": "#c0392b", "警": "#b36b00", "提示": "#2c6fad"}


class View(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        bar = ttk.Scrollbar(self)
        bar.pack(side="right", fill="y")
        self.text = tk.Text(self, wrap="word", font=app.font, padx=16, pady=12, spacing1=2, spacing3=2, relief="flat", yscrollcommand=bar.set)
        self.text.pack(fill="both", expand=True)
        bar.config(command=self.text.yview)
        for level, color in COLOR.items():
            self.text.tag_configure(level, foreground=color, font=app.bold)
        self.text.tag_configure("body", lmargin1=28, lmargin2=28)
        self.text.tag_configure("dim", lmargin1=28, lmargin2=28, foreground="#666")

    def refresh(self):
        app, text = self.app, self.text
        found = app.kernel.diagnose(app.ws, app.plan, app.tl)
        count = lambda level: sum(1 for f in found if f["level"] == level)  # noqa: E731
        text.config(state="normal")
        text.delete("1.0", "end")
        text.insert("end", "诊断：危 %d 条，警 %d 条，提示 %d 条。每条都写了“怎么看出来的”和“怎么办”；改了事务或主体，这里自动重查。\n\n" % (count("危"), count("警"), count("提示")))
        if not found:
            text.insert("end", "没有发现问题：硬期限有余量，时间分配与目标基本一致。\n")
        for f in found:
            text.insert("end", "〔%s〕%s\n" % (f["level"], f["title"]), f["level"] if f["level"] in COLOR else "提示")
            text.insert("end", "怎么看出来的：%s\n" % f["why"], "dim")
            text.insert("end", "怎么办：%s\n\n" % f["fix"], "body")
        text.config(state="disabled")


def register(api):
    for rule in RULES:
        api.add_advisor(rule.__name__, rule)
    api.add_view("advisor", "诊断", View, order=70)
