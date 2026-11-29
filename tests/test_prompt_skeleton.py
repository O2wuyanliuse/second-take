# -*- coding: utf-8 -*-
"""件I 镜头提示词七槽骨架机查（ST 1.1.0 step10）。

钉四件事：七槽名与顺序三方一致（21骨架／_mkview_flow／填表器）；缺槽标「未写」不报红；
样张逐句槽标齐；07 骨一字未改（规范化 sha256 冻结）。新件不许含红串与私有路径。
"""
import hashlib
import importlib.util
import json
import os
import re
import sys

import pytest

from helpers import REPO

SLOTS = ["景别与机位", "主体与动作", "运镜", "光与时", "环境与世界状态", "时长与收束", "接线"]
SKELETON = REPO / "Agent框架" / "21_镜头提示词骨架_v1.md"
SAMPLE = REPO / "templates" / "镜头提示词样张.md"
FILLER = REPO / "Agent框架" / "[视图]调度精修填表器.html"
SEVEN = REPO / "Agent框架" / "07_视觉提示词规则.md"
SEVEN_SHA = "0d7fedb1cbcb6bc602d64fc91c160d2dd95ca112168352d364d71436dcd52265"


def _mkview():
    sys.path.insert(0, str(REPO / "tools"))
    spec = importlib.util.spec_from_file_location("_mkview_flow", REPO / "tools" / "_mkview_flow.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _filler():
    html = FILLER.read_text(encoding="utf-8")
    island = re.search(r'<script[^>]*id="filler-rules"[^>]*>(.*?)</script>', html, re.S).group(1)
    return json.loads(island), html


def _skeleton_slots():
    slots = []
    for ln in SKELETON.read_text(encoding="utf-8").splitlines():
        m = re.match(r"\|\s*([1-7])\s*\|\s*([^|]+?)\s*\|", ln)
        if m:
            slots.append(m.group(2).strip())
    return slots


def _red_strings():
    raw = os.environ.get("ST_RED_STRINGS", "")
    return [s for s in re.split(r"[|\n]+", raw) if s]


def test_seven_slots_order_consistent():
    assert _skeleton_slots() == SLOTS
    assert _mkview().PROMPT_SLOTS == SLOTS
    rules, _ = _filler()
    assert rules["prompt_slots"] == SLOTS


def test_skeleton_four_columns():
    text = SKELETON.read_text(encoding="utf-8")
    header = next(ln for ln in text.splitlines() if ln.startswith("| # |"))
    for col in ("写什么", "不许写什么", "对应 07 条", "一句自检"):
        assert col in header
    rows = [ln for ln in text.splitlines() if re.match(r"\|\s*[1-7]\s*\|", ln)]
    assert len(rows) == 7
    for ln in rows:
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        assert len(cells) == 6 and all(cells), cells


def test_skeleton_slot_supply_note():
    text = SKELETON.read_text(encoding="utf-8")
    assert "由插槽供料：S5／S3" in text
    assert "不搬进本包" in text
    assert "唯一真相源" in text


def test_sample_two_writings_slot_labels():
    text = SAMPLE.read_text(encoding="utf-8")
    assert "旧写法" in text and "骨架写法" in text
    for i, slot in enumerate(SLOTS, 1):
        assert ("%d %s：" % (i, slot)) in text, slot


def test_mkview_draft_missing_slot_not_red():
    out = _mkview().render_prompt_draft({"格": "S-01"})
    assert out.count("<span>未写</span>") == 7
    assert "✗" not in out


def test_mkview_draft_order_and_fill():
    row = {"格": "S-02", "景别": "全景", "机位": "高 1.4 米", "光": "侧光", "节奏": "慢，5 秒"}
    out = _mkview().render_prompt_draft(row)
    idx = [out.index(s) for s in SLOTS]
    assert idx == sorted(idx)
    assert "全景" in out and "侧光" in out and "未写" in out


def test_filler_prompt_draft():
    rules, html = _filler()
    assert rules["prompt_slots"] == SLOTS
    assert set(rules["prompt_map"]) == set(SLOTS)
    assert 'id="out-prompt"' in html
    js = re.search(r"<script>(.*?)</script>", html, re.S).group(1)
    assert "renderPromptDraft" in js and "RULES.prompt_slots" in js and "未写" in js


def test_07_skeleton_unchanged():
    raw = SEVEN.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(raw).hexdigest() == SEVEN_SHA
    nums = [int(h) for h in re.findall(r"^## (\d+)\.", raw.decode("utf-8"), re.M)]
    assert len(nums) == 48 and max(nums) == 49


def test_new_files_no_red_strings():
    red = _red_strings()
    if not red:
        pytest.skip("未注入红串清单，维护侧用 ST_RED_STRINGS 跑")
    for f in (SKELETON, SAMPLE):
        text = f.read_text(encoding="utf-8")
        hit = [w for w in red if w in text]
        assert not hit, (f.name, hit)


@pytest.mark.parametrize("raw", ["景别与机位|运镜", "景别与机位\n运镜", "景别与机位|运镜\n光与时"])
def test_red_strings_injection_scans(monkeypatch, raw):
    """R-8a：竖线／换行／混合三种注入都要解析得到，并扫得出文件里真有的词。"""
    monkeypatch.setenv("ST_RED_STRINGS", raw)
    red = _red_strings()
    assert "景别与机位" in red and "运镜" in red
    with pytest.raises(AssertionError):
        test_new_files_no_red_strings()


def test_red_strings_empty_skips(monkeypatch):
    """R-8a：空串（fork PR 拿不到 secret）→ skip，理由要印出来，不许静默。"""
    monkeypatch.setenv("ST_RED_STRINGS", "")
    with pytest.raises(pytest.skip.Exception):
        test_new_files_no_red_strings()
