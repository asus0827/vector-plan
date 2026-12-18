"""一个最小的视图：按完成的先后，列出每件事在第几格做完。"""
import tkinter as tk

MANIFEST = dict(name="完成顺序", ver="1.0", desc="最小的视图扩展")


def view(parent, app):  # app.plan 当前计划，app.ws 工作区，app.tl 时间线
    box = tk.Listbox(parent, font=app.font)

    def refresh():  # 计划一变，外壳就调用它
        box.delete(0, "end")
        done = [t for t in app.plan.tasks.values() if t.C is not None]
        for t in sorted(done, key=lambda t: t.C):
            box.insert("end", "第 %d 格做完：%s" % (t.C, t.name))

    box.refresh = refresh
    return box


def register(api):
    api.add_view("finish", "完成顺序", view, order=45)
