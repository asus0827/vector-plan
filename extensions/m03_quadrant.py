"""四象限法（艾森豪威尔矩阵）：把“值”和“限”各压成 1 比特，再按 重要且紧急 > 重要不紧急 > 紧急不重要 > 其余 排。"""
import tkinter as tk

from wuwen.engine import glance
from wuwen.kernel import Linear, features

MANIFEST = dict(name="四象限法", ver="1.0", desc="方法向量 = 2×重要位 + 1×紧急位；附四象限视图")

NAMES = {3: ("一 重要且紧急", "马上做"), 2: ("二 重要不紧急", "排进日程（给它定时或软期限）"), 1: ("三 紧急不重要", "批处理、委托或缩量"), 0: ("四 不重要不紧急", "删，或放进低能格")}


def quadrant(st, t):
    f = features(st, t)
    return int(2 * f[6] + f[7])


class View(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg="white")
        self.app = app
        self.cv = tk.Canvas(self, bg="white", highlightthickness=0)
        self.cv.pack(fill="both", expand=True)
        self.cv.bind("<Configure>", lambda e: self.refresh())

    def refresh(self):
        cv, app = self.cv, self.app
        cv.delete("all")
        st = glance(app.ws.tasks, app.ws.subject, app.tl)
        if st is None:
            cv.create_text(20, 20, anchor="nw", text="时间线上没有可用格。", font=app.font)
            return
        W, H = max(cv.winfo_width(), 400), max(cv.winfo_height(), 300)
        groups = {q: [] for q in NAMES}
        for t in st.known:
            groups[quadrant(st, t)].append(t)
        thr, days = st.subject.x.get("important", 4), st.subject.x.get("urgent_days", 2)
        cv.create_text(W / 2, 14, text="重要 = 值 ≥ %s（含后继的值）　紧急 = 期限在 %s 天内　——　每一维只留 1 比特" % (thr, days), font=app.font, fill="#555")
        for q, (col, row) in {3: (0, 0), 2: (1, 0), 1: (0, 1), 0: (1, 1)}.items():
            x0, y0 = 10 + col * (W - 20) / 2, 30 + row * (H - 40) / 2
            x1, y1 = x0 + (W - 20) / 2 - 6, y0 + (H - 40) / 2 - 6
            cv.create_rectangle(x0, y0, x1, y1, fill=("#fdecea", "#eaf4fd", "#fff6e0", "#f2f2f2")[3 - q], outline="#bbb")
            ts = groups[q]
            cv.create_text(x0 + 8, y0 + 6, anchor="nw", font=app.bold, text="%s　%d 件 / %g 格" % (NAMES[q][0], len(ts), sum(t.hat for t in ts)))
            cv.create_text(x1 - 8, y0 + 6, anchor="ne", font=app.font, fill="#777", text=NAMES[q][1])
            for n, t in enumerate(sorted(ts, key=lambda t: -t.imp)[: int((y1 - y0 - 34) / 20)]):
                cv.create_text(x0 + 12, y0 + 32 + n * 20, anchor="nw", font=app.font, text="· %s（值 %g，量 %g）" % (t.name, t.v, t.hat))


def register(api):
    api.add_method(Linear("quadrant", "四象限法", {"重要位": 2, "紧急位": 1}, "重要且紧急 → 重要不紧急 → 紧急不重要 → 其余。",
                          dict(升="值、限（各只留 1 比特）", 筛="第四象限建议删除", 排="象限一 > 二 > 三 > 四", 放="象限内按清单顺序", 馈="无")))
    api.add_view("quadrant", "四象限", View, order=50)
