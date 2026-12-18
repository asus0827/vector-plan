"""项目管理（关键路径法 CPM）：画出依赖网络，算最早 / 最晚时间和总时差；总时差最小的先做。"""
import tkinter as tk
from tkinter import ttk

from wuwen import tools
from wuwen.engine import glance
from wuwen.kernel import Method

MANIFEST = dict(name="项目管理（关键路径）", ver="1.0", desc="CPM：最早/最晚时间、总时差、关键路径；附项目网络视图")


def table(st):
    """对所有已知事务做一次关键路径计算：{id: (最早开始, 最早完成, 最晚开始, 最晚完成, 总时差)}。"""
    ks = st.everyone
    p = {t.id: t.hat for t in ks}
    pred = {t.id: [a for a in t.deps if a in p] for t in ks}
    due = {t.id: st.raw(t) for t in ks if t.D is not None}
    return tools.cpm(list(p), p, pred, due, max([sum(p.values())] + list(due.values())))  # 没有期限的事，最晚做到全部做完那一刻


class CPM(Method):
    id = "cpm"
    name = "关键路径法"
    desc = "总时差（可以拖多久而不误事）最小的先做。"
    spec = dict(升="依、量、限", 筛="无", 排="总时差从小到大", 放="前置完成即开工", 馈="进度偏差 → 重算关键路径")

    def rank(self, st):
        tb = st.memo("cpm", lambda: table(st))
        st.note = "总时差最小"
        return sorted(st.cands, key=lambda t: (tb[t.id][4], t.idx))


class View(ttk.Frame):
    COLS = (("name", "事务", 200), ("p", "量", 40), ("es", "最早开始", 70), ("ef", "最早完成", 70), ("ls", "最晚开始", 70), ("lf", "最晚完成", 70), ("tf", "总时差", 60), ("crit", "关键", 50))

    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.info = ttk.Label(self, wraplength=900, justify="left")
        self.info.pack(anchor="w", padx=8, pady=6)
        self.tree = ttk.Treeview(self, columns=[c[0] for c in self.COLS], show="headings", height=9)
        for cid, title, width in self.COLS:
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=width, anchor="w" if cid == "name" else "center")
        self.tree.pack(fill="x", padx=8)
        self.cv = tk.Canvas(self, bg="white", highlightthickness=0)
        self.cv.pack(fill="both", expand=True, padx=8, pady=8)
        self.cv.bind("<Configure>", lambda e: self.draw())
        self.rows, self.low = [], 0

    def refresh(self):
        ws = self.app.ws
        st = glance(ws.tasks, ws.subject, self.app.tl)
        self.tree.delete(*self.tree.get_children())
        self.rows = []
        if st is None:
            return
        tb = table(st)
        linked = {t.id for t in st.everyone if t.deps or t.id in st.succ}
        self.rows = [(t, tb[t.id]) for t in sorted(st.everyone, key=lambda t: tb[t.id][0]) if t.id in linked]
        self.low = min((r[4] for _, r in self.rows), default=0)  # 关键路径 = 总时差最小的那一串
        for t, (es, ef, ls, lf, tf) in self.rows:
            self.tree.insert("", "end", values=(t.name, "%g" % t.hat, "%g" % es, "%g" % ef, "%g" % ls, "%g" % lf, "%g" % tf, "是" if tf <= self.low else ""))
        crit = [t.name for t, r in self.rows if r[4] <= self.low]
        total = max((r[1] for _, r in self.rows), default=0)
        self.info.config(text="只列有依赖关系的事务。假设人手足够、能并行时，工期 = %g 格。关键路径（总时差最小的一串）：%s；它还能拖 %g 格。\n关键路径上的事最没有拖的余地；别的事有更多“总时差”可以挪。单人执行时还要看余量账（一个人不能并行）。" % (total, " → ".join(crit) or "无", self.low))
        self.draw()

    def draw(self):
        cv = self.cv
        cv.delete("all")
        if not self.rows:
            cv.create_text(20, 20, anchor="nw", text="没有带依赖的事务。在五问的“靠啥”里填上前置事务，就能看到项目网络。", font=self.app.font)
            return
        W = max(cv.winfo_width(), 400)
        span = max(max(r[3] for _, r in self.rows), 1)
        x = lambda v: 170 + v * (W - 190) / span
        for n, (t, (es, ef, ls, lf, tf)) in enumerate(self.rows):
            y = 16 + n * 24
            cv.create_text(160, y + 8, anchor="e", text=t.name[:11], font=self.app.font)
            cv.create_rectangle(x(ef), y + 4, x(lf), y + 12, outline="#999", dash=(2, 2))  # 总时差：可以挪动的范围
            cv.create_rectangle(x(es), y, x(ef), y + 16, fill="#d9534f" if tf <= self.low else "#5b9bd5", outline="")
        cv.create_text(170, 22 + len(self.rows) * 24, anchor="nw", fill="#666", font=self.app.font, text="红 = 关键路径　蓝 = 非关键　虚线框 = 总时差（可挪动的范围）　横轴单位：格")


def register(api):
    api.add_method(CPM())
    api.add_view("project", "项目网络", View, order=54)
