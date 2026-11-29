# -*- coding: utf-8 -*-
"""_slot.py · 插槽挂载台账：登记的路径必须在盘上

退出码（与全库同语义）
    0 ＝ 台账在，每条登记的路径都在盘上
    1 ＝ 登记的路径不在盘上——「登记不见了」，不许静默回默认
    2 ＝ 台账缺文件／没有登记行——未配完，提示不是红
用法
    python gate/_slot.py           # 查本仓库
    python gate/_slot.py --gate    # 门禁调用口径，输出更短
    python gate/_slot.py --self    # 自测：三种形态，全在内存里造，不写盘
台账＝Agent框架/插槽挂载.md（插槽号|默认或哪个skill|路径|版本|谁定的|日期）。
查的是工作区盘上有没有那份文件，不是 git 索引——登记给的是「现在用哪份」。
完整说明（维护仓，不随包）：docs/maintain/代码内长文档/gate/_slot.py.md
"""

import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass  # 吞：输出流不支持 reconfigure 时保留原编码，不让输出配置阻断检查。

LEDGER_REL = "Agent框架/插槽挂载.md"
HEADER_SLOT = "插槽号"


def parse_rows(text):
    """从台账全文取登记行：[(插槽号, 路径, 行号)]。表头与分隔行不算登记。"""
    rows = []
    for i, ln in enumerate(text.split("\n"), 1):
        s = ln.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if len(cells) < 3 or cells[0] == HEADER_SLOT or set(cells[0]) <= set("-: "):
            continue
        rows.append((cells[0], cells[2], i))
    return rows


def judge_core(rows, exists):
    """纯判定：rows＝parse_rows 产物，exists(path)→bool。返回 (rc, 结论, 明细行)。"""
    if not rows:
        return 2, "⚠ 插槽挂载台账没有登记行——未配完，提示不是红", []
    missing = [(slot, path, i) for slot, path, i in rows if not path or not exists(path)]
    if missing:
        lines = ["登记不见了 %s（台账第 %d 行）：%s" % (slot, i, path or "（路径栏空）")
                 for slot, path, i in missing]
        return 1, ("✗ 插槽挂载：%d 条登记不见了——不许静默回默认，要么补回文件，要么改登记。"
                   % len(missing)), lines
    return 0, "✅ 插槽挂载：%d 条登记，路径都在盘上" % len(rows), []


def judge(root):
    """去盘上取台账与登记路径的在不在，判定交给 judge_core。"""
    lp = os.path.join(root, LEDGER_REL.replace("/", os.sep))
    if not os.path.isfile(lp):
        return 2, "⚠ 插槽挂载台账缺文件（%s）——未配完，提示不是红" % LEDGER_REL, []
    try:
        text = io.open(lp, encoding="utf-8").read()
    except (UnicodeDecodeError, OSError) as exc:
        return 1, "✗ 插槽挂载台账读不出：%s" % exc, []

    def exists(rel):
        return os.path.isfile(os.path.join(root, rel.replace("/", os.sep)))

    return judge_core(parse_rows(text), exists)


# ---------------------------------------------------------------- 自测 ----
CASES = [
    ("都在", [("S3", "a.md", 3)], {"a.md"}, 0),
    ("路径不见", [("S3", "a.md", 3)], set(), 1),
    ("空表", [], set(), 2),
]


def selftest():
    bad = 0
    for why, rows, have, want in CASES:
        rc, msg, _ = judge_core(rows, have.__contains__)
        ok = rc == want
        print("%s %-10s 期望 rc=%d 实得 rc=%d  %s" % ("✅" if ok else "✗", why, want, rc, msg))
        if not ok:
            bad += 1
    print("")
    print("自测：%d 例，失败 %d 例" % (len(CASES), bad))
    return 1 if bad else 0


def main():
    if "--self" in sys.argv:
        return selftest()
    rc, msg, lines = judge(ROOT)
    print("[scope] 读 Agent框架/插槽挂载.md 登记行，逐条查路径在不在盘上（工作区，不是 git 索引）")
    print("[scope] 查不了：登记那份实现的内容对不对、版本栏是不是真的（只查路径在不在）")
    print(msg)
    if "--gate" not in sys.argv:
        for ln in lines:
            print("   %s" % ln)
    return rc


if __name__ == "__main__":
    sys.exit(main())
