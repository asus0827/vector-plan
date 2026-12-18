"""经典排序法：每一种都只是公共特征基上的一个“方法向量”——它读了五问里的哪几问，一眼可见。"""
from wuwen import tools
from wuwen.kernel import Linear

MANIFEST = dict(name="经典排序法", ver="1.0", desc="清单、截止优先、最短优先、价值优先、密度优先、吃青蛙、艾维·李六件事、多线并进")


class TopK(Linear):
    """只让前 k 名“看得见”：给注意力加一个掩码。"""

    def __init__(self, *a, show=6, **k):
        super().__init__(*a, **k)
        self.show = show

    def rank(self, st):
        return super().rank(st)[: self.show]


class Juggle(Linear):
    """多线并进：在最划算的 k 件事之间每格轮换，谁进度落后做谁。用来检验“并行不省时间”。"""

    def __init__(self, *a, k=3, **kw):
        super().__init__(*a, **kw)
        self.k = k

    def rank(self, st):
        top = super().rank(st)[: self.k]
        return sorted(top, key=lambda t: tools.cal(t.p, st.subject.kappa) - t.hat)  # 已做的格数少的在前

    def interrupt(self, st):
        return True


def register(api):
    add = api.add_method
    add(Linear("list", "清单法", {}, "想到什么写什么，从上往下做。",
               dict(升="不读任何一问", 筛="无", 排="写下的先后", 放="顺着做", 馈="划掉")))
    add(Linear("edf", "截止优先", {"急": 1}, "谁先到期先做谁。",
               dict(升="限", 筛="无", 排="期限从早到晚", 放="顺着做", 馈="无")))
    add(Linear("spt", "最短优先", {"短": 1}, "先把小事清掉。",
               dict(升="量", 筛="无", 排="量从小到大", 放="顺着做", 馈="无")))
    add(Linear("value", "价值优先", {"值": 1}, "最重要的事先做（帕累托 / ABC 分级的极限形式）。",
               dict(升="值", 筛="无", 排="值从大到小", 放="顺着做", 馈="无")))
    add(Linear("wspt", "密度优先", {"密": 1}, "每一格换来的价值最大的先做（Smith 规则）。",
               dict(升="值 量 依", 筛="无", 排="值/量 从大到小", 放="顺着做", 馈="无")))
    add(Linear("frog", "吃青蛙", {"难": 1, "值": 0.5}, "每天先做最难、最重要的那件。",
               dict(升="力 值", 筛="无", 排="最费力且重要的在前", 放="早上先做", 馈="无")))
    add(TopK("ivylee", "艾维·李六件事", {"值": 1}, "只列最重要的六件，按顺序一件一件做完。", show=6,
             spec=dict(升="值", 筛="只留六件", 排="值从大到小", 放="一次一件", 馈="没做完的移到明天")))
    add(Juggle("juggle", "多线并进", {"密": 1}, "同时推进最划算的三件事，每格换一件（反面对照）。", k=3,
               spec=dict(升="值 量", 筛="只留三件", 排="值/量 从大到小", 放="每格轮换", 馈="无")))
