"""件H：发版说明文件＋早失败闸（ST 1.1.0 步骤8c）。

H1 .github/release_notes/v1.1.0.md 在、三块齐。
H2 check job tag 触发早失败行（判据之前）＋release 步 --notes-file（替换写死 --notes）。
反向：文件缺了，早失败命令 rc≠0（用 Git 自带 bash 实跑那行 shell）。
"""
import shutil
import subprocess
from pathlib import Path

from helpers import REPO

YML = (REPO / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
NOTES = REPO / ".github" / "release_notes" / "v1.1.0.md"


def _find_bash():
    b = shutil.which("bash")
    if b:
        return b
    git = shutil.which("git")
    if git:
        cand = Path(git).resolve().parent.parent / "bin" / "bash.exe"
        if cand.is_file():
            return str(cand)
    return None


def test_notes_file_exists():
    assert NOTES.is_file()
    txt = NOTES.read_text(encoding="utf-8")
    for block in ("## 这版你会看见", "## 要注意的", "## 细节在哪"):
        assert block in txt


def test_check_job_early_fail_line():
    assert 'test -f ".github/release_notes/${GITHUB_REF_NAME}.md"' in YML
    assert "::error::缺发版说明" in YML
    guard = YML.index('test -f ".github/release_notes/${GITHUB_REF_NAME}.md"')
    criteria = YML.index("发布判据（树 + 历史 + tag）")
    assert guard < criteria


def test_release_uses_notes_file():
    assert '--notes-file ".github/release_notes/${{ github.ref_name }}.md"' in YML
    assert '--notes "见 CHANGELOG.md' not in YML


def test_release_guard_before_create():
    guard = YML.index('test -f ".github/release_notes/${{ github.ref_name }}.md"')
    create = YML.index("gh release create")
    assert guard < create


def test_reverse_missing_notes_fails(tmp_path):
    bash = _find_bash()
    assert bash, "需要 bash 实跑早失败闸（CI ubuntu 自带；Windows 用 Git 自带 bash）"
    cmd = 'test -f "$1" || { echo "::error::缺发版说明"; exit 1; }'
    present = tmp_path / "v1.1.0.md"
    present.write_text("x", encoding="utf-8")
    ok = subprocess.run(
        [bash, "-c", cmd, "_", present.as_posix()],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    assert ok.returncode == 0
    bad = subprocess.run(
        [bash, "-c", cmd, "_", (tmp_path / "absent.md").as_posix()],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    assert bad.returncode != 0
    assert "缺发版说明" in bad.stdout
