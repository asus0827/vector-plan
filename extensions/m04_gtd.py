"""GTD（Getting Things Done）：收集 → 清理 → 组织 → 回顾 → 执行。
执行时按四条标准依次筛：日程（硬性的先做）→ 情境 → 可用时间 → 可用精力 → 优先级。"""
from tkinter import ttk

from wuwen.engine import format_fixed, glance
from wuwen.kernel import Method

MANIFEST = dict(name="GTD", ver="1.0", desc="GTD 的执行规则（情境、时间、精力、优先级）与五张清单视图")


class GTD(Method):
    id = "gtd"
    name = "GTD"
    desc = "先看日程，再按 情境 → 时间 → 精力 → 优先级 挑下一步行动。"
    spec = dict(升="限（日程）、依（情境）、量、力、值", 筛="收件箱要先清理；受阻的进“等待”清单", 排="日程 > 情境 > 时间够 > 精力够 > 优先级", 放="按当下的情境挑下一步行动", 馈="每周回顾")

    def rank(self, st):
        ctx = st.prev.ctx if st.prev is not None else ""
        today, block, energy = st.left_today(), st.left_block(), st.slot.energy
        st.note = "日程 → 情境 → 时间 → 精力 → 优先级"
        return sorted(st.cands, key=lambda t: (bool(waiting(t)), st.until(t) > today, bool(ctx) and t.ctx != ctx, t.hat > block, t.e > energy, -t.imp, t.idx))


def waiting(t):
    """在等谁 / 等什么（本扩展自带的维度，存在 task.x["wait"]）。"""
    return str(t.x.get("wait", "")).strip()


class View(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent)
        self.app = app
        self.tree = ttk.Treeview(self, columns=("info",), show="tree headings")
        self.tree.heading("#0", text="清单 / 事务")
        self.tree.heading("info", text="说明")
        self.tree.column("#0", width=360)
        self.tree.column("info", width=420)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<Double-1>", lambda e: app.edit(self.tree.focus()) if app.ws.get(self.tree.focus()) else None)

    def refresh(self):
        tree, ws = self.tree, self.app.ws
        tree.delete(*tree.get_children())
        st = glance(ws.tasks, ws.subject, self.app.tl)
        name = {t.id: t.name for t in ws.tasks}
        live = [t for t in ws.tasks if not t.done and not t.inbox]
        ready = {t.id for t in st.cands} if st else set()

        def group(title, rows, note=""):
            node = tree.insert("", "end", text="%s（%d）" % (title, len(rows)), values=(note,), open=True)
            for t, info in rows:
                tree.insert(node, "end", iid=None if tree.exists(t.id) else t.id, text=t.name, values=(info,))

        group("收件箱", [(t, "还没回答五问") for t in ws.tasks if t.inbox and not t.done], "只记了名字的事：双击它，回答五问（清理）")
        group("日程", sorted([(t, format_fixed(t.fixed, getattr(t, "fixed_end", ""), t.p, ws.subject.slot_min) if t.fixed else t.due) for t in live if t.fixed or (t.hard and t.due)], key=lambda r: r[1]), "定时的事和硬期限：这是“硬地形”")
        go = [t for t in live if t.id in ready and not t.fixed and not waiting(t)]
        for ctx in sorted({t.ctx for t in go}):
            group("下一步行动 @" + (ctx or "任意"), [(t, "量 %g 格，力 %d，值 %g" % (t.p, t.e, t.v)) for t in go if t.ctx == ctx], "现在就能动手的事，按情境分组")
        blocked = lambda t: "、".join(name.get(a, a) for a in t.deps if not (ws.get(a) and ws.get(a).done))  # noqa: E731
        group("等待 / 受阻", [(t, "等：" + (waiting(t) or blocked(t))) for t in live if t not in go and not t.fixed], "前置没完成，或者在等别人（五问表单里的“在等谁”）：现在做不了")
        for proj in sorted({t.proj for t in live if t.proj}):
            nxt = [t.name for t in live if t.proj == proj and t.id in ready]
            group("项目：" + proj, [(t, "") for t in live if t.proj == proj], "下一步行动：" + ("、".join(nxt) or "（没有！项目卡住了）"))


def register(api):
    api.add_method(GTD())
    api.add_dim("wait", "在等谁 / 等什么")  # GTD 的“等待”清单：填了它的事排到最后
    api.add_view("gtd", "GTD 清单", View, order=52)
