"""界面检验：外壳、每个视图扩展、两张表单、诊断规则、导出、扩展的停用与重新加载。
真的建一个窗口来跑（约两三秒）；没有显示器时整份跳过。运行：python -m pytest tests -q"""
import os
import sys
import time
import tkinter as tk
import traceback
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import wuwen.app as shell  # noqa: E402
from wuwen.engine import simulate  # noqa: E402
from wuwen.kernel import Kernel, Method, Workspace  # noqa: E402
from wuwen.model import Subject, Task  # noqa: E402

TABS = ["时间线", "今日行动单", "方法擂台", "试跑", "四象限", "GTD 清单", "项目网络", "看板", "复盘", "诊断", "扩展"]


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    try:
        root = tk.Tk()
    except tk.TclError:
        pytest.skip("没有显示器，界面检验跳过")
    data = tmp_path_factory.mktemp("data")
    patch = pytest.MonkeyPatch()
    patch.setattr(shell, "DATA", data)  # 不碰用户真正的数据目录
    patch.setattr(shell, "CFG", data / "settings.json")
    patch.delattr(os, "startfile", raising=False)  # 导出时别真的弹出记事本
    a = shell.App(root, Workspace())
    a.errors = []
    root.report_callback_exception = lambda *exc: a.errors.append("".join(traceback.format_exception(*exc)))
    yield a
    patch.undo()
    root.destroy()


def scenario(app, id):
    ws = app.kernel.reg["scenario"][id]["fn"]()
    ws.start = "2026-03-02"  # 固定在一个周一：结果与哪天运行无关
    app.open(ws)
    return ws


def view(app, title):
    tab = next(t for t in app.nb.tabs() if app.nb.tab(t, "text") == title)
    app.nb.select(tab)
    app.root.update()
    return app.views[tab]


def fill(form, **change):
    """表单现在的取值，改掉其中几项。"""
    return {**{k: get() for k, get in form.get.items()}, **change}


# ---------- 外壳与视图 ----------
def test_every_view_on_every_scenario_and_method(app):
    assert all(e["ok"] for e in app.kernel.exts), [e["error"] for e in app.kernel.exts if not e["ok"]]
    assert [app.nb.tab(t, "text") for t in app.nb.tabs()] == TABS
    for sid in app.kernel.reg["scenario"]:
        scenario(app, sid)
        for title in TABS:
            view(app, title).refresh()
            for mid in app.kernel.methods:  # 换方法：计划重排，当前视图跟着刷新
                app.set_method(mid)
                assert app.plan.method == mid and "出错" not in app.status.cget("text"), (sid, title, mid)
    assert app.errors == []


def test_empty_workspace(app):
    app.open(Workspace())
    for title in TABS:
        view(app, title).refresh()
    assert app.plan.r["late"] == [] and app.errors == []


def test_xiaolin_matches_the_paper(app):
    """理论 PDF 里的贯穿算例：界面上看到的数字要和文中的一致。"""
    scenario(app, "xiaolin")
    r = app.plan.r
    assert (r["hard"], r["soft"], r["late"], r["sw"]) == (1, 1, [], 0) and round(r["early"], 3) == 0.514 and round(r["fit"], 2) == 0.74
    today = view(app, "今日行动单")
    rows = [today.today.item(i, "values") for i in today.today.get_children()]
    assert [(v[0], v[2]) for v in rows] == [("08:00–09:00", "实验报告"), ("14:00–15:00", "实验报告"), ("19:30–20:00", "给家里打电话"), ("20:00–20:30", "交报销单")]
    assert [v[4] for v in rows] == ["配位：此刻精力 3，它的力是 2", "接着做", "择优：线上最靠前", "配位：此刻精力 1，它的力是 1"]
    ledger = [today.ledger.item(i, "values") for i in today.ledger.get_children()]
    assert ledger[0] == ("高数作业", "12", "3", "9", "2", "7") and ledger[1] == ("实验报告", "14", "7", "7", "3", "4")
    assert "最小净余量 4 格" in today.say.cget("text")
    line = [today.line.item(i, "values")[1] for i in today.line.get_children()]
    assert line[:3] == ["给家里打电话", "实验报告", "高数作业"] and len(line) == 12


