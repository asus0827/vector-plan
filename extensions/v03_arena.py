"""方法擂台：同一组事务、同一条时间线，让每个方法各排一遍，比结果向量。
每个方法 = 一条“事务 → 时间线”的投影规则；规则不同，落在时间线上的影子就不同。"""
import tkinter as tk
from tkinter import ttk

from wuwen.kernel import FEATURES

MANIFEST = dict(name="方法擂台", ver="1.0", desc="所有方法在同一组事务上各排一遍，比较结果向量；附方法谱与方法向量")

COLS = (("n", "#", 30), ("name", "方法", 120), ("hard", "保底率", 58), ("soft", "软期限按时", 76), ("early", "价值提前度", 76), ("fit", "精力匹配", 64), ("sw", "切换", 40), ("late", "会误期的硬事务", 180))
SPEC = ("升", "筛", "排", "放", "馈")


class View(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=8)
        self.app, self.rows = app, {}
        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(1, weight=1)
        ttk.Label(self, text="每个方法各排一遍（先比保底率，再比价值提前度）。单击看方法谱，双击改用这个方法。", foreground="#555").grid(row=0, column=0, columnspan=2, sticky="w")
        self.tree = ttk.Treeview(self, columns=[c[0] for c in COLS], show="headings", height=14)
        for cid, title, width in COLS:
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=width, minwidth=24, anchor="w" if width >= 120 else "center", stretch=width >= 120)
        self.tree.tag_configure("cur", background="#fdf0d5")
        self.tree.tag_configure("bad", foreground="#c0392b")
        self.tree.grid(row=1, column=0, sticky="nsew", pady=6)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.show())
        self.tree.bind("<Double-1>", lambda e: app.set_method(self.tree.focus()) if self.tree.focus() in app.kernel.methods else None)
        self.cv = tk.Canvas(self, bg="white", highlightthickness=0, width=300)
        self.cv.grid(row=1, column=1, sticky="nsew", padx=(10, 0), pady=6)
        self.cv.bind("<Configure>", lambda e: self.draw())
        self.spec = tk.Text(self, height=9, wrap="word", font=app.font, relief="flat", bg="#f7f7f7", padx=10, pady=6)
        self.spec.tag_configure("b", font=app.bold)
        self.spec.grid(row=2, column=0, columnspan=2, sticky="ew")

    def refresh(self):
        app, tree = self.app, self.tree
        k, ws = app.kernel, app.ws
        keep = tree.focus() if tree.focus() in k.methods else ws.method
        tree.delete(*tree.get_children())
        res, broken = {}, {}
        for mid in k.methods:
            try:
                res[mid] = app.plan.r if mid == app.plan.method else k.plan(ws, method=mid, tl=app.tl).r
            except Exception as err:  # 一个方法出错，别的照常比
                broken[mid] = "%s: %s" % (type(err).__name__, err)
        order = sorted(res, key=lambda m: (-round(res[m]["hard"], 6), -res[m]["early"]))
        self.rows = {mid: (n, res[mid]) for n, mid in enumerate(order, 1)}
        for mid in order:
            n, r = self.rows[mid]
            late = "、".join(app.name(i) for i in r["late"]) or "—"
            tree.insert("", "end", iid=mid, tags=("cur",) if mid == ws.method else (), values=(n, k.methods[mid].name, "%.0f%%" % (100 * r["hard"]), "%.0f%%" % (100 * r["soft"]), "%.3f" % r["early"], "%.0f%%" % (100 * r["fit"]), r["sw"], late))
        for mid, err in broken.items():
            tree.insert("", "end", iid=mid, tags=("bad",), values=("", k.methods[mid].name, "出错", "", "", "", "", err))
        if tree.exists(keep):
            tree.selection_set(keep)
            tree.focus(keep)
        self.show()
        self.draw()

    def show(self):
        """选中方法的方法谱（五格）和方法向量。"""
        m, text = self.app.kernel.methods.get(self.tree.focus()), self.spec
        text.config(state="normal")
        text.delete("1.0", "end")
        if m is not None:
            text.insert("end", "〔%s〕" % m.name, "b")
            text.insert("end", m.desc + "\n")
            for key in SPEC:  # 方法谱：每格一行
                text.insert("end", "　%s　" % key, "b")
                text.insert("end", m.spec.get(key, "—") + "\n")
            text.insert("end", "方法向量　", "b")
            w = getattr(m, "w", None)
            if w is None:
                text.insert("end", "带筛选或分段规则，写不成一个权重向量（见上面的方法谱）。")
            else:
                text.insert("end", "得分 = " + (" + ".join("%g×%s" % (x, f) for x, f in zip(w, FEATURES) if x) or "0（零向量：照清单顺序做）") + "　　（在公共特征基 " + " ".join(FEATURES) + " 上的权重）")
        text.config(state="disabled")

    def draw(self):
        """散点：横轴价值提前度，纵轴保底率；右上角最好。圆点里的数字是左表的名次。"""
        cv, app = self.cv, self.app
        cv.delete("all")
        if not self.rows:
            return
        W, H = max(cv.winfo_width(), 260), max(cv.winfo_height(), 220)
        xs = [r["early"] for _, r in self.rows.values()]
        ys = [r["hard"] for _, r in self.rows.values()]
        pad = max((max(xs) - min(xs)) * 0.12, 0.01)
        x0, x1, y0 = min(xs) - pad, max(xs) + pad, max(min(min(ys), 0.9) - 0.05, 0.0)
        X = lambda v: 48 + (v - x0) / (x1 - x0) * (W - 70)  # noqa: E731
        Y = lambda v: H - 44 - (v - y0) / (1.03 - y0) * (H - 80)  # noqa: E731
        cv.create_line(48, Y(y0), 48, 24, fill="#888")
        cv.create_line(48, Y(y0), W - 14, Y(y0), fill="#888")
        for k in range(5):
            y = y0 + (1 - y0) * k / 4
            cv.create_line(48, Y(y), W - 14, Y(y), fill="#eee")
            cv.create_text(44, Y(y), anchor="e", font=app.small, fill="#666", text="%.0f%%" % (100 * y))
            x = x0 + (x1 - x0) * k / 4
            cv.create_text(X(x), Y(y0) + 10, font=app.small, fill="#666", text="%.2f" % x)
        cv.create_text(48, 10, anchor="w", font=app.small, text="保底率 ↑（硬期限守住了多少）")
        cv.create_text(W - 14, H - 12, anchor="e", font=app.small, text="价值提前度 →（重要的事多早做完）")
        cv.create_text(W - 16, 30, anchor="e", font=app.small, fill="#59a14f", text="右上角：又稳又早")
        seen = {}
        for mid, (n, r) in self.rows.items():
            cx, cy = X(r["early"]), Y(r["hard"])
            key = (round(cx / 6), round(cy / 6))
            cx += 17 * seen.get(key, 0)  # 结果相同的方法并排画
            seen[key] = seen.get(key, 0) + 1
            cur = mid == app.ws.method
            cv.create_oval(cx - 9, cy - 9, cx + 9, cy + 9, fill="#c0392b" if cur else "#4e79a7", outline="white")
            cv.create_text(cx, cy, font=app.small, fill="white", text=n)


def register(api):
    api.add_view("arena", "方法擂台", View, order=30)
