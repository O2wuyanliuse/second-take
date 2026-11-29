# -*- coding: utf-8 -*-
"""_const.py · 旧常量残留：画幅字面量普查 ＋ 白名单覆盖 ＋ 读取点唯一

退出码（与全库同语义）
    0 ＝ 普查命中全被白名单覆盖，读取点恰好 1 处（tools/_config.py）
    1 ＝ 白名单条目过期（W1）／悬空条目（W2）／白名单外写死／读取点不是 1
    2 ＝ 取不到版本库文件清单（不是 git 仓库）——提示不是通过
用法
    python gate/_const.py           # 普查本仓库
    python gate/_const.py --gate    # 门禁调用口径，输出更短
    python gate/_const.py --self    # 自测：六种形态，全在内存里造，不写盘
判据自身不进靶：本文件与 gate/_const_whitelist.json 排除在普查外。
靶是版本库内容（git ls-files），不是工作区——config.local.json／workspace 这类运行产物不该被普查。
时间戳误命中（如日期里的 09:16）由边界 pattern 排除，不登记白名单。
完整说明（维护仓，不随包）：docs/maintain/代码内长文档/gate/_const.py.md
"""

import io
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass  # 吞：输出流不支持 reconfigure 时保留原编码，不让输出配置阻断检查。

sys.path.insert(0, HERE)
import _ignore  # noqa: E402  扫描忽略目录的唯一来源（BUILTIN＋profile＋env）

SELF_REL = "gate/_const.py"
WL_REL = "gate/_const_whitelist.json"
READ_POINT = "tools/_config.py"
# 读取点豁免按「文件名」写死，不再认白名单锚——否则随便加一条同锚白名单就能放过第二处读取点。
# tools/_config.py＝唯一代码读取点；config.example.json＝配置模板（数据里定义键，不是代码读取），一并豁免。
READPOINT_EXEMPT = {"tools/_config.py", "config.example.json"}

# 边界：前后不挨数字——日期时间戳（09:16 之类）不算画幅常量。
ASPECT_RE = re.compile(r"(?<!\d)(?:16:9|9:16)(?!\d)|1920×1080|1080×1920")
# 读取点＝代码里用 ASCII 引号绑配置键的那一行；『画幅』「画幅」这类行文不算。
QUOTED_KEY_RE = re.compile(r"""["']画幅["']""")


