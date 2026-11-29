# -*- coding: utf-8 -*-
"""G2 时长单位机查（ST 1.1.0 步骤 8b）。

04 里「秒/格」「秒/镜」两单位都要出现且各有定义句，少一即红。
stage1 单镜时长表：第二列（横屏短片）不再「待填」；第三列（动态故事）「待填」是故意留白，不算违规。
断言串从落盘文逐字复制（R6）。反向＝第二列改回待填才红。
"""

from helpers import REPO


def _read(rel):
    # 故意重复：各用例文件自读真仓文本，短读函数就地定义免跨件耦合
    return (REPO / rel).read_text(encoding="utf-8")


def _stage1_duration_cells():
    t = _read("skills/ai-video-pipeline/references/stage1_文本设定.md")
    line = next(ln for ln in t.splitlines() if ln.startswith("| 单镜时长 |"))
    return [c.strip() for c in line.strip().strip("|").split("|")]


def test_unit_miao_per_ge_defined():
    t = _read("Agent框架/04_分镜标注规范.md")
    assert "秒/格" in t
    assert "**格**是信息单位" in t


def test_unit_miao_per_jing_defined():
    t = _read("Agent框架/04_分镜标注规范.md")
    assert "秒/镜" in t
    assert "**镜**是生成单位" in t


def test_stage1_horizontal_filled():
    cells = _stage1_duration_cells()
    assert cells[2] != "待填", "横屏短片列不许再留待填"
    assert "4–7 秒" in cells[2]


def test_stage1_dynamic_pending_ok():
    cells = _stage1_duration_cells()
    assert cells[3] == "待填", "动态故事列是故意留白"
