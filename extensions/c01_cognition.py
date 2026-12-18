"""认知机制：试跑计划时，让“人”而不是“机器”来执行它。每个机制只实现它关心的钩子。"""
import math

from wuwen import tools
from wuwen.kernel import features

MANIFEST = dict(name="认知机制", ver="1.0", desc="切换损耗、精力效率、注意力（走神）、计划谬误")


class SwitchCost:
    """切换损耗：放下一件没做完的事去做另一件，这一格要损失一截（注意力残留）。"""

    name = "切换损耗"

    def progress(self, st, task, prog, switched):
        return prog - st.subject.delta if switched else prog


class EnergyFit:
    """精力效率：精力低于事务所需的“力”时，按比例降速。"""

    name = "精力效率"

    def progress(self, st, task, prog, switched):
        return prog * min(1.0, st.slot.energy / task.e)


def attention(st, ranked, tau, beta=0.5):
    """注意力权重：分数 = −名次 + β·本能（短的、急的更抢眼），再过 softmax(τ)。β<1 保证 τ→0 时一定选第一名。"""
    scores = []
    for k, t in enumerate(ranked):
        f = features(st, t)
        scores.append(-k + beta * (min(f[2], 1.0) + f[1]) / 2)
    return tools.softmax(scores, tau)


class Wander:
    """走神：人不总是做第一名，而是按注意力权重在“看得见”的候选里抽一件。"""

    name = "注意力（走神）"

    def perceive(self, st, ranked, rng):
        if st.subject.tau <= 0 or len(ranked) < 2:
            return ranked[0]
        if st.current is not None and st.current is ranked[0] and not st.slot.first:
            return ranked[0]  # 正在专注做的事，不在格与格之间走神
        return rng.choices(ranked, attention(st, ranked, st.subject.tau))[0]


class Fallacy:
    """计划谬误：真实用时 = 估计 × 偏差 × 随机摆动（对数正态）。偏差是这个人“真实的”校准系数。"""

    name = "计划谬误"

    def __init__(self, bias=1.3, sigma=0.3):
        self.bias, self.sigma = bias, sigma

    def duration(self, task, subject, rng):
        raw = task.p * self.bias * math.exp(rng.gauss(0, self.sigma) - self.sigma**2 / 2)
        return max(0.5, raw)


def register(api):
    api.add_cognition("switch", SwitchCost())
    api.add_cognition("energy", EnergyFit())
    api.add_cognition("wander", Wander())
    api.add_cognition("fallacy", Fallacy())
