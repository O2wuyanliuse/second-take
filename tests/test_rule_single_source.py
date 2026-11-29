# -*- coding: utf-8 -*-
"""B 铁律 4：S 位字段名只在 params 出生一份，bind 复写字段名必须红（2026-11-30）。

空靶（bind.example）不该因「复写」红——它只是没填；复写红与未绑定黄是两回事。
"""
import json

from helpers import REPO, run

RULES = REPO / "rules"
NAME = "同一实体两种定性"


def _example():
    return json.loads((RULES / (NAME + ".bind.example.json")).read_text(encoding="utf-8"))


def _filled():
    b = _example()
    b["sources"] = [{"name": "甲", "path": "a.md", "mode": "json_field"}]
    b["entities"]["regex"] = "X"
    b["polarity"] = {"positive": "a", "negative": "b"}
    return b


def _run_bind(tmp_path, bind):
    bf = tmp_path / "t.bind.json"
    bf.write_text(json.dumps(bind, ensure_ascii=False), encoding="utf-8")
    return run(REPO, "rules/_rule.py", NAME, "--bind", str(bf))


def test_example_bind_is_unbound_not_alien():
    p = run(REPO, "rules/_rule.py", NAME, "--bind", str(RULES / (NAME + ".bind.example.json")))
    assert p.returncode == 2
    assert "字段名复写" not in p.stdout


def test_bind_rewriting_subkey_is_red(tmp_path):
    b = _filled()
    b["entities"]["field_alias"] = "status"
    p = _run_bind(tmp_path, b)
    assert p.returncode == 1
    assert "字段名复写" in p.stdout
    assert "entities.field_alias" in p.stdout


def test_bind_inventing_top_key_is_red(tmp_path):
    b = _filled()
    b["sources2"] = []
    p = _run_bind(tmp_path, b)
    assert p.returncode == 1
    assert "sources2" in p.stdout


def test_bind_item_alien_subfield_is_red(tmp_path):
    b = _filled()
    b["sources"][0]["alias"] = "甲别名"
    p = _run_bind(tmp_path, b)
    assert p.returncode == 1
    assert "sources[0].alias" in p.stdout


def test_readme_five_rules_and_13_pointer():
    txt = (RULES / "README.md").read_text(encoding="utf-8")
    assert "## 五条铁律" in txt
    assert "出生一份" in txt
    assert "契约测试 rc0" in txt
    t13 = (REPO / "Agent框架" / "13_外部环节接入契约_v0.1.md").read_text(encoding="utf-8")
    assert "铁律 4/5" in t13
