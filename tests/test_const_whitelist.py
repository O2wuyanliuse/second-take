# -*- coding: utf-8 -*-
"""_const.py（画幅常量普查）的用例。

比例字面量一律现场拼出来（"16" + ":9" 之类）——用例文件自己也是普查的靶，
写死一个字面量就等于给自己造一条白名单外命中。
"""

import importlib.util
import json

from helpers import REPO, run

_spec = importlib.util.spec_from_file_location("st_const", REPO / "gate" / "_const.py")
_const = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_const)

R169 = "16" + ":9"
R916 = "9" + ":16"
KEY = "画" + "幅"                      # 键名也拼出来：引号包着的键名自己就是读取点形状
QK = chr(34) + KEY + chr(34)           # ASCII 引号包着的配置键＝读取点形状
Q = lambda s: chr(34) + s + chr(34)     # noqa: E731


def _files():
    return {
        "tools/_config.py": ("ASPECT_KEY = " + QK + "\n"
                             "ASPECT_CHOICES = (" + Q(R169) + ", " + Q(R916) + ", " + Q("1:1") + ")\n"
                             "DEFAULT_ASPECT = " + Q(R169) + "\n"),
        "config.example.json": "{\n  " + QK + ": " + Q(R169) + "\n}\n",
        "a.md": "历史证据：首帧出成了 " + R169 + "，直接丢进图生视频\n",
    }


def _entries():
    return [
        {"file": "config.example.json", "anchor": QK + ": " + Q(R169)},
        {"file": "tools/_config.py", "anchor": "ASPECT_CHOICES = (" + Q(R169) + ", " + Q(R916) + ", " + Q("1:1") + ")"},
        {"file": "tools/_config.py", "anchor": "DEFAULT_ASPECT = " + Q(R169)},
        {"file": "a.md", "anchor": "历史证据：首帧出成了 " + R169 + "，直接丢进图生视频"},
    ]


def test_clean_core_rc0():
    rc, msg, _ = _const.judge_core(_files(), _entries())
    assert rc == 0, msg
    assert "读取点 1 处" in msg


def test_uncovered_hardcode_red():
    f = _files()
    f["b.md"] = "画幅必须 " + R169 + "\n"
    rc, msg, lines = _const.judge_core(f, _entries())
    assert rc == 1
    assert "白名单外写死" in msg
    assert any("b.md:1" in ln for ln in lines)


def test_w1_anchor_expired_red():
    e = _entries()
    e[3]["anchor"] = e[3]["anchor"].replace("首帧", "首桢")   # 改一字＝锚过期
    rc, msg, _ = _const.judge_core(_files(), e)
    assert rc == 1
    assert "白名单条目过期" in msg


def test_w2_dangling_red():
    e = _entries() + [{"file": "nope.md", "anchor": "十二字以上的锚文本片段"}]
    rc, msg, _ = _const.judge_core(_files(), e)
    assert rc == 1
    assert "悬空" in msg


def test_readpoint_duplicate_red():
    f = _files()
    f["c.py"] = "K = " + QK + "\n"
    rc, msg, _ = _const.judge_core(f, _entries())
    assert rc == 1
    assert "读取点应恰好 1 处" in msg


def test_readpoint_whitelist_cannot_exempt():
    """R-6：读取点豁免按文件名写死——给第二处读取点加同锚白名单条目，仍须红。"""
    f = _files()
    f["c.py"] = "K = " + QK + "\n"
    e = _entries() + [{"file": "c.py", "anchor": "K = " + QK}]
    rc, msg, _ = _const.judge_core(f, e)
    assert rc == 1, "加了白名单就放过第二处读取点＝豁免没按文件名写死"
    assert "读取点应恰好 1 处" in msg


def test_timestamp_not_a_hit():
    f = _files()
    f["d.md"] = "证据（2026-10-29 09:16）\n"   # 时间戳里的时分前面挨着数字，不算
    rc, msg, _ = _const.judge_core(f, _entries())
    assert rc == 0, msg


def test_real_repo_judge_green():
    rc, msg, lines = _const.judge(str(REPO))
    assert rc == 0, msg + "\n" + "\n".join(lines)


def test_profile_has_const_applicable():
    d = json.loads((REPO / "gate_profile.json").read_text(encoding="utf-8"))
    assert "_const" in d["适用"]
    assert "_const" not in d["不适用"]


def test_gate_runs_const_when_applicable():
    p = run(REPO, "gate/_gate.py", "--each")
    assert "✅ 旧常量残留（_const.py）" in p.stdout, p.stdout[-800:]


def test_gate_skips_const_without_profile_entry(tmp_path):
    """反向：只加脚本、不改 profile，门禁仍旧 ⏭——适用表才是开关。"""
    d = json.loads((REPO / "gate_profile.json").read_text(encoding="utf-8"))
    d["适用"] = [x for x in d["适用"] if x != "_const"]
    prof = tmp_path / "profile_no_const.json"
    prof.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    p = run(REPO, "gate/_gate.py", "--profile", str(prof), "--each")
    assert "⏭ 旧常量残留（_const.py）" in p.stdout, p.stdout[-800:]

def test_whitelist_files_all_in_package():
    """R-3：白名单每条 file 必须真进用户包。

    登记了不随包的文件（如只留在仓库的发版说明），用户解压后 git init 跑门禁，
    _const 会因「文件不在」报 W2 悬空＝开箱红。复用打包侧的清单装载，不另写解析。
    """
    spec = importlib.util.spec_from_file_location("st_bpp", REPO / "tools" / "build_public_package.py")
    bpp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bpp)
    inc, exc = bpp.load_manifest(REPO / "publish_manifest.txt")
    packed = {f for f in bpp.tracked("git", REPO)
              if any(p.match(f) for p in inc) and not any(p.match(f) for p in exc)}
    wl = json.loads((REPO / "gate" / "_const_whitelist.json").read_text(encoding="utf-8"))
    missing = [e["file"] for e in wl["entries"] if e["file"] not in packed]
    assert not missing, "白名单登记了不随包的文件：" + "、".join(missing)

