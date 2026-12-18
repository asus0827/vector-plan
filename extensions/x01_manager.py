"""扩展管理：看有哪些扩展、各自提供了什么；停用、启用、重新加载。相当于浏览器的“扩展程序”页。"""
import os
import tkinter as tk
from pathlib import Path
from tkinter import ttk

MANIFEST = dict(name="扩展管理", ver="1.0", desc="列出全部扩展及其提供的内容；停用 / 启用 / 重新加载")

KIND = dict(method="方法", view="视图", advisor="诊断规则", cognition="认知机制", scenario="场景", dim="维度", command="命令")
COLS = (("on", "启用", 44), ("name", "扩展", 130), ("file", "文件", 130), ("gives", "提供", 220), ("state", "状态", 60), ("desc", "说明", 300))
GUIDE = """怎么写一个新扩展（照着 extensions/x02_example.py 改就行）
1. 在 extensions/ 里新建一个 .py 文件，写上 MANIFEST = dict(name=…, ver=…, desc=…)；
2. 写 def register(api):，在里面调用扩展点——
   api.add_method(方法)　api.add_view(id, 标题, 工厂)　api.add_advisor(id, 规则)　api.add_cognition(id, 机制)
   api.add_scenario(id, 标题, 函数)　api.add_dim(id, 标签)　api.add_command(id, 标题, 函数)　api.on(事件, 回调)
3. 回到这里点“应用并重新加载”。扩展出错只影响它自己：这里会显示出错信息，其余功能照常。"""


class View(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=8)
        self.app = app
        self.off = set(app.cfg.get("disabled", ()))
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)
        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky="ew")
        ttk.Button(bar, text="启用 / 停用所选", command=self.toggle).pack(side="left")
        ttk.Button(bar, text="应用并重新加载", command=self.apply).pack(side="left", padx=6)
        ttk.Button(bar, text="打开扩展文件夹", command=self.folder).pack(side="left")
        self.tip = ttk.Label(bar, foreground="#b36b00")
        self.tip.pack(side="left", padx=10)
        self.tree = ttk.Treeview(self, columns=[c[0] for c in COLS], show="headings", height=12)
        for cid, title, width in COLS:
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=width, minwidth=24, anchor="center" if width < 100 else "w", stretch=width >= 200)
        self.tree.tag_configure("bad", foreground="#c0392b")
        self.tree.tag_configure("off", foreground="#999")
        self.tree.grid(row=1, column=0, sticky="nsew", pady=6)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.detail())
        self.tree.bind("<Double-1>", lambda e: self.toggle())
        self.text = tk.Text(self, height=11, wrap="word", font=app.font, relief="flat", bg="#f7f7f7", padx=10, pady=6)
        self.text.grid(row=2, column=0, sticky="ew")

    def refresh(self):
        tree, keep = self.tree, self.tree.focus()
        tree.delete(*tree.get_children())
        for e in self.app.kernel.exts:
            count = {}
            for kind, _ in e["provides"]:
                count[kind] = count.get(kind, 0) + 1
            gives = "　".join("%s %d" % (KIND.get(k, k), n) for k, n in count.items())
            state = "出错" if e["error"] else "正常" if e["enabled"] else "已停用"
            tag = "bad" if e["error"] else "off" if e["id"] in self.off else ""
            tree.insert("", "end", iid=e["id"], tags=(tag,), values=("" if e["id"] in self.off else "✓", e["name"], e["id"] + ".py", gives, state, e["desc"]))
        if tree.exists(keep):
            tree.selection_set(keep)
            tree.focus(keep)
        pending = self.off != set(self.app.cfg.get("disabled", ()))
        self.tip.config(text="有改动还没生效：点“应用并重新加载”" if pending else "")
        self.detail()

    def detail(self):
        e = next((e for e in self.app.kernel.exts if e["id"] == self.tree.focus()), None)
        self.text.config(state="normal")
        self.text.delete("1.0", "end")
        if e is None:
            self.text.insert("end", GUIDE)
        else:
            gives = "　".join("%s:%s" % (KIND.get(k, k), i) for k, i in e["provides"]) or "（无）"
            self.text.insert("end", "%s　%s\n文件：%s\n提供：%s\n%s" % (e["name"], e["ver"], e["file"], gives, ("\n出错信息：\n" + e["error"]) if e["error"] else ""))
        self.text.config(state="disabled")

    def toggle(self):
        id = self.tree.focus()
        if not id:
            return
        if id == Path(__file__).stem:
            self.tip.config(text="扩展管理不能停用自己")
            return
        self.off ^= {id}
        self.refresh()

    def apply(self):
        app, off = self.app, set(self.off)
        app.root.after(10, lambda: app.reload(off))  # 重新加载会销毁本视图，所以放到这次点击处理完之后再做

    def folder(self):
        if hasattr(os, "startfile"):
            os.startfile(Path(__file__).parent)


def register(api):
    api.add_view("manager", "扩展", View, order=90)