def test_arena_ranks_methods(app):
    scenario(app, "xiaolin")
    arena = view(app, "方法擂台")
    assert arena.tree.get_children()[0] == "wuwen" and set(arena.tree.get_children()) == set(app.kernel.methods)
    arena.tree.focus("edf")
    arena.show()
    assert "截止优先" in arena.spec.get("1.0", "end") and "得分 = " in arena.spec.get("1.0", "end")


def test_trial_run_with_cognition(app):
    scenario(app, "xiaolin")
    trial = view(app, "试跑")
    trial.runs.set("3")
    rows = {r[0]: r for r in trial.run()}  # (方法 id, 名, 保底率, 全部守住, 软期限按时, 提前度, 切换, 最常误期)
    assert set(rows) == set(app.kernel.methods) and len(trial.tree.get_children()) == len(rows)
    assert rows["wuwen"][2] == 1 and rows["wuwen"][2] > rows["list"][2]  # 走神时，掩码清单照样保底
    assert "有效并行数" in trial.info.cget("text")


def test_method_error_falls_back(app):
    class Broken(Method):
        id, name = "broken", "坏方法"

        def rank(self, st):
            raise RuntimeError("坏方法")

    scenario(app, "xiaolin")
    app.kernel.add_method(Broken())
    try:
        app.set_method("broken")
        assert "出错" in app.status.cget("text") and app.plan is not None
        arena = view(app, "方法擂台")
        arena.refresh()
        assert arena.tree.item("broken", "values")[2] == "出错"  # 一个方法坏了，别的照常比
    finally:
        del app.kernel.methods["broken"]
        app.set_method("wuwen")


# ---------- 事务：收集、五问、推进、完成 ----------
def test_collect_then_five_questions(app):
    ws = scenario(app, "xiaolin")
    app.quick.insert(0, "准备班会发言")
    app.collect()
    t = ws.tasks[-1]
    assert t.inbox and t.id not in app.plan.tasks and app.tree.item(t.id, "text").startswith("？")
    form = app.edit(t.id)
    for bad, hint in ((dict(name=" "), "名字"), (dict(v="很高"), "数字"), (dict(p="0"), "不能小于"), (dict(e="5"), "只能是"), (dict(due="后天"), "写法"), (dict(fixed="25:00"), "写法")):
        with pytest.raises(ValueError, match=hint):
            form.on_ok(fill(form, **bad))
    assert t.inbox  # 填错了：什么都没改
    form.on_ok(fill(form, goal="关系", v="5", p="2", e="1", due="+3 20:00", hard=True, deps=["f"], **{"x.joy": "3"}))
    form.destroy()
    assert not t.inbox and (t.goal, t.v, t.p, t.e, t.hard, t.deps, t.x["joy"]) == ("关系", 5, 2, 1, True, ["f"], "3")
    assert app.plan.tasks[t.id].C > app.plan.tasks["f"].C and app.tree.focus() == t.id
    form = app.edit("f")  # 依赖不能成环：高数作业不能反过来等它
    with pytest.raises(ValueError, match="成环"):
        form.on_ok(fill(form, deps=[t.id]))
    form.destroy()
    assert app.errors == []


def test_tick_finish_and_calibrate(app, monkeypatch):
    ws = scenario(app, "xiaolin")
    done = []
    app.kernel.on("done", lambda a, t: done.append(t.id))
    app.select("f")
    app.tick()
    f = ws.get("f")
    assert (f.spent, f.p, f.p0) == (1, 2, 3)
    for i, actual in (("f", 5), ("e", 6), ("g", 4)):  # 估 3 + 4 + 3 = 10 格，实际用了 15 格
        monkeypatch.setattr(shell.simpledialog, "askfloat", lambda *a, actual=actual, **k: actual)
        app.select(i)
        app.finish()
    assert done == ["f", "e", "g"] and ws.subject.kappa == 1.5 and "校准系数 1.50" in app.status.cget("text")
    assert app.tree.item("f", "text").startswith("✓") and "f" not in app.plan.tasks
    assert app.plan.assign["我"].count("c") == 6  # 竞赛选题调研估 4 格，乘上校准系数 1.5，计划里给它留 6 格
    review = view(app, "复盘")
    assert len(review.tree.get_children()) == 3 and "= 1.50" in review.calib.cget("text") and "做的对想的" in review.align.cget("text")
    monkeypatch.setattr(shell.messagebox, "askyesno", lambda *a, **k: True)
    app.select("a1")
    app.delete()
    assert ws.get("a1") is None and ws.get("a2").deps == []  # 删掉前置，后继不再等它


