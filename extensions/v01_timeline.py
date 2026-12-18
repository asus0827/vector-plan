"""时间线视图：把“一线”画出来——每一格做什么、期限在哪、精力高低。"""
import datetime as dt
import math
import tkinter as tk
from tkinter import ttk

from wuwen.engine import fixed_conflicts

MANIFEST = dict(name="时间线视图", ver="1.0", desc="一线：每天每格做什么；期限、定时、精力一目了然")

WEEK = "一二三四五六日"
ENERGY = {1: "#cfd8e3", 2: "#f5cf6b", 3: "#ef8a47"}
HINT = "颜色 = 目标　斜纹 = 定时（可落在自由时间内外）　左侧色条 = 自由时间与精力（橙高 / 黄中 / 灰低）　红线 = 硬期限　虚线 = 软期限　　悬停看原因，单击选中"


def ink(color):
    """色块上的字用黑还是白。"""
    r, g, b = (int(color[k : k + 2], 16) for k in (1, 3, 5))
    return "#111" if 0.299 * r + 0.587 * g + 0.114 * b > 150 else "white"


def _visible_slices(t, m0):
    """返回定时事务可见的 [(day, start_min, end_min)] 切片（忽略规划起点之前或今日已过的部分）。"""
    w = getattr(t, "W", None)
    if w is None:
        return []
    out = []
    for d, a, b in w.day_slices():
        if d < 0:
            continue
        if d == 0 and m0 > 0:
            if b <= m0:
                continue
            a = max(a, m0)
        out.append((d, a, b))
    return out


