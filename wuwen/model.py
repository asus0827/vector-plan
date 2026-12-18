"""数据模型：事务向量 Task 与主体向量 Subject，都能与 JSON 互转。"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields

RUNTIME = ("D", "F", "W", "r")  # 运行期字段，不存盘


@dataclass(eq=False)
class Task:
    """事务向量：五问（值、限、量、力、依）把一行待办升成一个向量。"""

    id: str
    name: str
    v: float = 2.0  # 值：目标权重 × 贡献度；项目的中间步骤填 0，值记在最后一步
    p: float = 2.0  # 量：估计还需几格
    p0: float = 0.0  # 最初估计的总量（复盘时用来算校准系数）
    e: int = 2  # 力：1 机械 / 2 一般 / 3 深度
    due: str = ""  # 限·期限 "YYYY-MM-DD HH:MM"，或相对写法 "+2 17:00"（第 2 天）
    hard: bool = False  # 硬期限（必须保底）还是软期限（只是希望）
    fixed: str = ""  # 限·定时开始：固定开始时刻，写法同 due
    fixed_end: str = ""  # 限·定时结束：同日 "15:30" 或 "+2 15:30" / "YYYY-MM-DD HH:MM"
    deps: list = field(default_factory=list)  # 依·前置事务 id
    ctx: str = ""  # 依·情境（地点、工具）
    proj: str = ""  # 所属项目
    goal: str = ""  # 服务的目标领域
    who: str = ""  # 执行者（哪条时间线），空 = 任意
    done: bool = False
    done_at: str = ""  # 完成时刻 "YYYY-MM-DD HH:MM"
    done_note: str = ""  # 完成后的复查备注 / 心得
    inbox: bool = False  # 只记了名字，还没回答五问
    spent: float = 0.0  # 已投入的格数
    x: dict = field(default_factory=dict)  # 扩展自带的维度
    D: int | None = None  # 期限折算成“截止前的可用格数”
    F: list | None = None  # 定时锚点占用的自由时间可用格
    W: object | None = None  # 定时锚点的真实起止窗口 FixedWindow
    r: int = 0  # 第几格才知道有这件事（实验用）

    def to_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if k not in RUNTIME}

    @classmethod
    def from_dict(cls, d: dict) -> "Task":
        known = {f.name for f in fields(cls)} - set(RUNTIME)
        return cls(**{k: v for k, v in d.items() if k in known})


@dataclass
class Subject:
    """主体向量：我在乎什么（目标权重）、我有什么（时间、精力）、我是怎样的（校准、专注）。"""

    name: str = "我"
    goals: dict = field(default_factory=lambda: {"学业": 3, "成长": 2, "健康": 2, "关系": 2, "杂务": 1})
    lanes: list = field(default_factory=lambda: ["我"])  # 时间线：个人 1 条，组织多条
    blocks: list = field(default_factory=lambda: [["08:00", 4, 3], ["14:00", 4, 2], ["19:30", 2, 1]])  # 起点、格数、精力
    slot_min: int = 30  # 一格多少分钟
    days: int = 7  # 规划几天
    off: list = field(default_factory=list)  # 休息日（0 = 周一 … 6 = 周日），这些天不排事
    kappa: float = 1.0  # 校准系数 = 实际用时 / 估计用时
    spread: float = 0.3  # 估时摆幅 = 上述比值的标准差
    z: float = 1.65  # 缓冲的保护倍数（1.65 约对应 95%）
    wip: int = 3  # 在手上限
    delta: float = 0.33  # 切换损耗（格/次）
    tau: float = 0.5  # 走神温度（试跑时用；0 = 完全专注）
    x: dict = field(default_factory=dict)  # 扩展自带的设置

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Subject":
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in known})
