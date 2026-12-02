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
import shutil
import subprocess
from pathlib import Path

import pytest

from helpers import REPO

SLOTS = ["景别与机位", "主体与动作", "运镜", "光与时", "环境与世界状态", "时长与收束", "接线"]
SKELETON = REPO / "Agent框架" / "21_镜头提示词骨架_v1.md"
SAMPLE = REPO / "templates" / "镜头提示词样张.md"
FILLER = REPO / "Agent框架" / "[视图]调度精修填表器.html"
SEVEN = REPO / "Agent框架" / "07_视觉提示词规则.md"
# 2026-12-02 重钉：ST 落地单授权 07 标题条数 41→48 ＋ 车厢/神龛脱敏抽象 ＋ 边界告知一行（裁决4·框架补 E2–E8 入口；规律结论一字未动），规范化 sha256 随之更新。
SEVEN_SHA = "f7f0a8b6a7d72bfac39d59509c1fe529ff5ad15c0f39a209cfd21f96047b8e99"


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
    # # 开头是注释行（词表格式同 _leakscan.py），跳过——否则 # 会被当 1 字红串
    # 命中骨架／样张的 Markdown 标题（审码 R-1）。
    return [s for s in (x.strip() for x in re.split(r"[|\r\n]+", raw)) if s and not s.startswith("#")]


def _scan_paths(paths, red):
    """扫 paths 每个文件，命中只报「文件名＋序号＋词长＋sha256 前 8 位」，不印词本身。

    词表从 secret 注入，公开仓 Actions 日志谁都能看——把词打进断言消息等于换个
    出口自泄一次（R-9①-1）。这里只给可定位、不可还原的指纹。
    """
    reports = []
    for f in paths:
        text = f.read_text(encoding="utf-8")
        for i, w in enumerate(red):
            if w in text:
                digest = hashlib.sha256(w.encode("utf-8")).hexdigest()[:8]
                reports.append("%s#%d(len=%d,sha=%s)" % (f.name, i, len(w), digest))
    return reports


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
    raw = os.environ.get("ST_RED_STRINGS", "")
    red = _red_strings()
    if not red:
        if not raw:
            pytest.skip("未注入红串清单，维护侧用 ST_RED_STRINGS 跑")
        # R13-2：只对 raw=='' 放行 skip（fork PR 真空 secret）；非空但全注释/纯空白（无有效词）＝没查成，必须 fail。
        raise AssertionError("ST_RED_STRINGS 非空但无有效词（全注释/纯空白）——红串机查没查成，不算通过")
    hits = _scan_paths([SKELETON, SAMPLE], red)
    assert not hits, hits


@pytest.mark.parametrize(
    "raw",
    ["假词甲|假词乙", "假词甲\n假词乙", "假词甲|假词乙\n假词丙", "假词甲\r\n假词乙"],
)
def test_red_strings_injection_scans(monkeypatch, tmp_path, raw):
    """R-11 F3：注入用例走真用例 test_new_files_no_red_strings，不只调 _scan_paths。

    monkeypatch 模块级 SKELETON／SAMPLE 指 tmp 假词文件，真用例应扫到命中→AssertionError。
    若接线断（_red_strings 返 [] → skip，或真用例不扫），pytest.raises(AssertionError)
    抓不到→红。竖线／换行／混合／CRLF 注入都解析得到、词尾不带回车符。
    """
    monkeypatch.setenv("ST_RED_STRINGS", raw)
    red = _red_strings()
    assert "假词甲" in red and "假词乙" in red
    assert all("\r" not in w and w == w.strip() for w in red)
    sk = tmp_path / "skeleton.md"
    sk.write_text("正文含假词甲", encoding="utf-8")
    sa = tmp_path / "sample.md"
    sa.write_text("正文含假词乙", encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "SKELETON", sk)
    monkeypatch.setattr(sys.modules[__name__], "SAMPLE", sa)
    with pytest.raises(AssertionError):
        test_new_files_no_red_strings()