class View(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app, self.cells = app, []
        self.tip = ttk.Label(self, anchor="w", foreground="#444", text=HINT)
        self.tip.pack(fill="x", side="bottom", padx=8, pady=4)
        bar = ttk.Scrollbar(self, orient="horizontal")
        bar.pack(fill="x", side="bottom")
        self.cv = tk.Canvas(self, bg="white", highlightthickness=0, xscrollcommand=bar.set)
        self.cv.pack(fill="both", expand=True)
        bar.config(command=self.cv.xview)
        self.cv.bind("<Configure>", lambda e: self.refresh())
        self.cv.bind("<Motion>", self.hover)
        self.cv.bind("<Leave>", lambda e: self.tip.config(text=HINT))
        self.cv.bind("<Button-1>", lambda e: app.select(self.at(e)[0]) if self.at(e) else None)

    def moment(self, slot, end=False):
        m = slot.minute + (self.app.ws.subject.slot_min if end else 0)
        return "周%s %02d:%02d" % ((WEEK[slot.date.weekday()],) + divmod(m, 60))

    def refresh(self):
        cv, app, plan = self.cv, self.app, self.app.plan
        cv.delete("all")
        self.cells = []
        slots, lanes, step = plan.slots, plan.lanes, app.ws.subject.slot_min
        m0 = getattr(app.tl, "m0", 0)
        anchor_slices = [(t, _visible_slices(t, m0)) for t in plan.tasks.values() if t.anchor and t.who in lanes]
        anchor_slices = [(t, sls) for t, sls in anchor_slices if sls]
        if not slots and not anchor_slices:
            cv.create_text(20, 20, anchor="nw", font=app.font, text="时间线上没有可用格：到“主体设置”里填上你真正能自己支配的自由时间块。")
            return
        W, H = max(cv.winfo_width(), 600), max(cv.winfo_height(), 300)
        day_set = {s.day for s in slots}
        clock_set = {s.minute for s in slots}
        for _, sls in anchor_slices:
            for d, a, b in sls:
                day_set.add(d)
                t0 = (a // step) * step
                t1 = int(math.ceil(b / step)) * step
                for m in range(t0, max(t0 + step, t1), step):
                    clock_set.add(m)
        days, clocks = sorted(day_set), sorted(clock_set)
        gaps = sum(1 for a, b in zip(clocks, clocks[1:]) if b - a > step)
        rh = min(34, max(15, (H - 52 - 64 - 10 * gaps) / len(clocks)))
        y, yy = {}, 52
        for k, m in enumerate(clocks):
            yy += 10 if k and m - clocks[k - 1] > step else 0  # 两个时间块之间留一道缝
            y[m] = yy
            cv.create_text(48, yy + rh / 2, anchor="e", font=app.small, fill="#777", text="%02d:%02d" % divmod(m, 60))
            yy += rh
        cw = max(52 * len(lanes) + 8 if len(lanes) > 1 else 74, (W - 64) / len(days))
        x = {d: 56 + n * cw for n, d in enumerate(days)}
        lw = (cw - 10) / len(lanes)
        for d in days:
            date = app.tl.start + dt.timedelta(days=d)
            cv.create_text(x[d] + cw / 2, 14, font=app.bold, text="%d/%d 周%s" % (date.month, date.day, WEEK[date.weekday()]))
            for n, lane in enumerate(lanes if len(lanes) > 1 else ()):
                cv.create_text(x[d] + 6 + (n + 0.5) * lw, 36, font=app.small, fill="#555", text=lane)
        for s in slots:
            cv.create_rectangle(x[s.day], y[s.minute], x[s.day] + 4, y[s.minute] + rh - 1, fill=ENERGY.get(s.energy, "#ddd"), outline="")
        late, nchar = set(plan.r["late"]), max(2, int(lw / 12))
        conflict_ids = {t.id for pair in fixed_conflicts(plan.tasks.values(), lanes) for t in pair}
        for n, lane in enumerate(lanes):
            prev = None
            for s, i in zip(slots, plan.assign[lane]):
                x0, y0 = x[s.day] + 6 + n * lw, y[s.minute]
                x1, y1 = x0 + lw - 2, y0 + rh - 1
                if i is None or plan.tasks[i].anchor:
                    cv.create_rectangle(x0, y0, x1, y1, fill="#fafafa", outline="#e6e6e6")
                    prev = None
                    continue
                t = plan.tasks[i]
                color = app.color(t.goal)
                cv.create_rectangle(x0, y0, x1, y1, fill=color, outline="#c0392b" if i in late else "white", width=2 if i in late else 1)
                if prev != (i, s.day) or s.first:  # 一段的开头写名字
                    cv.create_text(x0 + 4, y0 + 2, anchor="nw", font=app.small, fill=ink(color), text=t.name[:nchar])
                prev = (i, s.day)
                self.cells.append((x0, y0, x1, y1, i, s))
        for t, sls in anchor_slices:  # 定时事务：按真实起止时刻连续绘制，无论是否在自由时间块内
            n = lanes.index(t.who)
            color = app.color(t.goal)
            bad = t.id in conflict_ids
            for d, a, b in sls:
                x0 = x[d] + 6 + n * lw
                x1 = x0 + lw - 2
                t0 = (a // step) * step
                t1 = ((b - 1) // step) * step
                y0 = y[t0] + (a - t0) / step * rh
                y1 = y[t1] + (b - t1) / step * rh - 1
                cv.create_rectangle(x0, y0, x1, y1, fill=color, outline="#c0392b" if bad else "#666", width=2 if bad else 1, stipple="gray50")
                cv.create_text(x0 + 4, y0 + 2, anchor="nw", font=app.small, fill="#111", text=t.name[:nchar])
                self.cells.append((x0, y0, x1, y1, t.id, (app.tl.start + dt.timedelta(days=d), a, b, bad)))
        for t in plan.tasks.values():  # 期限线：画在“截止前最后一格”的下沿
            if t.D is None or t.anchor or t.who not in lanes or not slots:
                continue
            s = slots[min(max(t.D, 1), len(slots)) - 1]
            x0, yl = x[s.day] + 6 + lanes.index(t.who) * lw, y[s.minute] + (rh - 1 if t.D >= 1 else 0)
            cv.create_line(x0, yl, x0 + lw - 2, yl, fill="#c0392b" if t.hard else "#888", width=3 if t.hard else 2, dash=() if t.hard else (4, 3))
            label = cv.create_text(x0 + lw - 4, yl - 2, anchor="se", font=app.small, fill="#c0392b" if t.hard else "#555", text="限·" + t.name[: max(2, nchar - 2)])
            cv.tag_lower(cv.create_rectangle(cv.bbox(label), fill="white", outline=""), label)  # 白底，压在色块上也看得清
        gx = 56
        for goal in app.ws.subject.goals:
            cv.create_rectangle(gx, yy + 16, gx + 12, yy + 28, fill=app.color(goal), outline="")
            cv.create_text(gx + 16, yy + 22, anchor="w", font=app.small, text=goal)
            gx += 28 + 12 * len(goal)
        left = [t for t in plan.tasks.values() if t.C is None]
        if left:
            cv.create_text(56, yy + 40, anchor="w", font=app.font, fill="#c0392b", text="这条时间线排不下：%s（还差 %g 格）——砍掉、缩量，或延长规划天数。" % ("、".join(t.name for t in left[:6]), sum(t.hat for t in left)))
        cv.config(scrollregion=(0, 0, max(W, 56 + len(days) * cw + 10), H))

    def at(self, e):
        px, py = self.cv.canvasx(e.x), self.cv.canvasy(e.y)
        return next((c[4:] for c in reversed(self.cells) if c[0] <= px <= c[2] and c[1] <= py <= c[3]), None)

    def hover(self, e):
        hit = self.at(e)
        if not hit:
            self.tip.config(text=HINT)
            return
        i, info = hit
        plan = self.app.plan
        t = plan.tasks[i]
        if isinstance(info, tuple):
            date, a, b, bad = info
            when = "周%s %02d:%02d–%02d:%02d" % ((WEEK[date.weekday()],) + divmod(a, 60) + divmod(b, 60))
            parts = ["%s　〔%s〕值 %g · 量 %g · 力 %d · %s" % (when, t.name, t.v, t.p, t.e, t.goal or "未分目标")]
            if t.F:
                parts.append("定时（占自由时间 %d 格，自排已避让）" % len(t.F))
            else:
                parts.append("定时（自由时间外，不占自由格）")
            if bad:
                parts.append("与其他定时冲突！")
            self.tip.config(text="　｜　".join(parts))
            return
        s = info
        parts = ["%s　〔%s〕值 %g · 量 %g · 力 %d · %s" % (self.moment(s), t.name, t.v, t.p, t.e, t.goal or "未分目标")]
        parts.append("为什么排在这：" + plan.why.get(i, ""))
        if t.C is not None:
            parts.append("做完于 " + self.moment(plan.slots[t.C - 1], end=True))
        if t.due:
            parts.append(("硬期限 " if t.hard else "软期限 ") + t.due + ("（会误期！）" if i in plan.r["late"] else ""))
        self.tip.config(text="　｜　".join(parts))


def register(api):
    api.add_view("timeline", "时间线", View, order=10)
