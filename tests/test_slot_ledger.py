# -*- coding: utf-8 -*-
"""gate/_slot.py（插槽挂载台账）的用例：三向＋真仓＋门禁通电。

三向＝台账在且路径在 rc0／路径不见 rc1（报文含「登记不见了」＋「不许静默回默认」）／
台账缺 rc2。临时仓造靶，不拿真仓当测试对象（真仓只读断言）。
"""

import importlib.util

from helpers import REPO, copy_into, new_repo, run, write

_spec = importlib.util.spec_from_file_location("st_slot", REPO / "gate" / "_slot.py")
_slot = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_slot)

LEDGER = "Agent框架/插槽挂载.md"
TARGET = "Agent框架/04_分镜标注规范.md"
ROW = "| S3 | 默认（人工调度，照 04 规范） | %s | 现行 | 本包默认 | 2026-11-30 |" % TARGET
TABLE = ("# 插槽挂载台账\n\n| 插槽号 | 默认或哪个skill | 路径 | 版本 | 谁定的 | 日期 |\n"
         "|---|---|---|---|---|---|\n" + ROW + "\n")


def test_parse_skips_header_and_separator():
    rows = _slot.parse_rows(TABLE)
    assert rows == [("S3", TARGET, 5)]


def test_all_present_rc0():
    rc, msg, _ = _slot.judge_core([("S3", "a.md", 3)], {"a.md"}.__contains__)
    assert rc == 0, msg


def test_path_gone_rc1_phrases():
    rc, msg, lines = _slot.judge_core([("S3", "a.md", 3)], set().__contains__)
    assert rc == 1
    assert "登记不见了" in msg
    assert "不许静默回默认" in msg
    assert any("S3" in ln for ln in lines)


def test_empty_rows_rc2():
    rc, msg, _ = _slot.judge_core([], set().__contains__)
    assert rc == 2
    assert "提示不是红" in msg, "空台账须给提示档文案（judge_core 真返，不是只读 md）"


def test_ledger_missing_rc2(tmp_path):
    repo = new_repo(tmp_path / "repo")
    copy_into(repo, "gate/_slot.py")
    r = run(repo, "gate/_slot.py")
    assert r.returncode == 2, r.stdout + r.stderr


def test_path_gone_subprocess_rc1(tmp_path):
    repo = new_repo(tmp_path / "repo")
    copy_into(repo, "gate/_slot.py")
    write(repo, LEDGER, TABLE)          # 登记指向 04 规范，但不拷那份文件＝路径不见
    r = run(repo, "gate/_slot.py")
    assert r.returncode == 1, r.stdout + r.stderr
    assert "登记不见了" in r.stdout
    assert "不许静默回默认" in r.stdout


def test_all_present_subprocess_rc0(tmp_path):
    repo = new_repo(tmp_path / "repo")
    copy_into(repo, "gate/_slot.py")
    write(repo, LEDGER, TABLE)
    write(repo, TARGET, "# 分镜标注规范（占位）\n")
    r = run(repo, "gate/_slot.py")
    assert r.returncode == 0, r.stdout + r.stderr


def test_real_repo_rc0():
    rc, msg, _ = _slot.judge(str(REPO))
    assert rc == 0, msg


def test_gate_runs_slot():
    r = run(REPO, "gate/_gate.py", "--each")
    lines = [ln for ln in r.stdout.splitlines() if "插槽挂载" in ln]
    assert lines, r.stdout
    assert lines[0].lstrip().startswith("✅"), lines[0]


def test_slot_registered_with_gate_flag():
    """R-9d ②.5/F11：行为断言——_slot.py 真在 _gate.STEPS 里且带 --gate（不钉源码字符串）。

    子进程 fresh interpreter 载 _gate：sys.path／sys.modules 只在子进程里动，不污染
    本进程（旧法 sys.path.insert 会把 gate 目录与 _pname 留在全局，影响后续用例）。
    """
    import subprocess
    import sys
    code = (
        "import importlib.util, sys; "
        "sys.path.insert(0, sys.argv[1]); "
        "spec = importlib.util.spec_from_file_location('st_gate_steps', sys.argv[2]); "
        "g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g); "
        "print(('插槽挂载', '_slot.py', ['--gate']) in g.STEPS)"
    )
    r = subprocess.run(
        [sys.executable, "-c", code, str(REPO / "gate"), str(REPO / "gate" / "_gate.py")],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.strip() == "True", r.stdout + r.stderr


def test_ledger_documents_rc2_is_hint_not_backdoor():
    """人格§六⑤：台账缺＝rc2 提示不阻断是产品口径（不是后门）；路径登记不见了才是 rc1。
    这句口径写在台账里、机器钉住，别只口头说（文档说要机器不查等于没说）。"""
    led = (REPO / LEDGER).read_text(encoding="utf-8")
    assert "提示不阻断" in led
    assert "产品口径" in led and "不是后门" in led
    assert "路径登记不见了才是 rc=1" in led


def test_ledger_missing_gate_rc2(tmp_path):
    """R-9d ②.5：缺台账时 --gate 口径仍给 2（提示不判红），实测子进程 rc。"""
    repo = new_repo(tmp_path / "repo")
    copy_into(repo, "gate/_slot.py")
    r = run(repo, "gate/_slot.py", "--gate")
    assert r.returncode == 2, r.stdout + r.stderr