def test_red_strings_injection_scans_sample_side(monkeypatch, tmp_path):
    """R12-5c：骨架干净／样张含假词→真用例仍须 AssertionError（钉 _scan_paths 真扫 SAMPLE）。
    变异：_scan_paths 只扫 [SKELETON] 漏 SAMPLE→这条红。"""
    monkeypatch.setenv("ST_RED_STRINGS", "假词甲")
    sk = tmp_path / "skeleton.md"
    sk.write_text("骨架干净无假词", encoding="utf-8")
    sa = tmp_path / "sample.md"
    sa.write_text("样张含假词甲", encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "SKELETON", sk)
    monkeypatch.setattr(sys.modules[__name__], "SAMPLE", sa)
    with pytest.raises(AssertionError):
        test_new_files_no_red_strings()


def test_scan_message_hides_word(tmp_path):
    """R-9①-1：命中消息只印文件名＋序号＋词长＋sha8，不许印词本身（公开日志谁都能看）。"""
    fake = "样本假词甲乙丙"
    p = tmp_path / "leak.md"
    p.write_text("前缀" + fake + "后缀", encoding="utf-8")
    hits = _scan_paths([p], [fake])
    with pytest.raises(AssertionError) as ei:
        assert not hits, hits
    msg = str(ei.value)
    assert fake not in msg
    assert "leak.md" in msg and "#0" in msg
    assert "len=%d" % len(fake) in msg
    assert hashlib.sha256(fake.encode("utf-8")).hexdigest()[:8] in msg


def test_red_strings_empty_skips(monkeypatch):
    """R-8a：空串（fork PR 拿不到 secret）→ skip，理由要印出来，不许静默。"""
    monkeypatch.setenv("ST_RED_STRINGS", "")
    with pytest.raises(pytest.skip.Exception):
        test_new_files_no_red_strings()


def test_red_strings_all_comments_fails(monkeypatch):
    """R12-4：有 ST_RED_STRINGS 但全注释/纯空白（无有效词）→ 不许 skip，必须 fail（不算通过）。
    变异：真用例还原无条件 skip→这里把 skip 转成 fail→红（skip 不算通过）。"""
    monkeypatch.setenv("ST_RED_STRINGS", "# 全是注释\n#\n   \n")
    try:
        test_new_files_no_red_strings()
    except AssertionError:
        return                                   # 正确：非空但无有效词→fail
    except pytest.skip.Exception:
        pytest.fail("R12-4：全注释/纯空白 secret 被当成 skip——须 fail，skip 不算通过")
    pytest.fail("R12-4：全注释/纯空白 secret 竟判绿——须 fail")


def test_red_strings_pure_whitespace_fails(monkeypatch):
    """R13-2：纯空白/纯换行 tab（有环境变量、无有效词）→ 必须 fail，不许 skip。
    只对 raw=='' 放行 skip（fork PR 真空 secret）。变异：还原 if not raw.strip()→纯空白走 skip→红。"""
    monkeypatch.setenv("ST_RED_STRINGS", "   \n\t")
    try:
        test_new_files_no_red_strings()
    except AssertionError:
        return                                   # 正确：非空但无有效词→fail
    except pytest.skip.Exception:
        pytest.fail("R13-2：纯空白 secret 被当成 skip——须 fail，skip 不算通过")
    pytest.fail("R13-2：纯空白 secret 竟判绿——须 fail")


def test_red_strings_skips_comments(monkeypatch):
    """审码 R-1：# 开头是注释行，跳过；裸 # 分隔行也跳过，不当 1 字红串。"""
    monkeypatch.setenv("ST_RED_STRINGS", "# 说明\n假词甲\n#\n假词乙\n")
    assert _red_strings() == ["假词甲", "假词乙"]


def test_new_files_no_red_with_commented_list(monkeypatch):
    """审码 R-1：带注释的词表注入，真用例不红（注释里的 # 不命中 Markdown 标题）。"""
    monkeypatch.setenv("ST_RED_STRINGS", "# 注释行\n#\n假词甲\n")
    test_new_files_no_red_strings()  # 假词甲不在骨架／样张 → 不红不 skip


