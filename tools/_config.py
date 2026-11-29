# -*- coding: utf-8 -*-
"""_config.py · 项目配置读取出口：画幅这类键只在这里出生。

键名 ASPECT_KEY、选项 ASPECT_CHOICES、默认值 DEFAULT_ASPECT 都在本文件，
别处一律 import，不写字面量——gate/_const.py 会查「读取点只许一处」。
缺键按默认值走并明说；非法值 raise ValueError，不静默回默认。

用法：python tools/_config.py [--repo 路径]   # 打印当前画幅；非法值 rc=1
"""

import io
import json
import os
import sys

ASPECT_KEY = "画幅"
ASPECT_CHOICES = ("16:9", "9:16", "1:1")
DEFAULT_ASPECT = "16:9"


def config_path(root):
    """config.local.json 的路径（root＝仓库根）。"""
    return os.path.join(str(root), "config.local.json")


def load_config(root):
    """读 config.local.json；文件不在返回 {}；JSON 坏了 raise ValueError，不吞。"""
    p = config_path(root)
    if not os.path.isfile(p):
        return {}
    with io.open(p, encoding="utf-8") as f:
        try:
            data = json.loads(f.read())
        except ValueError as exc:
            raise ValueError("config.local.json 不是合法 JSON：%s" % exc)
    if not isinstance(data, dict):
        raise ValueError("config.local.json 应当是一个 JSON 对象")
    return data


def parse_aspect(label):
    """「宽:高」→ (w, h, 规范化label)；非法或不在三选项内 raise ValueError。"""
    bad = ValueError("画幅值非法：%r（要「宽:高」两个正整数，且是 %s 之一）"
                     % (label, "／".join(ASPECT_CHOICES)))
    s = str(label).replace("\u3000", " ").strip()   # 全角空格归一；全角冒号不认（split 半角 : 自然拒）
    parts = s.split(":")
    if len(parts) != 2:
        raise bad
    try:
        w, h = int(parts[0].strip()), int(parts[1].strip())
    except ValueError:
        raise bad
    if w <= 0 or h <= 0:
        raise bad
    norm = "%d:%d" % (w, h)
    if norm not in ASPECT_CHOICES:   # R-7-1：只许三选项，5:4 这类正整数也拒
        raise bad
    return w, h, norm


def read_aspect(root):
    """(w, h, label)。缺键：print 明示＋按默认；非法值：raise ValueError。"""
    data = load_config(root)
    if ASPECT_KEY not in data:
        print("未设画幅，按 %s" % DEFAULT_ASPECT)
        return parse_aspect(DEFAULT_ASPECT)
    return parse_aspect(data[ASPECT_KEY])


def _write_config(root, data):
    with io.open(config_path(root), "w", encoding="utf-8") as f:
        f.write(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def set_aspect(root, label):
    """验证后写键，保留其余键；返回 (w, h, label)。非法 raise ValueError。"""
    w, h, norm = parse_aspect(label)
    data = load_config(root)
    data[ASPECT_KEY] = norm
    _write_config(root, data)
    return w, h, norm


def ensure_aspect(root):
    """缺键补默认（不覆盖已有值）；返回是否补了。"""
    data = load_config(root)
    if ASPECT_KEY in data:
        return False
    data[ASPECT_KEY] = DEFAULT_ASPECT
    _write_config(root, data)
    return True


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if "--repo" in sys.argv:
        i = sys.argv.index("--repo")
        if i + 1 < len(sys.argv):
            root = sys.argv[i + 1]
    try:
        w, h, label = read_aspect(root)
    except ValueError as exc:
        print("✗ %s" % exc)
        return 1
    print("画幅：%s（宽:高 = %d:%d）" % (label, w, h))
    return 0


if __name__ == "__main__":
    sys.exit(main())
