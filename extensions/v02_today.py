"""今日行动单：五问一线法落到纸面上的三张表——今日清单（每一格做什么、为什么）、余量账（保底还剩多少余地）、一线（推荐顺序）。
“工具”菜单里的“导出纸面版”把这三张表写成一页文本，可以打印，也可以照着抄到本子上。"""
import os
import sys
from tkinter import ttk

from wuwen.engine import glance
from wuwen.tools import INF

MANIFEST = dict(name="今日行动单", ver="1.0", desc="今日清单 + 余量账 + 一线：可以原样抄到纸上的三张表；附“导出纸面版”命令")

WEEK = "一二三四五六日"


def today_rows(plan, step):
    """今天的清单：[[谁, 起, 止, 事务 id 或 None, 格数]]，相邻且相同的自由格合成一段；定时事务按真实起止时刻并入。"""
    rows = []
    day = plan.slots[0].day if plan.slots else 0
    clock = lambda m: "%02d:%02d" % divmod(m, 60)  # noqa: E731
    for lane in plan.lanes:
        lane_items = []  # (start_min, end_min, id, slots)
        run = None
        for s, i in zip(plan.slots, plan.assign[lane]):
            if s.day != day:
                break
            if i is not None and plan.tasks[i].anchor:
                run = None  # 定时事务由下面的真实起止窗口统一加入，避免被自由块截断
                continue
            if run and run[2] == i and not s.first:
                run[1], run[3] = s.minute + step, run[3] + 1
            else:
                run = [s.minute, s.minute + step, i, 1]
                lane_items.append(run)
        for t in plan.tasks.values():
            if not (t.anchor and t.who == lane and getattr(t, "W", None) is not None):
                continue
            for d, a, b in t.W.day_slices():
                if d == day:
                    lane_items.append([a, b, t.id, round((b - a) / step, 2)])
        lane_items.sort(key=lambda r: (r[0], r[1]))
        for a, b, i, k in lane_items:
            rows.append([lane, clock(a), clock(b), i, k])
    return rows


def reason(plan, i, seen):
    """这一段为什么排在这。方法只在一件事第一次被选中时写下原因，所以它今天的第二段起写“接着做”。"""
    t = plan.tasks.get(i)
    if t is None:
        return ""
    if t.anchor:
        return "定时（占自由时间 %d 格）" % len(t.F) if t.F else "定时（自由时间外）"
    if i in seen:
        return "接着做"
    seen.add(i)
    return plan.why.get(i, "")


def ledger_view(st):
    """余量账：返回 (行, 一句话结论, 是否告急)。有五问一线法扩展时，按它止损之后的账来算。"""
    wm = sys.modules.get("wuwen_ext_m01_wuwen")
    drop = wm.triage(st) if wm else frozenset()
    rows, low = st.ledger(drop)
    name = {t.id: t.name for t in st.everyone}
    bad = next((r for r in st.ledger()[0] if r["raw"] < 0), None)
    if bad:
        say = "账面破产：到“%s”的期限为止要做 %g 格，却只有 %g 格可用。" % (name[bad["key"]], bad["P"], bad["D"])
        say += "止损建议：放弃或重谈“%s”（它每格换来的价值最低）。上表是止损之后的账。" % "”“".join(name[i] for i in drop) if drop else "必须砍掉一些事，或者重谈期限。"
    elif not rows:
        say = "没有硬期限：余量账是空的，全部时间都可以按“一线”的顺序自由安排。"
    elif low < 0:
        say = "硬期限还守得住，但缓冲已经被占用 %g 格：没有犯错的余地了，今天只做带期限的事。" % -low
    else:
        say = "最小净余量 %g 格：留足缓冲之后，你现在最多还能拿出 %g 格，去做没有期限的事。" % (low, low)
    return rows, say, bool(bad) or (bool(rows) and low < 0)


