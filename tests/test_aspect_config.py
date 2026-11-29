# -*- coding: utf-8 -*-
"""画幅配置出口：缺键明说、非法值红、读取点只许一处。

比例字面量一律从 tools/_config.py 的常量取——用例自己不许成为
gate/_const.py 普查的新命中（它扫全库，测试代码也在内）。
"""

import json
import re
import sys

import pytest

from helpers import REPO, copy_into, run, write

sys.path.insert(0, str(REPO / "tools"))
import _config  # noqa: E402


def test_missing_key_prints_default(sandbox):
    copy_into(sandbox, "tools/_config.py")
    r = run(sandbox, "tools/_config.py")
    assert r.returncode == 0
    assert ("未设画幅，按 %s" % _config.DEFAULT_ASPECT) in r.stdout


def test_invalid_value_is_red(sandbox):
    copy_into(sandbox, "tools/_config.py")
    write(sandbox, "config.local.json", '{"%s": "16:0"}\n' % _config.ASPECT_KEY)
    r = run(sandbox, "tools/_config.py")
    assert r.returncode == 1
    assert "画幅值非法" in r.stdout


def test_non_numeric_value_is_red(sandbox):
    copy_into(sandbox, "tools/_config.py")
    write(sandbox, "config.local.json", '{"%s": "横屏"}\n' % _config.ASPECT_KEY)
    r = run(sandbox, "tools/_config.py")
    assert r.returncode == 1
    assert "画幅值非法" in r.stdout


def test_valid_choice_reads_back(sandbox):
    copy_into(sandbox, "tools/_config.py")
    pick = _config.ASPECT_CHOICES[1]
    write(sandbox, "config.local.json", '{"%s": "%s"}\n' % (_config.ASPECT_KEY, pick))
    r = run(sandbox, "tools/_config.py")
    assert r.returncode == 0
    assert pick in r.stdout
    assert "未设画幅" not in r.stdout


def test_load_config_bad_json_is_valueerror(sandbox):
    """人格§六①：坏 JSON → ValueError（JSONDecodeError 是其子类），CLI rc=1 不崩。"""
    copy_into(sandbox, "tools/_config.py")
    write(sandbox, "config.local.json", "{oops\n")
    with pytest.raises(ValueError):
        _config.load_config(str(sandbox))
    r = run(sandbox, "tools/_config.py")
    assert r.returncode == 1
    assert "不是合法 JSON" in r.stdout


def test_load_config_top_array_is_valueerror(sandbox):
    """人格§六①：顶层数组（非 dict）→ ValueError，CLI rc=1 不崩。"""
    copy_into(sandbox, "tools/_config.py")
    write(sandbox, "config.local.json", "[1, 2]\n")
    with pytest.raises(ValueError):
        _config.load_config(str(sandbox))
    r = run(sandbox, "tools/_config.py")
    assert r.returncode == 1
    assert "应当是一个 JSON 对象" in r.stdout


def test_aspect_numeric_value_is_red(sandbox):
    """人格§六①：画幅键是数字（9216）→ parse_aspect ValueError，CLI rc=1 不崩。"""
    copy_into(sandbox, "tools/_config.py")
    write(sandbox, "config.local.json", '{"%s": 9216}\n' % _config.ASPECT_KEY)
    with pytest.raises(ValueError):
        _config.read_aspect(str(sandbox))
    r = run(sandbox, "tools/_config.py")
    assert r.returncode == 1
    assert "画幅值非法" in r.stdout


def test_parse_aspect_only_three_choices():
    """R-7-1：只许三选项；5:4 这类正整数、全角冒号都拒。R-9c ②.6：全角空格包着规范化后接受。"""
    for pick in _config.ASPECT_CHOICES:
        assert _config.parse_aspect(pick)[2] == pick
    # 全角空格（U+3000）包着合法值 → 归一后接受，规范化回选项本身
    wrapped = "\u3000" + _config.ASPECT_CHOICES[0] + "\u3000"
    assert _config.parse_aspect(wrapped)[2] == _config.ASPECT_CHOICES[0]
    for bad in ("5:4", "16\uff1a9", "4:3", "21:9"):
        with pytest.raises(ValueError):
            _config.parse_aspect(bad)


