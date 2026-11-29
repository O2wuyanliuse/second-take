# -*- coding: utf-8 -*-
"""A6：缺脚本不在「不适用」表里 ⇒ 阻断，不是静默跳过（2026-11-30）。

单元直调 _classify_print_rows 钉两种归宿；集成用例把真仓 gate/_redline.py
临时改名，钉「小结行阻断数 +1」——不是输出里有红字就算，finally 还原。
"""
import importlib.util
import json
import os
import re
import sys

from helpers import REPO, run


def _load_gate():
    gate_dir = str(REPO / "gate")
    if gate_dir not in sys.path:
        sys.path.insert(0, gate_dir)
    spec = importlib.util.spec_from_file_location("_gate_under_test", REPO / "gate" / "_gate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_missing_script_not_in_why_blocks(capsys):
    mod = _load_gate()
    results = [("版权红线", "_redline.py", None, "脚本不存在：_redline.py")]
    blocking, _warning, _no_scope, skipped = mod._classify_print_rows(results, True, {})
    assert blocking == ["版权红线"]
    assert skipped == []
    assert "不适用" in capsys.readouterr().out


def test_missing_script_in_why_skips(capsys):
    mod = _load_gate()
    results = [("版权红线", "_redline.py", None, "脚本不存在：_redline.py")]
    why = {"_redline": "本库没有版权红线这一环"}
    blocking, _warning, _no_scope, skipped = mod._classify_print_rows(results, True, why)
    assert blocking == []
    assert skipped == ["版权红线"]
    assert "本库没有版权红线这一环" in capsys.readouterr().out


def _blocking_count(text):
    m = re.search(r"阻断 (\d+)", text)
    assert m, text
    return int(m.group(1))


def test_rename_redline_adds_one_blocking(tmp_path):
    """真仓改名 gate/_redline.py：小结行阻断数必须 +1，还原后回到原数。

    演示 profile 暂把 _links 移出适用：改名会断两份长文档的源文件链接
    （docs/maintain/代码内长文档.md 与 gate/_redline.py.md 都链向它），
    那会多出一项无关阻断；本例钉的是缺脚本这一项本身。
    """
    prof = json.loads((REPO / "gate_profile.json").read_text(encoding="utf-8"))
    prof["适用"] = [x for x in prof["适用"] if x != "_links"]
    pf = tmp_path / "prof_no_links.json"
    pf.write_text(json.dumps(prof, ensure_ascii=False), encoding="utf-8")
    target = REPO / "gate" / "_redline.py"
    bak = REPO / "gate" / "_redline.py.bak"
    before = run(REPO, "gate/_gate.py", "--profile", str(pf), "--each")
    n0 = _blocking_count(before.stdout)
    os.rename(target, bak)
    try:
        during = run(REPO, "gate/_gate.py", "--profile", str(pf), "--each")
        n1 = _blocking_count(during.stdout)
        assert n1 == n0 + 1, (n0, n1, during.stdout)
        assert "✗ 版权红线" in during.stdout
        assert during.returncode == 1
    finally:
        os.rename(bak, target)
    after = run(REPO, "gate/_gate.py", "--profile", str(pf), "--each")
    assert _blocking_count(after.stdout) == n0