def test_subject_settings(app):
    ws = scenario(app, "xiaolin")
    form = app.settings()
    for bad in (dict(goals="学业3"), dict(blocks="八点 4 3"), dict(blocks="08:00 4 5"), dict(start="三月二日"), dict(lanes=" "), dict(blocks="09:00 6 3", z="-1")):
        with pytest.raises(ValueError):
            form.on_ok(fill(form, **bad))
    assert ws.subject.blocks == [["08:00", 2, 3], ["14:00", 2, 2], ["19:30", 2, 1]]  # 填错一格，不会改掉一半
    form.on_ok(fill(form, goals="学业:3 健康：1", blocks="08:00 4 3\n14:00 2 2", z="0", off="6"))
    form.destroy()
    s = ws.subject
    assert s.goals == {"学业": 3, "健康": 1} and s.blocks == [["08:00", 4, 3], ["14:00", 2, 2]] and (s.z, s.off) == (0, [6])
    assert len(app.plan.slots) == 36 and "保护倍数 0" in app.status.cget("text")  # 六天（周日休息）× 6 格


def test_save_and_reopen(app, tmp_path):
    ws = scenario(app, "office")
    ws.path = str(tmp_path / "w.json")
    assert app.save() and shell.CFG.exists() and not app.dirty
    app.select("r")
    app.tick()  # 有路径的工作区：每次改动自动存盘
    again = Workspace.load(ws.path)
    assert again.get("r").spent == 1 and [t.to_dict() for t in again.tasks] == [t.to_dict() for t in ws.tasks]
    assert shell.App._last(app).title == "职场一周"  # 下次启动接着上次的文件


# ---------- 诊断 ----------
def titles(app, ws):
    app.open(ws)
    found = app.kernel.diagnose(ws, app.plan, app.tl)
    assert all(set(f) == {"level", "title", "why", "fix"} and f["why"] and f["fix"] for f in found)
    assert [f["level"] for f in found] == sorted((f["level"] for f in found), key=["危", "警", "提示"].index)
    shown = view(app, "诊断").text.get("1.0", "end")
    assert all(f["title"] in shown for f in found)
    return [f["level"] + "：" + f["title"] for f in found]


def has(found, start):
    return any(f.startswith(start) for f in found)


