"""外壳（相当于浏览器的窗口）：左边是事务表，右边是一排由扩展提供的视图。
外壳不认识任何管理方法——方法、视图、诊断、认知机制、场景、命令全部由 extensions/ 里的扩展注册进来。
启动：双击“启动.bat”，或运行 python -m wuwen。"""
from __future__ import annotations

import datetime as dt
import json
import sys
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from tkinter import font as tkfont

from .engine import _minutes, format_fixed, has_clock, simulate
from .kernel import Kernel, Method, Workspace
from .model import Task

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CFG = DATA / "settings.json"
PALETTE = ("#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#b07aa1", "#76b7b2", "#edc948", "#9c755f", "#ff9da7", "#bab0ac")
WEEK = "一二三四五六日"
MODE_FLEX = "自排（排入自由时间）"
MODE_FIXED = "定时（固定起止时刻）"


def num(text, label, low=None):
    try:
        x = float(text)
    except ValueError:
        raise ValueError("“%s”要填数字。" % label) from None
    if low is not None and x < low:
        raise ValueError("“%s”不能小于 %g。" % (label, low))
    return x


class Form(tk.Toplevel):
    """小表单。rows = [(键, 标签, 类型, 初值, 提示)]；类型："text" 单行 / "lines" 多行 / "check" 勾选 / "readonly" 只读 / 列表 = 下拉 / 字典 {id: 名} = 多选。
    点“确定”时把 {键: 值} 交给 on_ok；on_ok 抛 ValueError 就提示并留在表单里。"""

    def __init__(self, app, title, rows, on_ok, *, ok_label="确定", extra_buttons=()):
        super().__init__(app.root)
        self.title(title)
        self.transient(app.root)
        self.resizable(False, False)
        self.on_ok, self.get, self.widgets, self.vars = on_ok, {}, {}, {}
        body = ttk.Frame(self, padding=14)
        body.pack()
        for n, (key, label, kind, value, hint) in enumerate(rows):
            ttk.Label(body, text=label).grid(row=n, column=0, sticky="ne", padx=(0, 8), pady=3)
            if kind == "readonly":
                w = ttk.Label(body, text=str(value), wraplength=320, justify="left")
                self.get[key] = lambda v=value: v
            elif kind == "check":
                var = tk.BooleanVar(value=bool(value))
                w, self.get[key], self.vars[key] = ttk.Checkbutton(body, variable=var), var.get, var
            elif kind == "lines":
                w = tk.Text(body, width=36, height=4, font=app.font)
                w.insert("1.0", value)
                self.get[key] = lambda w=w: w.get("1.0", "end").strip()
            elif isinstance(kind, dict):
                ids = list(kind)
                w = tk.Listbox(body, selectmode="multiple", exportselection=False, width=36, height=min(6, max(2, len(ids))), font=app.font)
                for i in ids:
                    w.insert("end", kind[i])
                    if i in value:
                        w.selection_set("end")
                self.get[key] = lambda w=w, ids=ids: [ids[k] for k in w.curselection()]
            else:
                var = tk.StringVar(value=str(value))
                w = ttk.Combobox(body, textvariable=var, values=kind, width=34) if isinstance(kind, list) else ttk.Entry(body, textvariable=var, width=36)
                self.get[key], self.vars[key] = var.get, var
            self.widgets[key] = w
            w.grid(row=n, column=1, sticky="w", pady=3)
            ttk.Label(body, text=hint, foreground="#777").grid(row=n, column=2, sticky="w", padx=8)
        bar = ttk.Frame(self, padding=(14, 0, 14, 12))
        bar.pack(fill="x")
        for label, fn in extra_buttons:
            ttk.Button(bar, text=label, command=lambda fn=fn: fn(self)).pack(side="left", padx=(0, 6))
        ttk.Button(bar, text="取消", command=self.destroy).pack(side="right")
        ttk.Button(bar, text=ok_label, command=self.ok).pack(side="right", padx=6)
        self.bind("<Escape>", lambda e: self.destroy())
        self.grab_set()

    def ok(self):
        try:
            self.on_ok({k: g() for k, g in self.get.items()})
        except ValueError as err:
            messagebox.showerror("填写有误", str(err), parent=self)
            return
        self.destroy()


