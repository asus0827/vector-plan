"""一个方法向量就是一个新方法：“密 + 4·急”（实验 E1d 里的那一族）。"""
from wuwen.kernel import Linear

MANIFEST = dict(name="密加急", ver="1.0", desc="密度为主，离期限越近加分越多")


def register(api):
    api.add_method(Linear("mix", "密加急", {"密": 1, "急": 4}, desc="方法向量：密 1，急 4。"))