def test_advisor_rules(app):
    s = Subject(goals={"学业": 3, "健康": 3}, blocks=[["08:00", 2, 2]], days=3, wip=1)  # 一共 6 格，没有高精力时段
    sick = Workspace(subject=s, fromnow=False, start="2026-03-02", tasks=[
        Task(id="a", name="大作业", goal="学业", v=5, p=5, e=3, due="+1 09:00", hard=True),  # 期限前只有 4 格
        Task(id="b", name="刷手机", goal="学业", v=0, p=2, spent=1),
        Task(id="c", name="读书笔记", goal="学业", v=3, p=2, spent=1, due="+0 08:30"),
    ] + [Task(id="i%d" % n, name="想法 %d" % n, inbox=True) for n in range(3)])
    found = titles(app, sick)
    for start in ("危：事情比时间多", "警：这条时间线排不下", "警：时间没有花在你在乎的事上（错配率 50%）", "警：同时开了 2 件事（在手上限 1）", "提示：收件箱里有 3 件事", "提示：有 1 件事太大",
                  "提示：深度工作比高能时段多", "提示：还没有校准记录（0 / 3）", "提示：目标“健康”很重要", "提示：有 1 件事既没有价值", "提示：1 个软期限会被挤掉"):
        assert has(found, start), (start, found)
    assert not has(found, "危：按“")  # 本来就做不完的，不怪方法
    tight = Workspace(subject=Subject(blocks=[["08:00", 4, 3]], days=2), fromnow=False, start="2026-03-02", tasks=[Task(id="a", name="交表", goal="学业", v=3, p=3, due="+0 10:00", hard=True)])
    assert has(titles(app, tight), "警：硬期限守得住，但已经没有犯错的余地")  # 毛余量 1 格，该留 2 格缓冲
    ws = scenario(app, "xiaolin")
    ws.method = "list"
    assert has(titles(app, ws), "危：按“清单法”做，会误 4 个硬期限")
    ws.method = "wuwen"
    assert titles(app, ws) == ["提示：还没有校准记录（0 / 3）"]
    ws.log = [dict(id="x", name="旧事", goal="学业", v=1, est=2, act=3, date="2026-03-01")] * 3
    ws.subject.kappa = 1.5
    found = titles(app, ws)
    assert has(found, "提示：你平均要花估计的 1.50 倍时间") and has(found, "危：事情比时间多")  # 每件事都要多花五成：这一周就做不完了
    assert app.errors == []


def test_broken_advisor_rule_is_reported_not_fatal(app):
    ws = scenario(app, "xiaolin")
    app.kernel.add_advisor("boom", lambda ctx: 1 / 0)
    try:
        assert has(titles(app, ws), "提示：诊断规则“boom”出错")
    finally:
        del app.kernel.reg["advisor"]["boom"]


# ---------- 命令与扩展 ----------
def test_commands(app):
    ws = scenario(app, "team")
    cmd = app.kernel.reg["command"]
    text = cmd["paper"]["fn"](app).read_text(encoding="utf-8-sig")
    assert all(x in text for x in ("一、今日清单", "二、余量账（甲）", "三、一线（丙）", "四、收工三问", ws.subject.name, "需求与分工"))
    scenario(app, "xiaolin")
    text = cmd["paper"]["fn"](app).read_text(encoding="utf-8-sig")
    assert "高数作业：D 12 − P 3 − B 2 = 7" in text and " 1. 给家里打电话（4.00 / —）" in text
    card = cmd["card"]["fn"](app)
    app.root.update()
    card.destroy()
    assert app.errors == []


def test_example_extension_adds_a_dimension_and_a_method(app):
    ws = scenario(app, "xiaolin")
    assert "joy" in app.kernel.reg["dim"] and "wait" in app.kernel.reg["dim"]
    ws.get("j").x["joy"] = "3"  # 最想做的是整理宿舍
    app.set_method("mood")
    assert next(i for i in app.plan.assign["我"] if i) == "j"
    for i in "bcd":
        ws.get(i).x["joy"] = "1"
    ws.get("j").x["joy"] = "0"
    assert has(titles(app, ws), "提示：清单上没有一件你想做的事")
    ws.get("i").x["wait"] = "等妈妈下班"  # GTD：在等别人的事进“等待”清单，排到最后
    app.set_method("gtd")
    assert [i for i in app.plan.assign["我"] if i][-1] == "i"


def test_disable_and_reload_extensions(app):
    scenario(app, "xiaolin")
    manager = view(app, "扩展")
    assert len(manager.tree.get_children()) == len(app.kernel.exts) >= 16
    manager.tree.focus("x01_manager")
    manager.toggle()
    assert not manager.off and "不能停用自己" in manager.tip.cget("text")
    manager.tree.focus("x02_example")
    manager.toggle()
    manager.apply()  # 重新加载排在这次点击之后
    time.sleep(0.05)
    app.root.update()
    assert "mood" not in app.kernel.methods and "joy" not in app.kernel.reg["dim"] and "joyless" not in app.kernel.reg["advisor"]
    assert [app.nb.tab(t, "text") for t in app.nb.tabs()] == TABS and len(app.method.cget("values")) == len(app.kernel.methods)
    assert next(e for e in app.kernel.exts if e["id"] == "x02_example")["enabled"] is False
    app.reload(disabled=["m01_wuwen"])  # 连主方法都可以拿掉：外壳和别的视图照常
    assert "wuwen" not in app.kernel.methods and app.ws.method in app.kernel.methods
    for title in TABS:
        view(app, title).refresh()
    app.reload(disabled=[])
    app.set_method("wuwen")
    assert "mood" in app.kernel.methods and round(app.plan.r["early"], 3) == 0.514 and app.errors == []


