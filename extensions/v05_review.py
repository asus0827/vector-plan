"""复盘：已完成事务复查、估时校准（校准系数、摆幅）、时间对齐（错配率、知行夹角）。"""
import tkinter as tk
from tkinter import messagebox, ttk

from wuwen import tools
from wuwen.engine import time_by_goal

MANIFEST = dict(name="复盘", ver="1.0", desc="已完成事务复查与校准；目标占比、计划占比、实际占比的对照（错配率、知行夹角）")

COLS = (("name", "事务", 130), ("goal", "目标", 54), ("est", "估", 42), ("act", "实", 42), ("ratio", "实÷估", 54), ("date", "完成时间", 112), ("note", "复查备注", 110))


def spent_by_goal(ws):
    """实际花掉的时间：完成记录里的实际用时 + 没做完的事已经投入的格数。"""
    out = {}
    for goal, x in [(r.get("goal"), r["act"]) for r in ws.log if r.get("act", 0) > 0] + [(t.goal, t.spent) for t in ws.tasks if not t.done and t.spent > 0]:
        out[goal or "未分目标"] = out.get(goal or "未分目标", 0) + x
    return out


def gap(goals, time):
    return "错配率 %.0f%%，知行夹角 %.0f°" % (100 * tools.misalloc(goals, time), tools.angle(goals, time))


class View(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=8)
        self.app = app
        self.columnconfigure(0, weight=1, uniform="half")
        self.columnconfigure(1, weight=1, uniform="half")
        self.rowconfigure(1, weight=1)
        head = ttk.Frame(self)
        head.grid(row=0, column=0, sticky="ew")
        ttk.Label(head, text="已完成记录（双击复查）", font=app.bold).pack(side="left")
        ttk.Button(head, text="恢复未完成", command=self.reopen).pack(side="right")
        ttk.Button(head, text="复查详情", command=self.inspect).pack(side="right", padx=6)
        ttk.Label(self, text="花得对不对：想的 / 排的 / 做的", font=app.bold).grid(row=0, column=1, sticky="w", padx=(10, 0))
        self.tree = ttk.Treeview(self, columns=[c[0] for c in COLS], show="headings", height=12)
        for cid, title, width in COLS:
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=width, minwidth=24, anchor="w" if width >= 110 else "center", stretch=width >= 110)
        self.tree.grid(row=1, column=0, sticky="nsew", pady=6)
        self.tree.bind("<Double-1>", lambda _e: self.inspect())
        self.cv = tk.Canvas(self, bg="white", highlightthickness=0)
        self.cv.grid(row=1, column=1, sticky="nsew", pady=6, padx=(10, 0))
        self.cv.bind("<Configure>", lambda e: self.draw())
        self.calib = ttk.Label(self, wraplength=450, justify="left")
        self.calib.grid(row=2, column=0, sticky="nw")
        self.align = ttk.Label(self, wraplength=450, justify="left")
        self.align.grid(row=2, column=1, sticky="nw", padx=(10, 0))

    def _selected_index(self):
        fid = self.tree.focus()
        if not fid:
            sel = self.tree.selection()
            fid = sel[0] if sel else ""
        try:
            idx = int(fid)
        except ValueError:
            return None
        return idx if 0 <= idx < len(self.app.ws.log) else None

    def inspect(self):
        idx = self._selected_index()
        if idx is None:
            return None
        rec = self.app.ws.log[idx]
        return self.app.review(rec.get("id"), log_index=idx)

    def reopen(self):
        idx = self._selected_index()
        if idx is None:
            return
        ws = self.app.ws
        t = ws.get(ws.log[idx].get("id"))
        if t is None or not t.done:
            messagebox.showinfo("无法恢复", "该事务已从清单中删除（完成记录仍保留供复查）。", parent=self.app.root)
            return
        ws.reopen(t)
        self.app.changed()
        self.app.select(t.id)

    def refresh(self):
        ws, tree = self.app.ws, self.tree
        s = ws.subject
        total_n = len(ws.log)
        cal_n = sum(1 for r in ws.log if r.get("est", 0) > 0)
        tree.delete(*tree.get_children())
        for idx in range(total_n - 1, max(-1, total_n - 61), -1):
            r = ws.log[idx]
            est, act = r.get("est", 0), r.get("act", 0)
            note = (r.get("note") or "").splitlines()[0] if r.get("note") else ""
            when = r.get("done_at") or r.get("date", "")
            tree.insert("", "end", iid=str(idx), values=(r["name"], r.get("goal", ""), "%g" % est if est else "—", "%g" % act if act else "—", "%.2f" % (act / est) if est else "—", when, note))
        text = "校准系数 κ = Σ实 ÷ Σ估 = %.2f\n　你说“2 格”的事平均要 %.1f 格；排计划时，每件事的量已乘上它。\n" % (s.kappa, 2 * s.kappa)
        text += "估时摆幅 s = %.2f（各件“实 ÷ 估”的标准差）\n　缓冲 B = z·s·√(Σ量²) 用的就是它（现在 z = %g）。\n" % (s.spread, s.z)
        text += "共完成 %d 笔，有效校准 %d 笔，用最近 20 笔计算。" % (total_n, cal_n) if cal_n >= 5 else "共完成 %d 笔（有效校准 %d 笔）：满 3 笔校准系数，满 5 笔校准摆幅。" % (total_n, cal_n)
        self.calib.config(text=text)
        goals, plan, done = s.goals, time_by_goal(self.app.plan), spent_by_goal(ws)
        text = "排的对想的：%s\n" % gap(goals, plan) if sum(plan.values()) else "排的：计划是空的。\n"
        text += "做的对想的：%s\n" % gap(goals, done) if sum(done.values()) else "做的：还没有记录（“做了一格”和“完成”都会记账）。\n"
        text += "错配率 = ½ Σ|目标占比 − 时间占比|\n　= 要挪动多大比例的时间，才能和目标一致。\n　超过 30% 就该想一想：改安排，还是承认权重写错了。"
        self.align.config(text=text)
        self.draw()

    def draw(self):
        """每个目标三根条：想（目标占比）/ 排（计划时间占比）/ 做（实际时间占比）。"""
        cv, app = self.cv, self.app
        cv.delete("all")
        if app.plan is None:
            return
        W = max(cv.winfo_width(), 300)
        sets = [tools.share(app.ws.subject.goals), tools.share(time_by_goal(app.plan)), tools.share(spent_by_goal(app.ws))]
        keys = list(app.ws.subject.goals) + sorted({k for d in sets[1:] for k in d} - set(app.ws.subject.goals))
        top = max([x for d in sets for x in d.values()] + [0.01])
        cv.create_text(10, 6, anchor="nw", font=app.small, fill="#555", text="灰 = 想（目标占比）　彩 = 排（计划时间占比）　空心 = 做（实际时间占比）")
        y = 30
        for key in keys:
            color = app.color(key)
            cv.create_text(76, y + 20, anchor="e", font=app.font, text=key[:5])
            for n, d in enumerate(sets):
                x = d.get(key, 0.0)
                x1 = 84 + (W - 150) * x / top
                cv.create_rectangle(84, y + n * 13, x1, y + n * 13 + 11, fill=("#b0b0b0", color, "white")[n], outline=color if n == 2 else "")
                cv.create_text(x1 + 4, y + n * 13 + 5, anchor="w", font=app.small, fill="#555", text="%.0f%%" % (100 * x))
            y += 50


def register(api):
    api.add_view("review", "复盘", View, order=60)