def test_read_point_is_single():
    """读取点 grep=1：tools/ 与 gate/ 源码里，带引号的键名只出现在 _config.py。"""
    pat = re.compile(r"""["']""" + _config.ASPECT_KEY + r"""["']""")
    hits = []
    for sub in ("tools", "gate"):
        for p in sorted((REPO / sub).rglob("*.py")):
            for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                if pat.search(line):
                    hits.append((p.relative_to(REPO).as_posix(), i))
    assert len(hits) == 1, hits
    assert hits[0][0] == "tools/_config.py", hits


def _e0(sandbox):
    copy_into(sandbox, "gate/_e0.py", "tools/_config.py")


def test_e0_asks_aspect_when_unset(sandbox):
    _e0(sandbox)
    r = run(sandbox, "gate/_e0.py")
    assert r.returncode == 2  # 沙箱无 00_原著：提示档不变，画幅问不改 rc
    assert "[画幅] 未设" in r.stdout
    assert _config.DEFAULT_ASPECT in r.stdout


def test_e0_set_aspect_writes_config(sandbox):
    _e0(sandbox)
    pick = _config.ASPECT_CHOICES[1]
    r = run(sandbox, "gate/_e0.py", "--set-aspect", pick)
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads((sandbox / "config.local.json").read_text(encoding="utf-8"))
    assert data[_config.ASPECT_KEY] == pick
    r2 = run(sandbox, "gate/_e0.py")
    assert ("[画幅] 已设 %s" % pick) in r2.stdout


def test_e0_invalid_set_aspect_is_red(sandbox):
    _e0(sandbox)
    r = run(sandbox, "gate/_e0.py", "--set-aspect", "16:0")
    assert r.returncode == 1
    assert "画幅值非法" in r.stdout


def test_e0_gate_illegal_aspect_blocks(sandbox):
    """R-7-2：--gate 口径下非法画幅印 ✗ 就算红（rc=1，与 A6 同口径）。"""
    _e0(sandbox)
    write(sandbox, "config.local.json", '{"%s": "16:0"}\n' % _config.ASPECT_KEY)
    r = run(sandbox, "gate/_e0.py", "--gate")
    assert r.returncode == 1, r.stdout


def test_e0_gate_legal_aspect_keeps_rc(sandbox):
    """R-7-2 反向：合法画幅不改 rc（沙箱无 00_原著仍提示档 2）。"""
    _e0(sandbox)
    write(sandbox, "config.local.json",
          '{"%s": "%s"}\n' % (_config.ASPECT_KEY, _config.DEFAULT_ASPECT))
    r = run(sandbox, "gate/_e0.py", "--gate")
    assert r.returncode == 2, r.stdout
    assert "✗" not in r.stdout


