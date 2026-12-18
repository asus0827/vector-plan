"""把实验结果画成图：python experiments/figures.py（读 experiments/results.json，画进 docs/fig/）。"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

RED, INK, GRAY, BLUE, GREEN, GOLD = "#b5382a", "#2b2b2b", "#8a8a8a", "#2f6690", "#3a7d44", "#c98a1b"
KIND = dict(student="学生周", office="职场周", project="项目型", overload="超载周")
plt.rcParams.update({
    "font.sans-serif": ["Microsoft YaHei", "SimHei"], "axes.unicode_minus": False, "svg.fonttype": "path", "font.size": 9,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.alpha": 0.25, "legend.frameon": False,
    "figure.constrained_layout.use": True,
})


def arena(R):
    fig, axes = plt.subplots(2, 2, figsize=(9, 7.2))
    ids = list(R["names"])
    for ax, kind in zip(axes.flat, R["kinds"]):
        spots = {}
        for m, r in R["e1"][kind].items():  # 结果完全相同的方法合成一个点
            spots.setdefault((r["early"], r["hard"]), []).append(str(ids.index(m) + 1))
        for (x, y), nums in spots.items():
            me = "1" in nums
            ax.scatter(x, y, s=330 if me else 190, color=RED if me else BLUE, alpha=1 if me else 0.85, zorder=4 if me else 3, linewidths=0)
            ax.text(x, y, "/".join(nums), ha="center", va="center", fontsize=7 if len(nums) == 1 else 5.5, color="white", fontweight="bold", zorder=5)
        ax.set_title(KIND[kind], fontsize=10)
        ax.set_xlabel("价值提前度 →")
        ax.set_ylabel("保底率 →")
        ax.margins(x=0.1, y=0.12)
    names = ["%d %s" % (k + 1, R["names"][m]) for k, m in enumerate(ids)]
    fig.supxlabel("　".join(names[:7]) + "\n" + "　".join(names[7:]), fontsize=8.5)
    return fig


def buffer(R):
    fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3.7))
    rows = R["e2a"]["rows"]
    zs = sorted({r["z"] for r in rows})
    for m, c in zip((1, 4, 9, 16), (GRAY, BLUE, GREEN, RED)):
        a.plot(zs, [r["pooled"] for r in rows if r["n"] == m], "o-", color=c, ms=4, label="%d 件事" % m)
    a.plot(zs, [R["e2a"]["phi"][str(z)] for z in zs], "k--", lw=1, label="正态分布的理论值")
    a.set(xlabel="保护倍数 z", ylabel="在“总量 + 缓冲”内做完的比例", title="汇集缓冲的准时率")
    a.legend(fontsize=7.5)
    for (kind, d), c in zip(R["e2b"].items(), (BLUE, GREEN, RED)):
        xs, ys = [r["early"] for r in d["z"].values()], [r["kept"] for r in d["z"].values()]
        b.plot(xs, ys, "o-", color=c, ms=4, label=KIND[kind])
        for z, x, y in zip(d["z"], xs, ys):
            if z in ("0", "1.65", "4"):
                b.annotate("z=" + z, (x, y), xytext=(5, 2), textcoords="offset points", fontsize=6.5, color=c)
        b.scatter(d["ref"]["edf"]["early"], d["ref"]["edf"]["kept"], marker="s", color=c, s=34, zorder=3)
        b.scatter(d["ref"]["wspt"]["early"], d["ref"]["wspt"]["kept"], marker="^", color=c, s=34, zorder=3)
    b.scatter([], [], marker="s", color=GRAY, label="截止优先（同色方块）")
    b.scatter([], [], marker="^", color=GRAY, label="密度优先（同色三角）")
    b.set(xlabel="价值提前度 →", ylabel="硬期限全部守住的周占比 →", title="保费曲线：五问一线法，z 从 0 调到 4")
    b.legend(fontsize=7.5)
    return fig


def attention(R):
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8), sharey=True)
    for ax, (kind, arms) in zip(axes, R["e3a"].items()):
        for (m, d), c in zip(arms.items(), (RED, BLUE, GREEN, GOLD, GRAY, INK)):
            ax.plot([float(t) for t in d], [r["hard"] for r in d.values()], "o-", ms=4, lw=2.4 if m == "wuwen" else 1.2, color=c, label=R["names"][m])
        ax.set(title=KIND[kind], xlabel="走神温度 τ（0 = 完全专注）")
    axes[0].set_ylabel("保底率")
    fig.legend(*axes[0].get_legend_handles_labels(), fontsize=8, ncol=6, loc="outside lower center")
    return fig


def calib(R):
    fig, (a, b) = plt.subplots(1, 2, figsize=(9, 3.5), gridspec_kw=dict(width_ratios=[1.9, 1]))
    kinds = R["e4"]["kinds"]
    arms = list(next(iter(kinds.values()))["arms"])
    groups = [(k, key, lab) for k in kinds for key, lab in (("kept", "全守住的周占比"), ("early", "价值提前度"))]
    w = 0.8 / len(arms)
    for j, (arm, c) in enumerate(zip(arms, (GRAY, GOLD, RED, BLUE, GREEN))):
        a.bar([i + j * w for i in range(len(groups))], [kinds[k]["arms"][arm][key] for k, key, _ in groups], w * 0.9, color=c, label=arm)
    a.set_xticks([i + 0.4 - w / 2 for i in range(len(groups))], ["%s\n%s" % (KIND[k], lab) for k, _, lab in groups], fontsize=8)
    a.set_title("真实用时是估计的 1.4 倍时")
    a.legend(fontsize=7.5, ncol=5, loc="upper center", bbox_to_anchor=(0.5, -0.18), columnspacing=1.0, handlelength=1.2)
    a.grid(axis="x", visible=False)
    b.plot([c["n"] for c in R["e4"]["conv"]], [c["err"] for c in R["e4"]["conv"]], "o-", color=RED)
    b.set(xlabel="记录了几件事的“估计—实际”", ylabel="校准系数的平均误差", title="记几件事就够准？", ylim=(0, None))
    return fig


def focus(R):
    fig, ax = plt.subplots(figsize=(4.8, 3.2))
    for d, c, lab in (("0", BLUE, "切换没有损耗"), ("0.33", RED, "每次切换损失 1/3 格")):
        ax.plot([int(k) for k in R["e3b"]], [r[d]["early"] for r in R["e3b"].values()], "o-", color=c, label=lab)
    ax.set_xticks([1, 2, 3, 4])
    ax.set(xlabel="同时推进几件事", ylabel="价值提前度")
    ax.legend(fontsize=8)
    return fig


def mix(R):
    fig, axes = plt.subplots(1, 3, figsize=(9, 3.3), sharey=True)
    for ax, kind in zip(axes, ("student", "office", "project")):
        e1 = R["e1"][kind]
        pts = [("0", e1["wspt"])] + [(a.split()[2], r) for a, r in R["e1d"]["kinds"][kind].items()] + [("∞", e1["edf"])]
        ax.plot([r["early"] for _, r in pts], [r["kept"] for _, r in pts], "o-", color=BLUE, ms=4, label="方法向量“密 + w·急”（w = 0 是密度优先，w = ∞ 是截止优先）")
        for k, (w, r) in enumerate(pts):
            ax.annotate("w=" + w, (r["early"], r["kept"]), xytext=(3, 5 if k % 2 else -10), textcoords="offset points", fontsize=6.5, color=BLUE)
        ax.scatter(e1["wuwen"]["early"], e1["wuwen"]["kept"], s=110, color=RED, zorder=4, label="五问一线法")
        ax.set(title=KIND[kind], xlabel="价值提前度 →")
        ax.margins(x=0.12, y=0.1)
    axes[0].set_ylabel("硬期限全部守住的周占比 →")
    fig.legend(*axes[0].get_legend_handles_labels(), fontsize=8, ncol=2, loc="outside lower center")
    return fig


def draw(R, out, preview=None):
    """preview 给一个目录，就再存一份 PNG（只为方便人眼检查）。"""
    Path(out).mkdir(parents=True, exist_ok=True)
    for fn in (arena, mix, buffer, attention, calib, focus):
        fig = fn(R)
        fig.savefig(Path(out) / (fn.__name__ + ".svg"))
        if preview:
            fig.savefig(Path(preview) / (fn.__name__ + ".png"), dpi=110)
        plt.close(fig)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    draw(json.loads((root / "experiments" / "results.json").read_text(encoding="utf-8")), root / "docs" / "fig", *sys.argv[1:2])
