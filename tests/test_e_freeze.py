# -*- coding: utf-8 -*-
"""E 留位冻结 ＋ F 文案落盘断言（ST 1.1.0 步骤 8）。

E 三改本版零字符：钉住 ST 词表三处与基线逐字同，顺手改了就红。
F 补句与指针：钉住落盘文（R6 断言串从文件逐字复制，不许手打）。
"""

from helpers import REPO


def _read(rel):
    # 故意重复：各用例文件自读真仓文本，短读函数就地定义免跨件耦合
    return (REPO / rel).read_text(encoding="utf-8")


def test_e1_dongbudong_freeze():
    t = _read("Agent框架/放行表_可视化环节_v1.md")
    assert "动不动＝静态／微动／动态／**待定**；变化＝无／光变／揭示／位移／景别；可借作起止帧＝可／不可／**待定**" in t


def test_e2_chukou_freeze():
    t = _read("Agent框架/04_分镜标注规范.md")
    assert "**本节的「出口」定义仍是唯一出处，换名字不改语义。**" in t


def test_e3_fuhe_freeze():
    t = _read("Agent框架/放行表_可视化环节_v1.md")
    assert "写「移＋摇」→ 报复合；六字段少一段 → 报段数" in t


def test_f_sentence_in_04():
    t = _read("Agent框架/04_分镜标注规范.md")
    assert "格数由『一格一条信息＋60–90 秒成片＋人填表疲劳』定，24–36 不变，横竖同数；画幅只改画布、取景与提示词画幅词。" in t


def test_f_pointer_in_e3():
    t = _read("Agent框架/环节表_文字到可视化_v1.md")
    assert "**格数与画幅解耦**：格数由信息量定（24–36 不变、横竖同数），画幅只改画布与取景，见 `Agent框架/04_分镜标注规范.md`「一场多少格」补句（2026-11-30）" in t