def line_rows(st):
    """一线：[(名次, 事务, 密度, 离期限还有, 线上富余, 现在能做, 已止损)]；五问一线法扩展没启用时返回 None。"""
    wm = sys.modules.get("wuwen_ext_m01_wuwen")
    if wm is None:
        return None
    drop, free, ready = wm.triage(st), wm.leeway(st), {t.id for t in st.cands}
    byid = {t.id: t for t in st.known}
    show = lambda x: "—" if x == INF else "%g 格" % x  # noqa: E731
    return [(n, byid[i], "%.2f" % st.rho(byid[i]), show(st.until(byid[i], drop=drop)), show(free[i]), "是" if i in ready else "等前置", i in drop) for n, i in enumerate(wm.line(st), 1)]


def table(parent, cols, height):
    tree = ttk.Treeview(parent, columns=[c[0] for c in cols], show="headings", height=height)
    for cid, title, width in cols:
        tree.heading(cid, text=title)
        tree.column(cid, width=width, minwidth=24, anchor="w" if width >= 120 else "center", stretch=width >= 120)
    tree.tag_configure("bad", foreground="#c0392b")
    tree.tag_configure("dim", foreground="#999")
    return tree


class View(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=8)
        self.app = app
        self.columnconfigure(0, weight=1, uniform="half")
        self.columnconfigure(1, weight=1, uniform="half")
        self.rowconfigure(1, weight=2)
        self.rowconfigure(3, weight=3)
        self.h1 = ttk.Label(self, font=app.bold)
        self.h1.grid(row=0, column=0, columnspan=2, sticky="w")
        self.today = table(self, (("when", "时段", 110), ("who", "谁", 60), ("what", "做什么", 220), ("n", "格", 40), ("why", "为什么排在这", 400)), 7)
        self.today.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(4, 10))
        self.today.bind("<<TreeviewSelect>>", lambda e: app.select(self.today.focus().partition("|")[0]))
        head = ttk.Frame(self)
        head.grid(row=2, column=0, sticky="ew")
        ttk.Label(head, text="余量账：硬事务按期限排队，逐个检查“做得完吗”", font=app.bold).pack(side="left")
        self.lane = ttk.Combobox(head, state="readonly", width=6)
        self.lane.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        ttk.Label(self, text="一线：五问一线法推荐的先后顺序", font=app.bold).grid(row=2, column=1, sticky="w", padx=(10, 0))
        self.ledger = table(self, (("key", "检查点（到它的期限为止）", 124), ("D", "可用格 D", 58), ("P", "累计量 P", 58), ("raw", "毛余量 D−P", 74), ("B", "缓冲 B", 50), ("S", "净余量", 50)), 8)
        self.ledger.grid(row=3, column=0, sticky="nsew", pady=4)
        self.line = table(self, (("n", "#", 26), ("name", "事务", 130), ("rho", "密度 值/量", 68), ("left", "离期限还有", 72), ("free", "线上富余", 62), ("ready", "现在能做", 58)), 8)
        self.line.grid(row=3, column=1, sticky="nsew", pady=4, padx=(10, 0))
        self.say = ttk.Label(self, wraplength=880, justify="left")
        self.say.grid(row=4, column=0, columnspan=2, sticky="w", pady=(4, 0))

    def refresh(self):
        app, plan = self.app, self.app.plan
        ws, lanes = app.ws, app.plan.lanes
        for tree in (self.today, self.ledger, self.line):
            tree.delete(*tree.get_children())
        if not plan.slots and not any(t.anchor for t in plan.tasks.values()):
            self.h1.config(text="时间线上没有可用格")
            return
        day = plan.slots[0].date if plan.slots else app.tl.start
        self.h1.config(text="今日清单　%d 月 %d 日 周%s（按“%s”排；把它抄到纸上，今天就不用再做决定）" % (day.month, day.day, WEEK[day.weekday()], app.kernel.methods[plan.method].name if plan.method in app.kernel.methods else "清单顺序"))
        self.today.config(displaycolumns=("when", "who", "what", "n", "why") if len(lanes) > 1 else ("when", "what", "n", "why"))
        seen = set()
        for n, (lane, a, b, i, k) in enumerate(today_rows(plan, ws.subject.slot_min)):
            t = plan.tasks.get(i)
            self.today.insert("", "end", iid="%s|%d" % (i or "", n), values=(a + "–" + b, lane, t.name if t else "（空：机动 / 休息）", "%g" % k, reason(plan, i, seen)), tags=("" if t else "dim",))
        if len(lanes) > 1:
            self.lane.config(values=lanes)
            if self.lane.get() not in lanes:
                self.lane.current(0)
            self.lane.pack(side="right")
        else:
            self.lane.pack_forget()
        lane = self.lane.get() if len(lanes) > 1 else lanes[0]
        st = glance(ws.tasks, ws.subject, app.tl, lane)
        if st is None:
            self.say.config(text="“%s”的时间线上没有空闲格。" % lane, foreground="#c0392b")
            return
        rows, say, alarm = ledger_view(st)
        for r in rows:
            self.ledger.insert("", "end", values=(app.name(r["key"]), "%g" % r["D"], "%g" % r["P"], "%g" % r["raw"], "%g" % r["B"], "%g" % r["S"]), tags=("bad" if r["S"] < 0 else "",))
        self.say.config(text=say, foreground="#c0392b" if alarm else "#333")
        line = line_rows(st)
        if line is None:
            self.line.insert("", "end", values=("", "（五问一线法扩展未启用）", "", "", "", ""), tags=("dim",))
        for n, t, rho, left, free, ready, dropped in line or ():
            self.line.insert("", "end", values=(n, t.name + ("（已止损）" if dropped else ""), rho, left, free, ready), tags=("bad" if dropped else "",))