def test_e0_aspect_lines_returns_structured_rc(sandbox):
    """R-9c ②.4：aspect_lines 返回 (rc, lines)，非法画幅 rc=1——阻断不靠文案前缀。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("_e0_struct", REPO / "gate" / "_e0.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    write(sandbox, "config.local.json", '{"%s": "16:0"}\n' % _config.ASPECT_KEY)
    arc, lines = mod.aspect_lines(str(sandbox))
    assert arc == 1, (arc, lines)
    write(sandbox, "config.local.json",
          '{"%s": "%s"}\n' % (_config.ASPECT_KEY, _config.DEFAULT_ASPECT))
    arc2, lines2 = mod.aspect_lines(str(sandbox))
    assert arc2 == 0, (arc2, lines2)


def test_e0_gate_missing_config_exit_is_hint_not_green(sandbox):
    """R12-3：真删 tools/_config.py（不只 monkeypatch）——画幅出口不在时 aspect_lines 返 rc=2，
    --gate 下 main 须上抛 rc=2（提示不算绿）。先造合法台账＋合法画幅使基线 rc=0，再删件验 rc=2。
    变异：main 还原 arc==2 不上抛→删件后仍 rc=0→红。"""
    _e0(sandbox)
    write(sandbox, "00_原著/投喂与授权台账.md",
          "| 原文在哪 | 文体 | 与原著的关系 |\n|---|---|---|\n| 文件路径：x.txt | 正文 | 原创 |\n")
    write(sandbox, "config.local.json",
          '{"%s": "%s"}\n' % (_config.ASPECT_KEY, _config.DEFAULT_ASPECT))
    base = run(sandbox, "gate/_e0.py", "--gate")
    assert base.returncode == 0, base.stdout + base.stderr   # 台账齐＋画幅合法→绿
    (sandbox / "tools" / "_config.py").unlink()              # 真删件（非 monkeypatch）
    r = run(sandbox, "gate/_e0.py", "--gate")
    assert r.returncode == 2, r.stdout + r.stderr            # 出口不在→提示档上抛，不算绿
    assert "画幅出口不在" in r.stdout


def test_e0_gate_block_ignores_line_prefix(monkeypatch):
    """R-11 F2／审码 R-2：--gate 阻断由结构化 rc 决定，与文案前缀无关。

    把 aspect_lines monkeypatch 成 (1, ['X 前缀随你改'])（无 ✗），走 main(['--gate'])
    仍须 rc=1。若 main 改回反推 ✗ 前缀，这条红——钉住结构化接线不退化。
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location("_e0_prefix", REPO / "gate" / "_e0.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "judge", lambda gdir: (0, "ok", []))   # R12-5f：固定 judge 返 0，不靠真仓台账
    monkeypatch.setattr(mod, "aspect_lines", lambda root: (1, ["X 前缀随你改"]))
    monkeypatch.setattr(sys, "argv", ["_e0.py", "--gate"])
    assert mod.main() == 1


def test_e0_aspect_lines_missing_config_is_hint(monkeypatch):
    """人格§六②：画幅出口不在（_config None）→ rc=2 提示，不算绿（0）。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("_e0_noconfig", REPO / "gate" / "_e0.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "_config", None)
    arc, lines = mod.aspect_lines(str(REPO))
    assert arc == 2, (arc, lines)
    assert "画幅出口不在" in lines[0]


def test_e0_skips_question_once_output_exists(sandbox):
    _e0(sandbox)
    run(sandbox, "gate/_e0.py", "--set-aspect", _config.DEFAULT_ASPECT)
    write(sandbox, "workspace/output/a.png", "x")
    r = run(sandbox, "gate/_e0.py")
    assert "不再问" in r.stdout
    assert "换画幅＝新项目" in r.stdout


def test_bootstrap_fills_missing_key(sandbox):
    copy_into(sandbox, "tools/bootstrap.py", "tools/_config.py", "config.example.json")
    write(sandbox, "config.local.json", '{"workspace_root": "workspace"}\n')
    r = run(sandbox, "tools/bootstrap.py")
    assert r.returncode == 0, r.stdout + r.stderr
    data = json.loads((sandbox / "config.local.json").read_text(encoding="utf-8"))
    assert data[_config.ASPECT_KEY] == _config.DEFAULT_ASPECT
    assert data["workspace_root"] == "workspace"
    assert "补上缺的画幅键" in r.stdout


def test_bootstrap_keeps_existing_aspect_bytes(sandbox):
    copy_into(sandbox, "tools/bootstrap.py", "tools/_config.py", "config.example.json")
    pick = _config.ASPECT_CHOICES[1]
    write(sandbox, "config.local.json",
          '{"workspace_root": "workspace", "%s": "%s"}\n' % (_config.ASPECT_KEY, pick))
    before = (sandbox / "config.local.json").read_bytes()
    r = run(sandbox, "tools/bootstrap.py")
    assert r.returncode == 0, r.stdout + r.stderr
    assert (sandbox / "config.local.json").read_bytes() == before
    assert "已存在, 不动" in r.stdout