def test_paper_samples_work(app, tmp_path):
    """理论 PDF 附录 B 里的两个示例扩展（docs/paper/samples/）：原样放进扩展目录就能用。"""
    for f in (ROOT / "docs" / "paper" / "samples").glob("*.py"):
        (tmp_path / f.name).write_text(f.read_text(encoding="utf-8"), encoding="utf-8")
    k = Kernel().load(tmp_path)
    assert [e["ok"] for e in k.exts] == [True, True], [e["error"] for e in k.exts]
    ws = scenario(app, "xiaolin")
    app.set_method("wuwen")
    assert simulate(k.methods["mix"], ws.tasks, ws.subject, app.tl).r["hard"] == 1
    box = k.reg["view"]["finish"]["factory"](app.nb, app)
    box.refresh()
    assert box.size() == 13 and box.get(0) == "第 4 格做完：实验报告"
    box.destroy()


def test_multiselect_and_delete_key(app, monkeypatch):
    """支持多选（含全选）和 Delete 键批量删除示例事务，并自动清理悬空前置依赖。"""
    ws = scenario(app, "xiaolin")
    prompts = []
    monkeypatch.setattr(shell.messagebox, "askyesno", lambda title, msg, **k: (prompts.append(msg), True)[1])
    app.tree.selection_set(("a1", "i", "j"))
    app.tree.focus("a1")
    app.delete()
    assert len(prompts) == 1 and "3 项" in prompts[0]
    assert all(ws.get(x) is None for x in ("a1", "i", "j"))
    assert ws.get("a2").deps == []
    # 全选 + 绑定 Delete 回调一键清空剩余示例
    app._select_all()
    assert len(app.tree.selection()) == len(ws.tasks)
    app.delete()
    assert ws.tasks == [] and app.errors == []