def test_ci_red_string_step_fails_on_empty_secret():
    """F9：CI ⑦ 主仓 secret 为空必须 ::error:: 失败，不许静默 skip 当通过；
    fork PR 仍许 skip（⑦ 说明步印原因）。钉 ci.yml ⑦ 步有空表守卫。"""
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "ST_RED_STRINGS: ${{ secrets.PUBLIC_DENYLIST }}" in ci, "⑦ 须从 secret 注入红串"
    assert '[ -z "$ST_RED_STRINGS" ]' in ci, "⑦ 须查空表"
    assert "红串机查没查成，不算通过" in ci, "⑦ 空表须 ::error:: 不算通过"
    assert "全注释/纯空白" in ci, "⑦ 须堵全注释/纯空白 secret（R12-4）"
    assert "无有效词" in ci, "⑦ 全注释守卫须明说无有效词不算通过（R12-4）"


def _find_bash():
    """R13-3：找 bash——先 PATH，再经 git --exec-path 推导（Windows PortableGit：
    git-core → libexec → ucrt64/mingw64 → 根，bin/bash.exe；布局层数不同逐层试）。
    两处都无返回 None（用例 skip，CI Linux 必有 bash）。"""
    b = shutil.which("bash")
    if b:
        return b
    r = subprocess.run(["git", "--exec-path"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode == 0 and r.stdout.strip():
        ep = Path(r.stdout.strip())
        for up in (ep.parent.parent, ep.parent.parent.parent):
            cand = up / "bin" / "bash.exe"
            if cand.exists():
                return str(cand)
    return None


def _ci7_guard_script():
    """从 ci.yml 抽 ⑦ 用例步 run 块的守卫部分（切掉 python -m pytest），代入 GitHub
    上下文表达式模拟主仓 push（非 fork PR）→守卫条件为真，供真跑。"""
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    m = re.search(r"- name: ⑦ 用例（测本库的检查器）.*?\n        run: \|\n(.*?)(?=\n      - name:|\Z)",
                  ci, re.S)
    assert m, "⑦ 用例步 run 块没找到"
    lines = [ln[10:] if ln.startswith("          ") else ln for ln in m.group(1).split("\n")]
    script = "\n".join(lines)
    idx = script.find("python -m pytest")
    assert idx > 0, "⑦ 守卫后须有 python -m pytest 作切点"
    script = script[:idx]
    script = script.replace("${{ github.event_name }}", "push")
    script = script.replace("${{ github.event.pull_request.head.repo.full_name }}", "")
    script = script.replace("${{ github.repository }}", "owner/repo")
    return script


def test_ci_red_string_guard_real_run():
    """R13-3：⑦ 守卫真跑三态——空串/全注释→rc≠0，有词→rc0。不再只钉 ci.yml 字面
    （删 exit 1／把 valid 判断改恒假，字面断言照绿，真跑才抓得到）。bash 经 PATH 或
    git --exec-path 推导；两处都无才 skip 并印原因（CI Linux 必有 bash）。"""
    bash = _find_bash()
    if not bash:
        pytest.skip("本机无 bash（PATH 与 git --exec-path 推导都没有），CI 跑")
    script = _ci7_guard_script()
    e = os.environ.copy()
    e["PATH"] = str(Path(sys.executable).parent) + os.pathsep + e.get("PATH", "")
    e["PYTHONIOENCODING"] = "utf-8"
    for raw, must_fail in [("", True), ("# 全是注释\n#\n   \n", True), ("词甲\n词乙\n", False)]:
        e["ST_RED_STRINGS"] = raw
        r = subprocess.run([bash, "-s"], input=script, cwd=str(REPO), capture_output=True,
                           text=True, encoding="utf-8", errors="replace", env=e)
        detail = "secret=%r rc=%d\n%s" % (raw, r.returncode, r.stdout + r.stderr)
        if must_fail:
            assert r.returncode != 0, "应失败（rc≠0）：" + detail
        else:
            assert r.returncode == 0, "应通过（rc0）：" + detail
