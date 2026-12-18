"""内核：方法接口、扩展注册表、工作区。
内核不认识任何具体方法——方法、视图、诊断、认知机制、场景全部由 extensions/ 里的扩展注册进来。"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import sys
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace

from . import tools
from .engine import Timeline, glance, simulate
from .model import Subject, Task
from .tools import INF

FEATURES = ("值", "急", "短", "密", "难", "续", "重要位", "紧急位")  # 公共特征基：方法向量就是它们的权重


class Method:
    """管理方法 = 一个回答“现在做哪件”的规则。扩展只需继承它并实现 rank。"""

    id = ""
    name = ""
    desc = ""
    spec = {}  # 方法谱五格：升（读哪几问）/ 筛 / 排 / 放 / 馈

    def rank(self, st):
        """返回此刻“看得见”的候选，按名次排好，第一名就是现在要做的。"""
        return list(st.cands)

    def interrupt(self, st):
        """正在做的事还没做完，要不要停下来重新决定？（块首、做完、新事务到达时引擎会自动重新决定）"""
        return False


def features(st, t):
    """事务在公共特征基上的坐标（注意力机制里的“键”）。"""
    top_v = st.memo("top_v", lambda: max((c.imp for c in st.cands), default=0) or 1.0)
    top_rho = st.memo("top_rho", lambda: max((st.rho(c) for c in st.cands), default=0) or 1.0)
    left = st.until(t)
    return (
        t.imp / top_v,
        0.0 if left == INF else 1 / (1 + max(left, 0) / st.per_day),
        1 / max(t.hat, 0.25),
        st.rho(t) / top_rho,
        t.e / 3,
        1.0 if t.began is not None else 0.0,
        1.0 if t.imp >= st.subject.x.get("important", 4) else 0.0,
        1.0 if left <= st.subject.x.get("urgent_days", 2) * st.per_day else 0.0,
    )


class Linear(Method):
    """方法向量：得分 = 权重 · 特征。清单法是零向量，截止优先只在“急”上有权重……"""

    def __init__(self, id, name, w, desc="", spec=None):
        self.id, self.name, self.desc, self.spec = id, name, desc, spec or {}
        self.w = tuple(float(w.get(k, 0.0)) for k in FEATURES)

    def rank(self, st):
        parts = {t.id: [w * f for w, f in zip(self.w, features(st, t))] for t in st.cands}
        ranked = sorted(st.cands, key=lambda t: (-sum(parts[t.id]), t.idx))
        top = parts[ranked[0].id]
        st.note = ("主因：" + FEATURES[max(range(len(top)), key=top.__getitem__)]) if any(top) else "按清单顺序"
        return ranked


class Kernel:
    """扩展 API：扩展文件里写 `def register(api): api.add_method(...)`，api 就是这个对象。"""

    KINDS = ("method", "view", "advisor", "cognition", "scenario", "dim", "command")

    def __init__(self):
        self.reg = {k: {} for k in self.KINDS}
        self.hooks = {}
        self.exts = []  # 每个扩展一条记录：id, name, ver, desc, file, enabled, ok, error, provides
        self._ext = None

    def _add(self, kind, id, obj):
        self.reg[kind][id] = obj
        if self._ext is not None:
            self._ext["provides"].append((kind, id))

    # ---- 七个扩展点 ----
    def add_method(self, method):
        """管理方法：Method 的子类实例。"""
        self._add("method", method.id, method)

    def add_view(self, id, title, factory, order=50):
        """视图：factory(parent, app) 返回一个带 refresh() 的 tkinter 部件。"""
        self._add("view", id, dict(id=id, title=title, factory=factory, order=order))

    def add_advisor(self, id, fn):
        """诊断规则：fn(ctx) 返回若干条 dict(level, title, why, fix)。"""
        self._add("advisor", id, fn)

    def add_cognition(self, id, obj):
        """认知机制：对象可实现 perceive / progress / duration 三个钩子中的任意几个。"""
        self._add("cognition", id, obj)

    def add_scenario(self, id, title, fn):
        """示例场景：fn() 返回 Workspace。"""
        self._add("scenario", id, dict(id=id, title=title, fn=fn))

    def add_dim(self, id, label, default=""):
        """自定义维度：给事务向量多加一维，值存在 task.x[id]。"""
        self._add("dim", id, dict(id=id, label=label, default=default))

    def add_command(self, id, title, fn):
        """菜单命令：fn(app)。"""
        self._add("command", id, dict(id=id, title=title, fn=fn))

    def on(self, event, fn):
        """订阅事件：changed / planned / done。"""
        self.hooks.setdefault(event, []).append(fn)

    def emit(self, event, *args):
        for fn in self.hooks.get(event, ()):
            try:
                fn(*args)
            except Exception:  # 一个扩展的回调出错，不能拖垮内核
                traceback.print_exc()

    @property
    def methods(self):
        return self.reg["method"]

    @property
    def cognitions(self):
        return self.reg["cognition"]

    # ---- 加载扩展 ----
    def load(self, ext_dir, disabled=()):
        for path in sorted(Path(ext_dir).glob("*.py")):
            ext = dict(id=path.stem, name=path.stem, ver="", desc="", file=str(path), enabled=path.stem not in disabled, ok=False, error="", provides=[])
            self.exts.append(ext)
            if not ext["enabled"]:
                continue
            self._ext = ext
            try:
                spec = importlib.util.spec_from_file_location("wuwen_ext_" + path.stem, path)
                mod = importlib.util.module_from_spec(spec)
                sys.modules[spec.name] = mod  # 别的扩展可以用 sys.modules["wuwen_ext_文件名"] 借用它
                spec.loader.exec_module(mod)
                ext.update(getattr(mod, "MANIFEST", {}))
                mod.register(self)
                ext["ok"] = True
            except Exception:  # 坏扩展只影响它自己：撤回它已注册的东西，记下错误
                sys.modules.pop("wuwen_ext_" + path.stem, None)
                ext["error"] = traceback.format_exc()
                for kind, id in ext["provides"]:
                    self.reg[kind].pop(id, None)
                ext["provides"] = []
            finally:
                self._ext = None
        return self

    # ---- 排计划 ----
    def plan(self, ws, method=None, cog=(), seed=0, probe=None, tl=None):
        """用某个方法把工作区里的事务投影到时间线上。cog 给出认知机制的 id（试跑时用）。"""
        m = self.methods.get(method or ws.method) or next(iter(self.methods.values()), Method())
        return simulate(m, ws.tasks, ws.subject, tl or ws.timeline(), [self.cognitions[c] for c in cog], seed, probe)

    def diagnose(self, ws, plan, tl):
        """跑一遍所有诊断规则。规则拿到的 ctx 带着 ws / plan / tl / kernel / sts（每条时间线此刻的处境）。"""
        sts = [glance(ws.tasks, ws.subject, tl, lane) for lane in plan.lanes]
        ctx = SimpleNamespace(ws=ws, plan=plan, tl=tl, kernel=self, sts=[st for st in sts if st is not None])
        out = []
        for id, fn in self.reg["advisor"].items():
            try:
                out.extend(fn(ctx) or ())
            except Exception:  # 一条规则出错，不影响别的规则
                out.append(dict(level="提示", title="诊断规则“%s”出错" % id, why=traceback.format_exc().strip().splitlines()[-1], fix="检查提供这条规则的扩展"))
        return sorted(out, key=lambda f: {"危": 0, "警": 1}.get(f["level"], 2))


@dataclass
class Workspace:
    """工作区：一个主体 + 一组事务 + 完成记录，存成一个 JSON 文件。"""

    subject: Subject = field(default_factory=Subject)
    tasks: list = field(default_factory=list)
    method: str = "wuwen"
    start: str = ""  # 规划起点（日期）；空 = 今天
    fromnow: bool = True  # 今天已经过去的格不再排
    log: list = field(default_factory=list)  # 完成记录：id, name, goal, v, est, act, date
    title: str = ""
    path: str = ""

    @classmethod
    def load(cls, path):
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            subject=Subject.from_dict(d.get("subject", {})),
            tasks=[Task.from_dict(t) for t in d.get("tasks", [])],
            method=d.get("method", "wuwen"),
            start=d.get("start", ""),
            fromnow=d.get("fromnow", True),
            log=d.get("log", []),
            title=d.get("title", ""),
            path=str(path),
        )

    def save(self, path=None):
        self.path = str(path or self.path)
        d = dict(title=self.title, method=self.method, start=self.start, fromnow=self.fromnow, subject=self.subject.to_dict(), tasks=[t.to_dict() for t in self.tasks], log=self.log)
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        Path(self.path).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")

    def new_id(self):
        used = {t.id for t in self.tasks}
        n = len(self.tasks) + 1
        while "t%d" % n in used:
            n += 1
        return "t%d" % n

    def get(self, id):
        return next((t for t in self.tasks if t.id == id), None)

    def timeline(self):
        """从规划起点展开时间线（长到盖住最晚的期限与定时），并把事务的日期折算成格。"""
        today = dt.date.today()
        start = dt.date.fromisoformat(self.start) if self.start else today
        clock = dt.datetime.now().strftime("%H:%M") if self.fromnow and start == today else "00:00"
        tl = Timeline(self.subject, start, None, clock)
        marks = []
        for t in self.tasks:
            if t.done:
                continue
            for x in (t.due, t.fixed, getattr(t, "fixed_end", "")):
                s = (x or "").strip()
                if not s or (" " not in s and ":" in s and not s.startswith("+")):
                    continue
                try:
                    marks.append(tl.when(s)[0])
                except ValueError:
                    pass
        days = min(max([self.subject.days] + [d + 1 for d in marks]), 120)
        if days > self.subject.days:
            tl = Timeline(self.subject, start, days, clock)
        tl.bind(self.tasks)
        return tl

    def recalibrate(self):
        """用最近 20 笔带估计量的完成记录重算校准系数与摆幅。"""
        pairs = [(r["est"], r["act"]) for r in self.log if r.get("est", 0) > 0][-20:]
        if len(pairs) >= 3:
            kappa, spread = tools.calibrate(pairs)
            self.subject.kappa = round(min(max(kappa, 0.5), 3.0), 2)
            if spread is not None:
                self.subject.spread = round(min(max(spread, 0.1), 1.0), 2)

    def complete(self, task, actual, *, calibrate=True, note=""):
        """完成一件事：保留事务本体供复查，记一笔完成快照，并按需重算校准系数。"""
        est = (task.p0 or task.p) if calibrate else 0.0
        if calibrate:
            task.p0 = est
        task.done, task.spent = True, actual
        if not task.fixed:
            task.p = 0
        now = dt.datetime.now()
        task.done_at = now.strftime("%Y-%m-%d %H:%M")
        if note:
            task.done_note = note
        self.log.append(
            dict(
                id=task.id,
                name=task.name,
                goal=task.goal,
                v=task.v,
                est=est,
                act=actual,
                date=now.date().isoformat(),
                done_at=task.done_at,
                due=task.due,
                hard=task.hard,
                fixed=task.fixed,
                fixed_end=getattr(task, "fixed_end", ""),
                proj=task.proj,
                note=task.done_note,
            )
        )
        if calibrate:
            self.recalibrate()

    def reopen(self, task):
        """恢复未完成：复查时可把已完成事务退回待办，并撤回它最近一笔完成记录。"""
        if not task.done:
            return
        task.done = False
        task.done_at = ""
        if not task.fixed and not task.inbox:
            task.p = task.p0 or task.spent or 1.0
            task.spent = 0.0
        for idx in range(len(self.log) - 1, -1, -1):
            if self.log[idx].get("id") == task.id:
                self.log.pop(idx)
                break
        self.recalibrate()

    def update_review(self, task=None, log_index=None, *, actual=None, note=None):
        """修改完成复查备注或实际用时，同步更新事务与完成记录并重算校准。"""
        rec = self.log[log_index] if log_index is not None and 0 <= log_index < len(self.log) else None
        if rec is None and task is not None:
            for r in reversed(self.log):
                if r.get("id") == task.id:
                    rec = r
                    break
        if task is None and rec is not None and rec.get("id"):
            task = self.get(rec["id"])
        if note is not None:
            if task is not None:
                task.done_note = note
            if rec is not None:
                rec["note"] = note
        if actual is not None:
            if task is not None:
                task.spent = actual
            if rec is not None:
                rec["act"] = actual
            self.recalibrate()
