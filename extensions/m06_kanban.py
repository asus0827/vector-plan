"""看板：限制在手数量（WIP），先收尾再拉新；加急的事走快车道，其余先进先出。"""
import tkinter as tk
from tkinter import ttk

from wuwen.kernel import Method

MANIFEST = dict(name="看板", ver="1.0", desc="在手上限 + 拉动式：先收尾、再加急、后先进先出；附看板视图")


class Kanban(Method):
    id = "kanban"
    name = "看板"
    desc = "在手的先做完；没有在手的，就从待办里拉一件（加急的优先，其余先进先出）。"
    spec = dict(升="限（只分加急与否）", 筛="在手上限", 排="先收尾 > 加急 > 先进先出", 放="做完一件再拉下一件", 馈="看流动：在手多 = 周转慢")

    def rank(self, st):
        rush = st.subject.x.get("urgent_days", 2) * st.per_day
        st.note = "先收尾，再拉新"
        return sorted(st.cands, key=lambda t: (t.began is None, st.until(t) > rush, t.idx))


class View(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.head = ttk.Label(self)
        self.head.pack(anchor="w", padx=8, pady=6)
        body = ttk.Frame(self)
        body.pack(fill="both", expand=True, padx=8, pady=4)
        self.cols = []
        self.col_ids = []
        for n, title in enumerate(("待办", "在手", "已完成")):
            body.columnconfigure(n, weight=1)
            body.rowconfigure(1, weight=1)
            label = ttk.Label(body, font=app.bold)
            label.grid(row=0, column=n, sticky="w")
            box = tk.Listbox(body, font=app.font, activestyle="none")
            box.grid(row=1, column=n, sticky="nsew", padx=3)
            box.bind("<Double-1>", lambda _e, n=n, box=box: self._open(n, box))
            self.cols.append((title, label, box))
            self.col_ids.append([])

    def _open(self, col_idx, box):
        sel = box.curselection()
        if sel and sel[0] < len(self.col_ids[col_idx]):
            self.app.open_task(self.col_ids[col_idx][sel[0]])

    def refresh(self):
        ws = self.app.ws
        live = [t for t in ws.tasks if not t.inbox and not t.fixed]
        groups = ([t for t in live if not t.done and t.spent <= 0], [t for t in live if not t.done and t.spent > 0], [t for t in ws.tasks if t.done])
        for n, ((title, label, box), ts) in enumerate(zip(self.cols, groups)):
            label.config(text="%s（%d）" % (title, len(ts)))
            box.delete(0, "end")
            self.col_ids[n] = [t.id for t in ts]
            for t in ts:
                qty = t.p if not t.done else (t.spent or t.p0 or t.p)
                box.insert("end", "%s　%g 格" % (t.name, qty) if qty else t.name)
        hand, wip = len(groups[1]), ws.subject.wip
        self.head.config(text="在手 %d 件 / 上限 %d 件。%s　　（在左边点“做了一格”进入“在手”；双击卡片可编辑或复查。）" % (hand, wip, "超了：先收尾，别再开新的。" if hand > wip else "没超。"), foreground="#c0392b" if hand > wip else "#333")


def register(api):
    api.add_method(Kanban())
    api.add_view("kanban", "看板", View, order=56)