class App:
    """视图扩展拿到的 app 就是它。常用：app.ws 工作区 / app.tl 时间线 / app.plan 当前计划 / app.kernel 内核 /
    app.changed() 数据变了 / app.edit(id) 打开五问 / app.select(id) / app.selected() / app.color(目标) / app.name(id) / app.font / app.bold。"""

    def __init__(self, root, ws=None):
        self.root = root
        self.cfg = json.loads(CFG.read_text(encoding="utf-8")) if CFG.exists() else {}
        self.font = tkfont.nametofont("TkDefaultFont")
        for name in ("TkDefaultFont", "TkTextFont", "TkHeadingFont", "TkMenuFont"):
            tkfont.nametofont(name).configure(family="Microsoft YaHei UI", size=10)
        self.bold = self.font.copy()
        self.bold.configure(weight="bold")
        self.small = self.font.copy()
        self.small.configure(size=8)
        ttk.Style().configure("Treeview", rowheight=24)
        self.kernel = Kernel().load(ROOT / "extensions", self.cfg.get("disabled", ()))
        self.ws = ws or self._last()
        self.tl = self.plan = None
        self.views, self.dirty = {}, False
        self._shell()
        self._mount()
        self.changed(dirty=False)

    def _last(self):
        last = self.cfg.get("last", "")
        if last and Path(last).exists():
            try:
                return Workspace.load(last)
            except (ValueError, TypeError, KeyError):  # 文件坏了就当没有
                pass
        demo = next(iter(self.kernel.reg["scenario"].values()), None)  # 第一次打开：给一个能看、能改的例子
        return demo["fn"]() if demo else Workspace()

    # ---------- 搭窗口 ----------
    def _shell(self):
        root = self.root
        root.geometry("1380x840")
        root.minsize(1000, 600)
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.report_callback_exception = self.report
        self.menu = tk.Menu(root)
        root.config(menu=self.menu)
        top = ttk.Frame(root, padding=(8, 6))
        top.pack(fill="x")
        ttk.Label(top, text="方法").pack(side="left")
        self.method = ttk.Combobox(top, state="readonly", width=16)
        self.method.pack(side="left", padx=6)
        self.method.bind("<<ComboboxSelected>>", lambda e: self.set_method(self._mids[self.method.current()]))
        self.head = ttk.Label(top, foreground="#555")
        self.head.pack(side="left", padx=12)
        self.status = ttk.Label(root, anchor="w", padding=(8, 4), relief="sunken")
        self.status.pack(fill="x", side="bottom")
        pane = ttk.PanedWindow(root, orient="horizontal")
        pane.pack(fill="both", expand=True)
        left = ttk.Frame(pane, padding=(8, 0, 4, 6))
        pane.add(left, weight=0)
        self.nb = ttk.Notebook(pane)
        pane.add(self.nb, weight=1)
        self.nb.bind("<<NotebookTabChanged>>", lambda e: self.refresh())
        ttk.Label(left, text="收集：想到什么先记一笔，回车（以后再回答五问）", foreground="#777").pack(anchor="w")
        self.quick = ttk.Entry(left)
        self.quick.pack(fill="x", pady=(2, 0))
        self.quick.bind("<Return>", lambda e: self.collect())
        filt = ttk.Frame(left)
        filt.pack(fill="x", pady=(4, 0))
        self.show_done = tk.BooleanVar(value=True)
        self.done_chk = ttk.Checkbutton(filt, text="显示已完成", variable=self.show_done, command=self._fill)
        self.done_chk.pack(side="left")
        ttk.Label(filt, text="Ctrl/Shift 多选 · Del 删除", foreground="#888").pack(side="right")
        cols = (("v", "值", 36), ("p", "量", 36), ("e", "力", 30), ("due", "限", 140))
        self.tree = ttk.Treeview(left, columns=[c[0] for c in cols], show="tree headings", selectmode="extended")
        self.tree.heading("#0", text="事务（双击编辑 / 复查）")
        self.tree.column("#0", width=188)
        for cid, title, width in cols:
            self.tree.heading(cid, text=title)
            self.tree.column(cid, width=width, anchor="w" if cid == "due" else "center")
        self.tree.tag_configure("done", foreground="#999")
        self.tree.tag_configure("inbox", foreground="#b36b00")
        self.tree.tag_configure("late", foreground="#c0392b")
        self.tree.pack(fill="both", expand=True, pady=6)
        self.tree.bind("<Double-1>", lambda e: self.open_task(self.tree.focus()) if self.tree.focus() else None)
        self.tree.bind("<Delete>", lambda e: self.delete())
        self.tree.bind("<Control-a>", self._select_all)
        self.tree.bind("<Control-A>", self._select_all)
        bar = ttk.Frame(left)
        bar.pack(fill="x")
        for text, fn in (("新增", lambda: self.edit(None)), ("做了一格", self.tick), ("完成/复查", self.finish), ("删除", self.delete)):
            ttk.Button(bar, text=text, command=fn, width=9).pack(side="left", padx=1)

    def _mount(self):
        """把扩展注册的东西挂到窗口上：菜单里的场景和命令、方法下拉框、右边的视图。"""
        k, menu = self.kernel, self.menu
        menu.delete(0, "end")
        f = tk.Menu(menu, tearoff=0)
        f.add_command(label="新建", command=lambda: self.open(Workspace()))
        f.add_command(label="打开…", command=self.ask_open)
        f.add_command(label="保存", command=self.save)
        f.add_command(label="另存为…", command=lambda: self.save(ask=True))
        s = tk.Menu(f, tearoff=0)
        for sc in k.reg["scenario"].values():
            s.add_command(label=sc["title"], command=lambda sc=sc: self.open(sc["fn"]()))
        f.add_cascade(label="示例场景", menu=s)
        f.add_separator()
        f.add_command(label="退出", command=self.quit)
        menu.add_cascade(label="文件", menu=f)
        menu.add_command(label="主体设置", command=self.settings)
        t = tk.Menu(menu, tearoff=0)
        for c in k.reg["command"].values():
            t.add_command(label=c["title"], command=lambda c=c: self.run(c["fn"]))
        t.add_separator()
        t.add_command(label="重新加载扩展", command=self.reload)
        menu.add_cascade(label="工具", menu=t)
        self._mids = list(k.methods)
        self.method.config(values=[k.methods[m].name for m in self._mids])
        for w in self.views.values():
            self.nb.forget(w)
            w.destroy()
        self.views = {}
        for v in sorted(k.reg["view"].values(), key=lambda v: v["order"]):
            try:
                w = v["factory"](self.nb, self)
            except Exception:  # 一个视图建不起来，别的照常
                w = ttk.Label(self.nb, text="视图“%s”出错：\n%s" % (v["title"], traceback.format_exc()), justify="left")
                w.refresh = lambda: None
            self.views[str(w)] = w
            self.nb.add(w, text=v["title"])

    # ---------- 数据变了 ----------
    def changed(self, dirty=True):
        """事务或主体变了：重排计划，刷新事务表、当前视图和状态栏。"""
        ws = self.ws
        self.dirty = self.dirty or dirty
        if dirty and ws.path:
            ws.save()
        if ws.method not in self.kernel.methods and self._mids:
            ws.method = self._mids[0]
        self.tl = ws.timeline()
        try:
            self.plan = self.kernel.plan(ws, tl=self.tl)
            error = ""
        except Exception:  # 方法扩展出错：退回清单顺序，界面照常能用
            traceback.print_exc()
            self.plan = simulate(Method(), ws.tasks, ws.subject, self.tl)
            error = "方法“%s”出错，暂按清单顺序排。　" % ws.method
        self.kernel.emit("planned", self)
        if ws.method in self._mids:
            self.method.current(self._mids.index(ws.method))
        self.root.title("五问一线 · " + (ws.title or (Path(ws.path).stem if ws.path else "未命名")))
        plan, r, sub = self.plan, self.plan.r, ws.subject
        total = len(plan.slots) * len(plan.lanes)
        used = sum(1 for lane in plan.lanes for i in plan.assign[lane] if i is not None)
        days = plan.slots[-1].day + 1 if plan.slots else 0
        outside = sum(1 for t in plan.tasks.values() if t.anchor and getattr(t, "W", None) is not None and not t.F)
        extra = "（另含 %d 项自由时间外定时）" % outside if outside else ""
        self.head.config(text="规划起点 %s（周%s）　%d 天　自由可用 %d 格，已排 %d 格（%.0f%%）%s　　改了事务或主体，计划自动重排"
                         % (self.tl.start, WEEK[self.tl.start.weekday()], days, total, used, 100 * used / total if total else 0, extra))
        self.status.config(foreground="#c0392b" if error else "#333", text=error + "结果向量　保底率 %.0f%%　｜　软期限按时 %.0f%%　｜　价值提前度 %.2f　｜　精力匹配 %.0f%%　｜　切换 %d 次　｜　会误期的硬事务：%s　　　　校准系数 %.2f　摆幅 %.2f　保护倍数 %g"
                           % (100 * r["hard"], 100 * r["soft"], r["early"], 100 * r["fit"], r["sw"], "、".join(self.name(i) for i in r["late"]) or "无", sub.kappa, sub.spread, sub.z))
        self._fill()
        self.refresh()
        self.kernel.emit("changed", self)

    def _fill(self):
        tree, keep = self.tree, self.tree.focus()
        tree.delete(*tree.get_children())
        late = set(self.plan.r["late"])
        done_count = sum(1 for t in self.ws.tasks if t.done)
        self.done_chk.config(text="显示已完成（%d）" % done_count if done_count else "显示已完成")
        step = self.ws.subject.slot_min
        for t in sorted(self.ws.tasks, key=lambda t: (t.done, not t.inbox)):  # 收件箱在最上，做完的沉底
            if t.done and not self.show_done.get():
                continue
            tag = "done" if t.done else "inbox" if t.inbox else "late" if t.id in late else ""
            due = "定时 " + format_fixed(t.fixed, getattr(t, "fixed_end", ""), t.p, step) if t.fixed else ("硬 " if t.hard else "软 ") + t.due if t.due else ""
            qty = "" if t.inbox else ("%g" % t.spent if t.done and t.spent else ("—" if t.done else "%g" % t.p))
            tree.insert("", "end", iid=t.id, text=("✓ " if t.done else "？ " if t.inbox else "") + t.name, tags=(tag,),
                        values=("" if t.inbox else "%g" % t.v, qty, "" if t.inbox else t.e, due))
        self.select(keep)

    def refresh(self):
        """只刷新当前看得见的那个视图。"""
        w = self.views.get(self.nb.select())
        if w is not None and self.plan is not None:
            w.refresh()

    def report(self, *exc):
        """界面回调里的错误：写到状态栏和标准错误（不弹窗，免得一个扩展的错误刷屏）。"""
        traceback.print_exception(*exc)
        self.status.config(text="出错了：%s: %s" % (exc[0].__name__, exc[1]), foreground="#c0392b")

    def run(self, fn):
        """执行一个扩展命令；出错就弹窗说明。"""
        try:
            fn(self)
        except Exception:
            messagebox.showerror("命令出错", traceback.format_exc(limit=3))

    # ---------- 给视图用的小工具 ----------
    def name(self, id):
        t = self.ws.get(id)
        return t.name if t else str(id)

    def color(self, goal):
        keys = list(self.ws.subject.goals)
        return PALETTE[keys.index(goal) % len(PALETTE)] if goal in keys else "#b8b8b8"

    def _select_all(self, _event=None):
        items = self.tree.get_children()
        if items:
            self.tree.selection_set(items)
            self.tree.focus(items[0])
        return "break"

    def selected_tasks(self):
        ids = self.tree.selection()
        if not ids and self.tree.focus():
            ids = (self.tree.focus(),)
        return [t for i in ids if (t := self.ws.get(i)) is not None]

    def selected(self):
        t = self.ws.get(self.tree.focus())
        if t is not None:
            return t
        tasks = self.selected_tasks()
        return tasks[0] if tasks else None

    def open_task(self, id):
        """双击事务：未完成进五问编辑，已完成进复查详情。"""
        t = self.ws.get(id)
        if t is None:
            return None
        return self.review(t.id) if t.done else self.edit(t.id)

    def select(self, id):
        if id and self.tree.exists(id):
            self.tree.selection_set(id)
            self.tree.focus(id)
            self.tree.see(id)

    def set_method(self, id):
        self.ws.method = id
        self.changed()

    # ---------- 事务：收集、五问、推进、完成、删除 ----------
    def collect(self):
        name = self.quick.get().strip()
        if name:
            self.ws.tasks.append(Task(id=self.ws.new_id(), name=name, inbox=True))
            self.quick.delete(0, "end")
            self.changed()

    def edit(self, id=None):
        """五问：把一行待办升成一个向量。返回表单（测试里可以直接调它的 ok()）。"""
        ws, tl = self.ws, self.tl
        old = ws.get(id) if id else None
        t = old or Task(id=ws.new_id(), name="")
        step = ws.subject.slot_min
        mode_init = MODE_FIXED if t.fixed else MODE_FLEX
        fixed_end_init = getattr(t, "fixed_end", "")
        if not fixed_end_init and t.fixed and has_clock(t.fixed):
            try:
                w0 = tl.fixed_window(t.fixed, t.p)
                if w0 is not None:
                    fixed_end_init = "%02d:%02d" % divmod(w0.end_min, 60) if w0.end_day == w0.start_day else "+%d %02d:%02d" % ((w0.end_day,) + divmod(w0.end_min, 60))
            except ValueError:
                pass
        rows = [
            ("name", "事务", "text", t.name, "动词开头，小到“马上能动手”"),
            ("goal", "① 为了啥 · 目标", list(ws.subject.goals), t.goal, "它服务于哪个目标"),
            ("v", "　　　　 · 值", "text", "%g" % t.v, "0～9：做成了有多大用；项目的中间步骤填 0"),
            ("mode", "② 安排方式", [MODE_FLEX, MODE_FIXED], mode_init, "自排：排入自由时间；定时：固定起止时刻（可落在自由时间外）"),
            ("due", "　 自排 · 期限", "text", t.due, "如 +2 17:00（第 2 天）或 2026-03-05 17:00；没有就空着"),
            ("hard", "　 　　 · 硬期限", "check", t.hard, "误了有不可挽回的后果才算硬（硬的才有保底）"),
            ("fixed", "　 定时 · 开始", "text", t.fixed, "必须带具体时刻，如 +2 14:00 或 2026-03-05 14:00"),
            ("fixed_end", "　 　　 · 结束", "text", fixed_end_init, "同日可只写 15:30，或写 +2 15:30（时长自动换算）"),
            ("p", "③ 要多久 · 量", "text", "%g" % t.p, "自排用：还要几格（一格 %d 分钟）；定时由起止自动换算" % step),
            ("e", "④ 费多大劲 · 力", ["1", "2", "3"], t.e, "1 机械 / 2 一般 / 3 深度"),
            ("deps", "⑤ 靠啥 · 前置", {o.id: o.name for o in ws.tasks if o.id != t.id and not o.done and not o.inbox}, t.deps, "哪些事做完了才能做它（可多选）"),
            ("ctx", "　　　 · 情境", "text", t.ctx, "地点或工具，如 电话、外出"),
            ("proj", "所属项目", "text", t.proj, ""),
        ]
        if len(ws.subject.lanes) > 1:
            rows.append(("who", "谁来做", [""] + list(ws.subject.lanes), t.who, "空着 = 自动分给负荷最轻的人"))
        dims = list(self.kernel.reg["dim"].values())  # 扩展加的维度
        rows += [("x." + d["id"], d["label"], "text", t.x.get(d["id"], d["default"]), "") for d in dims]

        def ok(d):
            if not d["name"].strip():
                raise ValueError("先给事务起个名字。")
            v = num(d["v"], "值", 0)
            if d["e"] not in ("1", "2", "3"):
                raise ValueError("“力”只能是 1、2、3。")
            due_s = d["due"].strip()
            fixed_s = d["fixed"].strip()
            fixed_end_s = d.get("fixed_end", "").strip()
            mode_s = d.get("mode", MODE_FLEX)
            if due_s:
                try:
                    tl.when(due_s)
                except ValueError:
                    raise ValueError("“期限”的写法不对：用 +2 17:00（第 2 天 17 点）或 2026-03-05 17:00。") from None
            if fixed_s:
                if not has_clock(fixed_s):
                    raise ValueError("“定时开始”的写法不对：必须带具体时刻，如 +2 14:00 或 2026-03-05 14:00。")
                try:
                    tl.when(fixed_s)
                except ValueError:
                    raise ValueError("“定时开始”的写法不对：用 +2 14:00 或 2026-03-05 14:00。") from None
            is_fixed = mode_s == MODE_FIXED or bool(fixed_s) or bool(fixed_end_s)
            who_s = d.get("who", t.who).strip()
            if is_fixed:
                if due_s:
                    raise ValueError("定时事务已有固定起止时刻，不能同时设置自排“期限”；请在“安排方式”里二选一。")
                if not fixed_s:
                    raise ValueError("定时事务必须填写“定时开始”（如 +2 14:00）。")
                if not fixed_end_s:
                    raise ValueError("定时事务必须填写“定时结束”（如 15:30 或 +2 15:30）。")
                try:
                    w = tl.fixed_window(fixed_s, 0, fixed_end_s)
                except ValueError:
                    raise ValueError("“定时结束”的写法不对：同日写 15:30，跨日写 +2 15:30 或 2026-03-05 15:30。") from None
                if w is None or w.end_abs <= w.start_abs:
                    raise ValueError("“定时结束”必须晚于“定时开始”。")
                for o in ws.tasks:
                    if o.id == t.id or o.done or o.inbox or not o.fixed:
                        continue
                    try:
                        ow = tl.fixed_window(o.fixed, o.p, getattr(o, "fixed_end", ""))
                    except ValueError:
                        continue
                    same_lane = len(ws.subject.lanes) == 1 or (who_s and o.who == who_s)
                    if ow is not None and same_lane and w.overlaps(ow):
                        raise ValueError("定时冲突：与“%s”（%s）时间重叠。" % (o.name, format_fixed(o.fixed, getattr(o, "fixed_end", ""), o.p, step)))
                p = max(0.5, round((w.end_abs - w.start_abs) / step, 2))
            else:
                p = num(d["p"], "量", 0.5)

            def before(i, seen):  # i 的全部前置（含间接的）
                for a in ws.get(i).deps if ws.get(i) else ():
                    if a not in seen:
                        seen.add(a)
                        before(a, seen)
                return seen

            loop = [self.name(a) for a in d["deps"] if t.id in before(a, set())]
            if loop:
                raise ValueError("依赖成环：“%s”本身要等这件事做完。" % "、".join(loop))
            t.name, t.goal, t.v, t.p, t.e = d["name"].strip(), d["goal"].strip(), v, p, int(d["e"])
            if is_fixed:
                t.due, t.hard, t.fixed, t.fixed_end = "", False, fixed_s, fixed_end_s
                t.p0 = p
            else:
                t.due, t.hard, t.fixed, t.fixed_end = due_s, bool(d["hard"]) and bool(due_s), "", ""
                t.p0 = t.p0 or t.spent + p  # 第一次估的总量，复盘时拿它和实际比
            t.deps, t.ctx, t.proj, t.who, t.inbox = d["deps"], d["ctx"].strip(), d["proj"].strip(), who_s, False
            for dim in dims:
                t.x[dim["id"]] = d["x." + dim["id"]].strip()
            if old is None:
                ws.tasks.append(t)
            self.changed()
            self.select(t.id)

        form = Form(self, "五问：把一行待办升成一个向量", rows, ok)
        form.widgets["mode"].config(state="readonly")

        def sync_mode(clear=False):
            fixed_mode = form.get["mode"]() == MODE_FIXED
            if clear:
                if fixed_mode:
                    form.vars["due"].set("")
                    form.vars["hard"].set(False)
                else:
                    form.vars["fixed"].set("")
                    form.vars["fixed_end"].set("")
            for key in ("due", "hard", "p"):
                keep_legacy = key in ("due", "hard") and bool(form.vars["due"].get().strip())
                form.widgets[key].config(state="disabled" if (fixed_mode and not keep_legacy) else "normal")
            for key in ("fixed", "fixed_end"):
                form.widgets[key].config(state="normal" if fixed_mode else "disabled")

        form.widgets["mode"].bind("<<ComboboxSelected>>", lambda _e: sync_mode(clear=True))
        sync_mode(clear=False)
        return form

    def review(self, id=None, *, log_index=None):
        """已完成事务复查：查看保留的五问与完成快照，记录复查备注，修改实耗或恢复未完成。"""
        ws = self.ws
        rec = ws.log[log_index] if log_index is not None and 0 <= log_index < len(ws.log) else None
        t = ws.get(id) if id else None
        if t is None and rec is not None and rec.get("id"):
            t = ws.get(rec["id"])
        if rec is None and t is not None:
            for idx in range(len(ws.log) - 1, -1, -1):
                if ws.log[idx].get("id") == t.id:
                    rec, log_index = ws.log[idx], idx
                    break
        if t is None and rec is None:
            return None
        step = ws.subject.slot_min
        name = t.name if t else rec.get("name", "")
        goal = t.goal if t else rec.get("goal", "")
        proj = t.proj if t else rec.get("proj", "")
        v = t.v if t else rec.get("v", 0)
        fixed = t.fixed if t else rec.get("fixed", "")
        fixed_end = getattr(t, "fixed_end", "") if t else rec.get("fixed_end", "")
        due = t.due if t else rec.get("due", "")
        hard = t.hard if t else rec.get("hard", False)
        est = rec.get("est", 0) if rec is not None else (0 if (t.inbox or t.fixed) else (t.p0 or 0))
        act = rec.get("act", 0) if rec is not None else t.spent
        done_at = (t.done_at if t and t.done_at else "") or (rec.get("done_at") or rec.get("date", "") if rec else "") or "未记录"
        note_init = (t.done_note if t and t.done_note else "") or (rec.get("note", "") if rec else "")
        if fixed:
            sched = "定时 " + format_fixed(fixed, fixed_end, t.p if t else act, step)
        elif due:
            sched = ("硬期限 " if hard else "软期限 ") + due
        else:
            sched = "自排（无期限）"
        state_text = "已完成（保留在清单中，可复查或恢复未完成）" if (t and t.done) else "已完成（原事务已从清单删除，归档记录仍保留）"
        ratio = ("%.2f" % (act / est)) if est else "不参与校准"
        can_edit_act = est > 0
        rows = [
            ("name", "事务", "readonly", name, ""),
            ("state", "状态", "readonly", state_text, ""),
            ("meta", "目标 / 项目", "readonly", "%s　｜　项目：%s" % (goal or "未分目标", proj or "无"), ""),
            ("snap", "原安排快照", "readonly", "值 %g　｜　%s" % (v, sched), ""),
            ("done_at", "完成时间", "readonly", done_at, ""),
            ("est", "原估量（格）", "readonly", "%g（偏差 实÷估 = %s）" % (est, ratio) if est else "—（定时或收件箱不参与校准）", ""),
            ("actual", "实际用时（格）", "text" if can_edit_act else "readonly", "%g" % act, "改后会同步重算校准系数" if can_edit_act else ""),
            ("note", "复查备注", "lines", note_init, "记录完成结果、经验教训或后续跟进"),
        ]

        def ok(d):
            new_act = num(d["actual"], "实际用时", 0.5) if can_edit_act else None
            ws.update_review(t, log_index, actual=new_act, note=d["note"].strip())
            self.changed()

        def do_reopen(win):
            ws.reopen(t)
            self.changed()
            self.select(t.id)
            win.destroy()

        extras = (("恢复未完成", do_reopen),) if (t is not None and t.done) else ()
        return Form(self, "已完成事务复查 · " + name, rows, ok, ok_label="保存复查", extra_buttons=extras)

    def tick(self):
        """做了一格：已投入 +1，还要的量 −1（估计用完了还没做完，就再留一格）。"""
        t = self.selected()
        if t and not (t.done or t.inbox or t.fixed):
            t.p0 = t.p0 or t.p
            t.spent, t.p = t.spent + 1, max(t.p - 1, 1)
            self.changed()

    def finish(self):
        t = self.selected()
        if not t:
            return
        if t.done:
            return self.review(t.id)
        if t.inbox:
            self.ws.complete(t, 0.0, calibrate=False)
            self.kernel.emit("done", self, t)
        elif t.fixed:
            self.ws.complete(t, t.p, calibrate=False)
            self.kernel.emit("done", self, t)
        else:
            actual = simpledialog.askfloat("完成", "“%s”实际一共用了几格？\n（当初估 %g 格。记下来，系统才能校准你的估计。）" % (t.name, t.p0 or t.p), initialvalue=t.spent or t.p0 or t.p, minvalue=0.5, parent=self.root)
            if actual is None:
                return
            self.ws.complete(t, actual)
            self.kernel.emit("done", self, t)
        self.changed()

    def delete(self):
        tasks = self.selected_tasks()
        if not tasks:
            return
        if len(tasks) == 1:
            prompt = "删除“%s”？" % tasks[0].name
        else:
            preview = "、".join(t.name for t in tasks[:4]) + (" 等" if len(tasks) > 4 else "")
            prompt = "删除选中的 %d 项事务（%s）？" % (len(tasks), preview)
        if messagebox.askyesno("删除", prompt, parent=self.root):
            dead = {t.id for t in tasks}
            self.ws.tasks = [t for t in self.ws.tasks if t.id not in dead]
            for o in self.ws.tasks:
                o.deps = [a for a in o.deps if a not in dead]
            self.changed()

    # ---------- 主体设置 ----------
    def settings(self):
        ws, s = self.ws, self.ws.subject
        rows = [
            ("name", "名字", "text", s.name, ""),
            ("goals", "目标权重", "text", " ".join("%s:%g" % kv for kv in s.goals.items()), "名:权重，空格分开；权重 = 你有多在乎"),
            ("blocks", "自由时间块", "lines", "\n".join("%s %d %d" % tuple(b) for b in s.blocks), "每行：起点 格数 精力（08:00 4 3）或 起-止 精力（08:00-10:00 3）\n只填可自排的自由时间；定时任务自动占格或在自由时间外独立显示"),
            ("slot_min", "一格几分钟", "text", s.slot_min, ""),
            ("days", "规划几天", "text", s.days, "有更晚的期限或定时时会自动延长"),
            ("off", "休息日", "text", " ".join(map(str, s.off)), "0 = 周一 … 6 = 周日，空格分开"),
            ("lanes", "时间线", "text", " ".join(s.lanes), "个人写一个名字；小组写多个，空格分开"),
            ("z", "保护倍数 z", "text", "%g" % s.z, "缓冲 = z × 摆幅 × √(Σ量²)。1.65 ≈ 95%；想更稳就调大"),
            ("kappa", "校准系数", "text", "%g" % s.kappa, "实际 ÷ 估计；完成 3 件事后自动更新"),
            ("spread", "估时摆幅", "text", "%g" % s.spread, "完成 5 件事后自动更新"),
            ("wip", "在手上限", "text", s.wip, "同时开了工的事不超过几件"),
            ("tau", "走神温度", "text", "%g" % s.tau, "试跑时用；0 = 完全专注"),
            ("delta", "切换损耗", "text", "%g" % s.delta, "试跑时用：每次切换损失几格"),
            ("start", "规划起点", "text", ws.start, "YYYY-MM-DD；空着 = 今天"),
            ("fromnow", "从此刻排起", "check", ws.fromnow, "今天已经过去的格不再排"),
        ]

        def ok(d):
            whole = [int(num(d[k], label, low)) for k, label, low in (("slot_min", "一格几分钟", 5), ("days", "规划几天", 1), ("wip", "在手上限", 1))]
            slot_min = whole[0]
            try:
                goals = {k: float(w) for k, w in (item.split(":") for item in d["goals"].replace("：", ":").split())}
                blocks, spans = [], []
                for line in d["blocks"].splitlines():
                    if not line.strip():
                        continue
                    parts = line.split()
                    if len(parts) == 3:
                        a, n, e = parts[0], int(parts[1]), int(parts[2])
                        start_m = _minutes(a)
                        end_m = start_m + n * slot_min
                    elif len(parts) == 2 and ("-" in parts[0] or "–" in parts[0]):
                        sep = "-" if "-" in parts[0] else "–"
                        a, b = parts[0].split(sep, 1)
                        start_m, end_m, e = _minutes(a), _minutes(b), int(parts[1])
                        if end_m <= start_m or (end_m - start_m) % slot_min != 0:
                            raise ValueError("range")
                        n = (end_m - start_m) // slot_min
                    else:
                        raise ValueError("shape")
                    if n < 1 or e not in (1, 2, 3) or end_m > 1440:
                        raise ValueError("bounds")
                    blocks.append([a, n, e])
                    spans.append((start_m, end_m, line.strip()))
                off = [int(x) for x in d["off"].split()]
                if d["start"].strip():
                    dt.date.fromisoformat(d["start"].strip())
            except ValueError:
                raise ValueError("目标权重写成“学业:3 成长:2”；自由时间块每行写成“08:00 4 3”或“08:00-10:00 3”（精力 1～3、时长为一格整数倍、不超过 24:00）；休息日写数字；起点写成 2026-03-02。") from None
            spans.sort()
            for (a1, b1, s1), (a2, b2, s2) in zip(spans, spans[1:]):
                if b1 > a2:
                    raise ValueError("自由时间块不能重叠：“%s”与“%s”有交叉。" % (s1, s2))
            if not goals or not blocks or not d["lanes"].split():
                raise ValueError("至少要有一个目标、一个自由时间块、一条时间线。")
            real = [num(d[k], label, low) for k, label, low in (("z", "保护倍数", 0), ("kappa", "校准系数", 0.1), ("spread", "估时摆幅", 0), ("tau", "走神温度", 0), ("delta", "切换损耗", 0))]
            s.name, s.goals, s.blocks, s.off, s.lanes = d["name"].strip() or "我", goals, blocks, off, d["lanes"].split()  # 全部验过才落笔：填错一格不会改掉一半
            s.slot_min, s.days, s.wip = whole
            s.z, s.kappa, s.spread, s.tau, s.delta = real
            ws.start, ws.fromnow = d["start"].strip(), bool(d["fromnow"])
            self.changed()

        return Form(self, "主体向量：我在乎什么、我有什么、我是怎样的", rows, ok)

    # ---------- 文件 ----------
    def open(self, ws):
        self.ws, self.dirty = ws, False
        if ws.path:
            self.cfg["last"] = ws.path
            self._cfg()
        self.changed(dirty=False)

    def ask_open(self):
        path = filedialog.askopenfilename(initialdir=DATA if DATA.exists() else ROOT, filetypes=[("工作区", "*.json")], parent=self.root)
        if path:
            try:
                self.open(Workspace.load(path))
            except (ValueError, TypeError, KeyError) as err:
                messagebox.showerror("打不开", "这不是一个工作区文件：%s" % err, parent=self.root)

    def save(self, ask=False):
        ws = self.ws
        if ask or not ws.path:
            DATA.mkdir(exist_ok=True)
            path = filedialog.asksaveasfilename(initialdir=DATA, initialfile=(ws.title or "我的事务") + ".json", defaultextension=".json", filetypes=[("工作区", "*.json")], parent=self.root)
            if not path:
                return False
            ws.path = path
        ws.save()
        self.dirty, self.cfg["last"] = False, ws.path
        self._cfg()
        self.changed(dirty=False)
        return True

    def _cfg(self):
        DATA.mkdir(exist_ok=True)
        CFG.write_text(json.dumps(self.cfg, ensure_ascii=False, indent=1), encoding="utf-8")

    def reload(self, disabled=None):
        """重新加载全部扩展（disabled 给出要停用的扩展 id）。新扩展放进 extensions/ 后点它就生效。"""
        if disabled is not None:
            self.cfg["disabled"] = sorted(disabled)
            self._cfg()
        for name in [n for n in sys.modules if n.startswith("wuwen_ext_")]:
            del sys.modules[name]
        self.kernel = Kernel().load(ROOT / "extensions", self.cfg.get("disabled", ()))
        self._mount()
        self.changed(dirty=False)

    def quit(self):
        if self.dirty and not self.ws.path and self.ws.tasks:  # 有路径的工作区每次改动都已自动保存
            ans = messagebox.askyesnocancel("退出", "当前工作区还没有保存过，保存吗？", parent=self.root)
            if ans is None or (ans and not self.save()):
                return
        self.root.destroy()


def main():
    root = tk.Tk()
    try:
        App(root)
    except Exception:
        messagebox.showerror("启动失败", traceback.format_exc())
        raise
    root.mainloop()