def scan_files(root):
    """取版本库文件清单（git ls-files -z）读成 {相对路径: 全文}。

    为什么不用 os.walk：工作区里有 config.local.json／workspace 这类运行产物，
    它们不在版本库里，普查它们等于把用户自己的配置当违规。取不到清单返回 None。
    """
    try:
        p = subprocess.run(["git", "-C", root, "ls-files", "-z"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError:
        return None  # 吞：没有 git 可执行文件时交给 judge 判提示档，不让普查崩掉。
    if p.returncode != 0:
        return None
    names = _ignore.ignored_dirs()
    out = {}
    for rel in p.stdout.decode("utf-8", "replace").split("\0"):
        if not rel or rel in (SELF_REL, WL_REL):
            continue
        if _ignore.is_ignored(rel, names):
            continue
        try:
            txt = io.open(os.path.join(root, rel.replace("/", os.sep)), encoding="utf-8").read()
        except (UnicodeDecodeError, OSError):
            continue  # 吞：二进制与读不出的文件不是文本靶，跳过单个坏文件不阻断普查。
        out[rel] = txt
    return out


def judge_core(files, entries):
    """纯判定：files＝{相对路径: 全文}，entries＝白名单条目。返回 (rc, 结论, 明细行)。"""
    expired, dangling = [], []
    for e in entries:
        rel, anchor = e.get("file", ""), e.get("anchor", "")
        if rel not in files:
            dangling.append("%s（锚：%s…）" % (rel, anchor[:12]))
        elif anchor not in files[rel]:
            expired.append("%s（锚：%s…）" % (rel, anchor[:12]))

    def covered(rel, ln):
        return any(e.get("file") == rel and e.get("anchor", "") in ln for e in entries)

    hits, uncovered, readpts = [], [], []
    n_legal = 0
    for rel in sorted(files):
        for i, ln in enumerate(files[rel].split("\n"), 1):
            if ASPECT_RE.search(ln):
                hits.append((rel, i, ln))
                if not covered(rel, ln):
                    uncovered.append((rel, i, ln))
            if QUOTED_KEY_RE.search(ln):
                if rel == READ_POINT:
                    n_legal += 1
                elif rel not in READPOINT_EXEMPT:
                    readpts.append((rel, i, ln))
    bad, lines = [], []
    if dangling:
        bad.append("W2 悬空条目 %d 条：%s" % (len(dangling), "；".join(dangling)))
    if expired:
        bad.append("W1 白名单条目过期 %d 条：%s" % (len(expired), "；".join(expired)))
    for rel, i, ln in uncovered:
        lines.append("写死 %s:%d ｜ %s" % (rel, i, ln.strip()[:80]))
    if uncovered:
        bad.append("白名单外写死画幅 %d 处（明细见上）" % len(uncovered))
    if readpts or n_legal != 1:
        for rel, i, ln in readpts:
            lines.append("读取点 %s:%d ｜ %s" % (rel, i, ln.strip()[:80]))
        bad.append("读取点应恰好 1 处（%s），实得合法 %d 处、越界 %d 处"
                   % (READ_POINT, n_legal, len(readpts)))
    if bad:
        return 1, "✗ 画幅常量普查：" + "；".join(bad), lines
    return 0, ("✅ 画幅常量普查：命中 %d 行全被白名单覆盖（%d 条）；读取点 1 处（%s）"
               % (len(hits), len(entries), READ_POINT)), lines


def judge(root):
    """去盘上取版本库文本与白名单，判定交给 judge_core。"""
    files = scan_files(root)
    if files is None:
        return 2, "⚠ 取不到版本库文件清单（git ls-files 失败）——普查没跑，提示不是通过", []
    wl = os.path.join(root, "gate", "_const_whitelist.json")
    if not os.path.isfile(wl):
        return 1, "✗ 白名单不在：gate/_const_whitelist.json——普查没有豁免依据", []
    try:
        entries = json.loads(io.open(wl, encoding="utf-8").read()).get("entries", [])
    except (ValueError, OSError) as exc:
        return 1, "✗ 白名单读不出：%s" % exc, []
    return judge_core(files, entries)


# ---------------------------------------------------------------- 自测 ----
# 夹具里的引号键名现场拼：本文件是 gate 源码，A1 的读取点用例扫 tools/＋gate/ 的
# 带引号键名——夹具写死字面量就是判据自己踩进判据（_pname G-142 同款教训）。
_Q = chr(34)
_KEY = "画" + "幅"
_F_CLEAN = {
    "tools/_config.py": ("ASPECT_KEY = " + _Q + _KEY + _Q + "\n"
                         'ASPECT_CHOICES = ("16:9", "9:16", "1:1")\nDEFAULT_ASPECT = "16:9"\n'),
    "config.example.json": "{\n  " + _Q + _KEY + _Q + ': "16:9"\n}\n',
    "a.md": "历史：S01-01 首帧出成了 16:9（1920×1080），直接丢进图生视频\n",
}
_E_CLEAN = [
    {"file": "config.example.json", "anchor": _Q + _KEY + _Q + ': "16:9"'},
    {"file": "tools/_config.py", "anchor": 'ASPECT_CHOICES = ("16:9", "9:16", "1:1")'},
    {"file": "tools/_config.py", "anchor": 'DEFAULT_ASPECT = "16:9"'},
    {"file": "a.md", "anchor": "S01-01 首帧出成了 16:9（1920×1080），直接丢进图生视频"},
]
CASES = [
    ("干净", _F_CLEAN, _E_CLEAN, 0),
    ("白名单外写死", dict(_F_CLEAN, **{"b.md": "画幅必须 16:9\n"}), _E_CLEAN, 1),
    ("W1 锚过期", _F_CLEAN, [dict(_E_CLEAN[0], anchor=_Q + _KEY + _Q + ': "9:16"')] + _E_CLEAN[1:], 1),
    ("W2 悬空", _F_CLEAN, _E_CLEAN + [{"file": "nope.md", "anchor": "十二字以上的锚文本片段"}], 1),
    ("读取点重复", dict(_F_CLEAN, **{"c.py": "K = " + _Q + _KEY + _Q + "\n"}), _E_CLEAN, 1),
    ("时间戳不算", dict(_F_CLEAN, **{"d.md": "证据（2026-10-29 09:16）\n"}), _E_CLEAN, 0),
]


def selftest():
    bad = 0
    for why, files, entries, want in CASES:
        rc, msg, _ = judge_core(files, entries)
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
    print("[scope] 扫版本库文本文件（git ls-files；跳过二进制／忽略目录／判据自身与白名单）"
          "｜ 画幅字面量普查＋白名单覆盖＋读取点唯一")
    print("[scope] 查不了：行文里的『画幅』指代对不对；白名单锚文本是不是仍指原来那句话（只查在不在）")
    print(msg)
    if "--gate" not in sys.argv:
        for ln in lines:
            print("   %s" % ln)
    return rc


if __name__ == "__main__":
    sys.exit(main())
