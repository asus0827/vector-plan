"""随机场景生成器：学生周、职场周（有临时到达）、项目型、超载周。实验和测试共用。"""
from wuwen.engine import Timeline, simulate
from wuwen.kernel import Method
from wuwen.model import Subject, Task

KINDS = {"student": "学生周", "office": "职场周", "project": "项目型", "overload": "超载周"}
CLOCKS = ("12:00", "17:00", "22:00")


class HardEDF(Method):
    """只看硬期限的截止优先：可行时一定能守住全部硬期限，用来判断一个场景“本来能不能全守住”。"""

    id = "hard-edf"

    def rank(self, st):
        return sorted(st.cands, key=lambda t: (st.until(t, hard=True), t.idx))


def feasible(subject, tasks):
    tl = Timeline(subject)
    return not simulate(HardEDF(), tl.bind(tasks), subject, tl).r["late"]


def _task(n, rng, **k):
    p = k.pop("p", None) or rng.choice((1, 2, 2, 3, 3, 4))
    v = k.pop("v", None)
    v = rng.choice((1, 2, 2, 3, 4, 4, 6, 6, 9)) if v is None else v
    return Task(id="t%d" % n, name="事务%d" % n, v=v, p=p, p0=p, e=k.pop("e", None) or rng.choice((1, 2, 2, 3)), **k)


def _chain(ts, rng, steps, value, due, proj):
    """一个项目：若干步依次依赖，值记在最后一步。"""
    prev = None
    for s in range(steps):
        last = s == steps - 1
        t = _task(len(ts), rng, v=value if last else 0, p=rng.randint(2, 5), proj=proj, deps=[prev] if prev else [], due=due if last else "", hard=last)
        ts.append(t)
        prev = t.id


def _draw(kind, rng):
    ts = []
    if kind in ("student", "overload"):
        s = Subject(blocks=[["08:00", 2, 3], ["14:00", 2, 2], ["19:30", 2, 1]], days=7)
        _chain(ts, rng, 3, rng.choice((6, 9)), "+%d 17:00" % rng.randint(4, 6), "项目")
        for _ in range(rng.randint(3, 4) if kind == "student" else rng.randint(6, 8)):
            ts.append(_task(len(ts), rng, due="+%d %s" % (rng.randint(1, 5), rng.choice(CLOCKS)), hard=True))
        for _ in range(2):
            ts.append(_task(len(ts), rng, v=rng.choice((4, 6)), p=rng.randint(2, 4), due="+%d 22:00" % rng.randint(4, 6)))
        for _ in range(rng.randint(3, 4)):
            ts.append(_task(len(ts), rng))
        load = (0.80, 0.95) if kind == "student" else (1.0, 1.2)
    elif kind == "office":
        s = Subject(blocks=[["09:00", 6, 3], ["14:00", 6, 2]], days=5)
        for d in rng.sample(range(5), 2):
            ts.append(_task(len(ts), rng, v=3, p=2, e=2, fixed="+%d %s" % (d, rng.choice(("10:00", "14:00", "15:00")))))
        _chain(ts, rng, 3, 9, "+%d 12:00" % rng.randint(3, 4), "项目")
        for _ in range(3):
            ts.append(_task(len(ts), rng, p=rng.randint(2, 6), due="+%d 17:00" % rng.randint(1, 4), hard=True))
        for _ in range(2):
            ts.append(_task(len(ts), rng, v=rng.choice((4, 6)), p=rng.randint(3, 6), due="+4 17:00"))
        for _ in range(4):
            ts.append(_task(len(ts), rng, p=rng.randint(2, 6)))
        tl = Timeline(s)
        for _ in range(rng.randint(3, 5)):  # 临时到达：做着做着才冒出来的事，一半带着很近的硬期限
            r = rng.randint(4, 44)
            urgent = rng.random() < 0.5
            t = _task(len(ts), rng, p=rng.randint(1, 3), due=tl.due_at(min(r + rng.randint(4, 12), len(tl.slots))) if urgent else "", hard=urgent)
            t.r = r
            ts.append(t)
        load = (0.80, 0.95)
    else:
        s = Subject(blocks=[["09:00", 4, 3], ["15:00", 4, 2]], days=10)
        for k, value in enumerate((9, 6)):
            base, layers = len(ts), [1, rng.randint(2, 3), rng.randint(1, 2), 1]
            prev, due = [], "+%d 17:00" % rng.randint(6, 9)
            for depth, width in enumerate(layers):  # 分层的依赖网络：每层的事依赖上一层的一到两件
                cur = []
                for _ in range(width):
                    last = depth == len(layers) - 1
                    t = _task(len(ts), rng, v=value if last else 0, p=rng.randint(2, 6), proj="项目%d" % (k + 1), deps=rng.sample(prev, min(len(prev), rng.randint(1, 2))), due=due if last else "", hard=last)
                    ts.append(t)
                    cur.append(t.id)
                prev = cur
        for _ in range(5):
            ts.append(_task(len(ts), rng, p=rng.randint(2, 6)))
        for _ in range(2):
            ts.append(_task(len(ts), rng, p=rng.randint(2, 5), due="+%d 17:00" % rng.randint(2, 8), hard=True))
        load = (0.75, 0.9)
    return s, ts, load


def instance(kind, rng):
    """生成一个场景：负荷落在目标区间；除“超载周”外，保证硬期限本来守得住。"""
    while True:
        s, ts, (lo, hi) = _draw(kind, rng)
        cap = len(Timeline(s).slots) - sum(t.p for t in ts if t.fixed)
        work = sum(t.p for t in ts if not t.fixed)
        if not lo * cap <= work <= hi * cap:
            continue
        order = [t for t in ts if not t.fixed]
        rng.shuffle(order)  # 清单上的先后是随手写下的先后
        ts = [t for t in ts if t.fixed] + order
        if kind == "overload":
            if feasible(s, ts):
                continue
        elif not feasible(s, ts):
            continue
        return s, ts