def paper(app):
    """导出纸面版：今日清单 + 余量账 + 一线 + 收工三问，写成一页文本并打开。"""
    from wuwen.app import DATA

    ws, plan = app.ws, app.plan
    if not plan.slots:
        return None
    day = plan.slots[0].date
    out = ["五问一线 · 今日行动单　　%s 周%s　　%s" % (day.isoformat(), WEEK[day.weekday()], ws.subject.name), "", "一、今日清单（做完一段就划掉；想换别的事之前，先看一眼余量账）"]
    seen = set()
    for lane, a, b, i, k in today_rows(plan, ws.subject.slot_min):
        t = plan.tasks.get(i)
        who = lane + "　" if len(plan.lanes) > 1 else ""
        out.append("  □ %s–%s　%s%s（%g 格）%s" % (a, b, who, t.name if t else "机动 / 休息", k, "" if t is None else "　← " + reason(plan, i, seen)))
    for lane in plan.lanes:
        st = glance(ws.tasks, ws.subject, app.tl, lane)
        if st is None:
            continue
        tail = "（%s）" % lane if len(plan.lanes) > 1 else ""
        rows, say, _ = ledger_view(st)
        out += ["", "二、余量账%s　　净余量 = 截止前可用格 D − 累计量 P − 缓冲 B" % tail]
        out += ["  %s：D %g − P %g − B %g = %g" % (app.name(r["key"]), r["D"], r["P"], r["B"], r["S"]) for r in rows]
        out += ["  → " + say, "", "三、一线%s（从上往下做；括号里是 密度 / 离期限还有）" % tail]
        out += ["  %2d. %s（%s / %s）%s" % (n, t.name, rho, left, "　已止损" if dropped else "") for n, t, rho, left, free, ready, dropped in line_rows(st) or ()]
    out += ["", "四、收工三问（两分钟）", "  1. 今天哪件事的实际用时和估计差得最多？记下“估 __ 格 / 实 __ 格”。", "  2. 余量账上的最小净余量还剩几格？（小于 0 就要止损或重谈期限）", "  3. 明天第一格做什么？写下来，明早不用再决定。", ""]
    DATA.mkdir(exist_ok=True)
    path = DATA / "今日行动单.txt"
    path.write_text("\n".join(out), encoding="utf-8-sig")  # 带 BOM，记事本才不会认错编码
    if hasattr(os, "startfile"):
        os.startfile(path)
    return path


def register(api):
    api.add_view("today", "今日行动单", View, order=20)
    api.add_command("paper", "导出纸面版今日行动单", paper)
