"""试跑：计划是给人执行的。打开走神、切换损耗、精力效率、计划谬误，把这一周“过”很多遍，看每个方法还守得住多少。
上半部分是“此刻的注意力”：当前方法给看得见的候选排了名，注意力机制按温度 τ 把名次变成权重。"""
import sys
import tkinter as tk
from collections import Counter
from tkinter import ttk

from wuwen import tools
from wuwen.engine import glance

MANIFEST = dict(name="试跑", ver="1.0", desc="带着认知机制把计划执行很多遍，比较各方法的稳健性；注意力权重可视化")

COLS = (("name", "方法", 130), ("hard", "保底率", 60), ("kept", "全部守住", 70), ("soft", "软期限按时", 78), ("early", "价值提前度", 78), ("sw", "切换（次）", 70), ("late", "最常误期的事", 190))


class View(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=8)
        self.app = app
        self.rowconfigure(1, weight=2)
        self.rowconfigure(4, weight=3)
        self.columnconfigure(0, weight=1)
        top = ttk.Frame(self)
        top.grid(row=0, column=0, sticky="ew")
        ttk.Label(top, text="此刻的注意力", font=app.bold).pack(side="left")
        ttk.Label(top, text="　走神温度 τ").pack(side="left")
        self.tau = tk.DoubleVar(value=app.ws.subject.tau)
        ttk.Scale(top, from_=0, to=2.5, variable=self.tau, length=220, command=lambda v: self.attend()).pack(side="left", padx=6)
        self.info = ttk.Label(top, foreground="#555")
        self.info.pack(side="left", padx=8)
        self.cv = tk.Canvas(self, bg="white", highlightthickness=0, height=190)
        self.cv.grid(row=1, column=0, sticky="nsew", pady=6)
        self.cv.bind("<Configure>", lambda e: self.attend())
        bar = ttk.Frame(self)
        bar.grid(row=2, column=0, sticky="ew", pady=(6, 0))
        ttk.Label(bar, text="试跑", font=app.bold).pack(side="left")
        self.cog = {}
        for cid, obj in app.kernel.cognitions.items():
            self.cog[cid] = tk.BooleanVar(value=cid in ("wander", "switch"))
            ttk.Checkbutton(bar, text=getattr(obj, "name", cid), variable=self.cog[cid]).pack(side="left", padx=6)
        ttk.Label(bar, text="　遍数").pack(side="left")
        self.runs = tk.StringVar(value="30")
        ttk.Spinbox(bar, from_=5, to=300, increment=5, textvariable=self.runs, width=5).pack(side="left", padx=4)
        ttk.Button(bar, text="开始试跑", command=self.run).pack(side="left", padx=10)
        self.note = ttk.Label(self, foreground="#555", wraplength=880, justify="left", text="勾选要打开的认知机制，点“开始试跑”。计划谬误 = 实际用时比估计平均多三成，外加随机摆动。")
        self.note.grid(row=3, column=0, sticky="w", pady=4)
        self.tree = ttk.Treeview(self, columns=[c[0] for c in COLS], show="headings", height=10)
        for cid, title, width in COLS:
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=width, minwidth=24, anchor="w" if width >= 120 else "center", stretch=width >= 120)
        self.tree.tag_configure("cur", background="#fdf0d5")
        self.tree.grid(row=4, column=0, sticky="nsew")

    def refresh(self):
        self.tau.set(self.app.ws.subject.tau)
        self.attend()

    def attend(self):
        """画出注意力权重：a = softmax((−名次 + 本能) / τ)。"""
        app, cv = self.app, self.cv
        cv.delete("all")
        ws, tau = app.ws, round(self.tau.get(), 2)
        cm, m = sys.modules.get("wuwen_ext_c01_cognition"), app.kernel.methods.get(ws.method)
        st = glance(ws.tasks, ws.subject, app.tl)
        if cm is None or m is None or st is None or not st.cands:
            self.info.config(text="认知机制扩展未启用" if cm is None else "此刻没有可做的事")
            return
        try:
            ranked = list(m.rank(st)) or st.cands
        except Exception:  # 方法扩展出错：这里不画就是了，状态栏已经报过
            return
        a = cm.attention(st, ranked, tau)
        self.info.config(text="τ = %.2f　有效并行数 %.2f（1 = 完全专注）　真去做第一名的概率 %.0f%%" % (tau, tools.n_eff(a), 100 * a[0]))
        W, row = max(cv.winfo_width(), 400), 22
        cv.create_text(10, 4, anchor="nw", font=app.small, fill="#777", text="“%s”此刻让你看见 %d 件候选（看见的越少，越不容易走神）；条越长，注意力越容易落在它上面。有效并行数 = 1/Σa²" % (m.name, len(ranked)))
        for k, (t, w) in enumerate(list(zip(ranked, a))[:7]):
            y = 24 + k * row
            cv.create_text(150, y + row / 2, anchor="e", font=app.font, text=("%d. " % (k + 1)) + t.name[:9])
            cv.create_rectangle(158, y + 3, 158 + (W - 250) * w, y + row - 3, fill=app.color(t.goal), outline="")
            cv.create_text(164 + (W - 250) * w, y + row / 2, anchor="w", font=app.small, fill="#444", text="%.0f%%" % (100 * w))

    def run(self):
        app, tree = self.app, self.tree
        k, ws = app.kernel, app.ws
        cog = [cid for cid, var in self.cog.items() if var.get()]
        try:
            n = min(max(int(self.runs.get()), 1), 300)
        except ValueError:
            n = 30
        ws.subject.tau = round(self.tau.get(), 2)
        tree.delete(*tree.get_children())
        rows = []
        for mid, m in k.methods.items():
            self.note.config(text="正在试跑：%s …" % m.name)
            self.update_idletasks()
            try:
                rs = [k.plan(ws, method=mid, cog=cog, seed=seed, tl=app.tl).r for seed in range(n)]
            except Exception:  # 出错的方法不参加
                continue
            late = Counter(i for r in rs for i in r["late"]).most_common(1)
            mean = lambda key: sum(r[key] for r in rs) / n  # noqa: E731
            rows.append((mid, m.name, mean("hard"), sum(1 for r in rs if not r["late"]) / n, mean("soft"), mean("early"), mean("sw"), "%s（%d / %d 遍）" % (app.name(late[0][0]), late[0][1], n) if late else "—"))
        for mid, name, hard, kept, soft, early, sw, late in sorted(rows, key=lambda r: (-round(r[2], 6), -r[5])):
            tree.insert("", "end", iid=mid, tags=("cur",) if mid == ws.method else (), values=(name, "%.1f%%" % (100 * hard), "%.0f%%" % (100 * kept), "%.0f%%" % (100 * soft), "%.3f" % early, "%.1f" % sw, late))
        names = "、".join(getattr(k.cognitions[c], "name", c) for c in cog) or "无（等于照着纸面计划执行）"
        self.note.config(text="每个方法试跑了 %d 遍。打开的机制：%s；τ = %.2f。保底率 = 守住的硬期限（按重要度加权）的平均；全部守住 = 一个硬期限都没误的遍数占比。" % (n, names, ws.subject.tau))
        return rows


def register(api):
    api.add_view("trial", "试跑", View, order=40)