def test_fixed_mode_free_blocks_and_conflict_validation(app):
    """自排 / 定时起止 / 自由时间三者边界清晰：自由时间外定时不占自由格、冲突表单拦截、旧冲突数据可诊断。"""
    ws = Workspace(subject=Subject(blocks=[["08:00", 4, 3], ["14:00", 4, 2]], days=2), fromnow=False, start="2026-03-02", tasks=[
        Task(id="t1", name="读论文", goal="学业", v=4, p=2),
    ])
    app.open(ws)
    # 自由时间块支持 起-止 写法，并拦截重叠块
    sf = app.settings()
    with pytest.raises(ValueError, match="重叠"):
        sf.on_ok(fill(sf, blocks="08:00-10:00 3\n09:30-11:00 2"))
    sf.on_ok(fill(sf, blocks="08:00-10:00 3\n14:00-16:00 2"))
    sf.destroy()
    assert ws.subject.blocks == [["08:00", 4, 3], ["14:00", 4, 2]]
    # 新增自由时间外的定时任务（10:00–11:30）
    form = app.edit(None)
    for bad in (
        dict(name="课", mode=shell.MODE_FIXED, fixed="+0 10:00", fixed_end="11:30", due="+0 17:00"),
        dict(name="课", mode=shell.MODE_FIXED, fixed="+0 10:00", fixed_end=""),
        dict(name="课", mode=shell.MODE_FIXED, fixed="+0 11:30", fixed_end="10:00"),
        dict(name="课", mode=shell.MODE_FIXED, fixed="+0", fixed_end="11:30"),
    ):
        with pytest.raises(ValueError):
            form.on_ok(fill(form, **bad))
    form.on_ok(fill(form, name="高数课", goal="学业", v="3", mode=shell.MODE_FIXED, fixed="+0 10:00", fixed_end="11:30", e="2"))
    form.destroy()
    cls_task = next(t for t in ws.tasks if t.name == "高数课")
    assert cls_task.p == 3 and cls_task.due == "" and cls_task.F == []
    assert "另含 1 项自由时间外定时" in app.head.cget("text")
    # 定时重叠在表单拦截
    form2 = app.edit(None)
    with pytest.raises(ValueError, match="定时冲突"):
        form2.on_ok(fill(form2, name="物理课", goal="学业", v="3", mode=shell.MODE_FIXED, fixed="+0 11:00", fixed_end="12:00", e="2"))
    form2.destroy()
    # 时间线与今日行动单均正常展示自由时间外的定时任务
    view(app, "时间线").refresh()
    today = view(app, "今日行动单")
    today.refresh()
    rows = [today.today.item(i, "values") for i in today.today.get_children()]
    assert any(r[0] == "10:00–11:30" and r[2] == "高数课" and "自由时间外" in r[4] for r in rows)
    # 载入带历史冲突的旧数据不会崩溃，且诊断会报出冲突
    dirty = Workspace(subject=ws.subject, fromnow=False, start="2026-03-02", tasks=[
        Task(id="a", name="旧定时无时刻", goal="学业", v=2, p=2, fixed="+1"),
        Task(id="b", name="定时配期限", goal="学业", v=3, p=2, due="+2 17:00", hard=True, fixed="+0 10:00", fixed_end="11:00"),
        Task(id="c", name="重叠会议", goal="学业", v=3, p=2, fixed="+0 10:30", fixed_end="11:30"),
    ])
    found = titles(app, dirty)
    assert has(found, "危：定时事务时间冲突") and has(found, "警：有 1 项事务同时设置了定时和自排期限") and has(found, "警：有 1 项定时事务缺少有效的起止时刻")
    assert app.errors == []


def test_complete_review_reopen_and_delete_distinction(app, monkeypatch):
    """完成（保留档案、可复查、可写备注、可恢复）与删除（移除清单）语义区分清晰。"""
    ws = scenario(app, "xiaolin")
    monkeypatch.setattr(shell.simpledialog, "askfloat", lambda *a, **k: 4.0)
    app.select("f")
    app.finish()
    app.select("k")  # 定时事务完成也入复盘日志，但不污染校准
    app.finish()
    assert ws.get("f").done and ws.get("k").done and len(ws.log) == 2
    assert ws.log[0]["est"] == 3 and ws.log[1]["est"] == 0
    # 隐藏已完成只收起左侧显示，不等于删除
    app.show_done.set(False)
    app._fill()
    assert not app.tree.exists("f") and ws.get("f") is not None
    app.show_done.set(True)
    app._fill()
    assert app.tree.exists("f")
    # 双击已完成事务进入复查窗口，保存备注与修正实耗
    rev_form = app.open_task("f")
    assert "复查" in rev_form.title()
    rev_form.on_ok(fill(rev_form, actual="5", note="推导过程偏慢"))
    rev_form.destroy()
    assert ws.get("f").spent == 5 and ws.get("f").done_note == "推导过程偏慢" and ws.log[0]["note"] == "推导过程偏慢"
    # 复盘页可复查、也可把已完成事务恢复为未完成
    rv = view(app, "复盘")
    rv.refresh()
    rv.tree.focus("1")  # k
    rv.reopen()
    assert not ws.get("k").done and ws.get("k").p == 2 and len(ws.log) == 1
    # 删除已完成事务后，清单里移除，但完成档案仍留在复盘可供复查
    monkeypatch.setattr(shell.messagebox, "askyesno", lambda *a, **k: True)
    app.select("f")
    app.delete()
    assert ws.get("f") is None and len(ws.log) == 1
    archived_form = app.review(log_index=0)
    assert "已从清单删除" in archived_form.get["state"]()
    archived_form.on_ok(fill(archived_form, note="删后仍可补记复查"))
    archived_form.destroy()
    assert ws.log[0]["note"] == "删后仍可补记复查" and app.errors == []

