"""扩展样板：照着这个文件写你自己的扩展。它演示了三个扩展点——
一个新维度（“乐”：有多想做）、一个用到这个维度的新方法（凭心情：最想做的先做）、一条新的诊断规则。
不想要它，就在“扩展”视图里停用，或者直接删掉这个文件。"""
from wuwen.kernel import Method

MANIFEST = dict(
    name="扩展样板：凭心情",
    ver="1.0",
    desc="演示怎样加维度、加方法、加诊断规则（“乐”这一维，和按它排序的方法）",
)


def joy(t):
    """事务的“乐”：没填或填的不是数，都当 0。"""
    try:
        return float(t.x.get("joy") or 0)
    except ValueError:
        return 0.0


class Mood(Method):
    id = "mood"
    name = "凭心情"
    desc = "最想做的先做（按“乐”从高到低；一样想做，就照清单顺序）。"
    spec = dict(升="乐", 筛="无", 排="乐从高到低", 放="不看精力", 馈="无")

    def rank(self, st):
        """st 是此刻的处境；返回排好名次的候选，第一名就是现在要做的。"""
        st.note = "最想做的先做"
        return sorted(st.cands, key=lambda t: (-joy(t), t.idx))


def joyless(ctx):
    """诊断规则。ctx 里有：ws 工作区、plan 当前计划、tl 时间线、sts 各线的处境。"""
    marked = [t for t in ctx.ws.tasks if not t.done and str(t.x.get("joy", "")).strip()]
    if len(marked) < 3 or any(joy(t) > 1 for t in marked):
        return []
    return [dict(
        level="提示",
        title="清单上没有一件你想做的事",
        why="填了“乐”的 %d 件事，全都是 0 或 1。" % len(marked),
        fix="加一件纯粹因为喜欢才做的事，哪怕只有一格。全是“应该”的清单撑不久。",
    )]


def register(api):
    # 事务向量多一维：值存在 task.x["joy"]，五问表单里会自动多出一行
    api.add_dim("joy", "乐（0～3：有多想做）")
    api.add_method(Mood())
    api.add_advisor("joyless", joyless)
