# -*- coding: utf-8 -*-
"""升版闸判据（内容件按 publish_manifest.txt 包内白名单）。

三态：①内容件改无 bump 无 trailer → 阻断 ②同上有 trailer → 绿
③外壳改带 bump → 提示不阻断。内容件＝publish_manifest.txt 包内白名单
（仓根 README 在包内）；VERSION 自身不算内容件。
"""

import importlib.util

import pytest

from helpers import REPO, commit, copy_into, git, new_repo, run, write


def _load():
    spec = importlib.util.spec_from_file_location(
        "cvb_under_test", REPO / "tools" / "check_version_bump.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def mod():
    return _load()


def _inc_exc(mod, tmp_path, lines):
    p = write(tmp_path, "publish_manifest.txt", "\n".join(lines) + "\n")
    return mod.load_manifest(p)


# --- A 纯判定 decide() ---
def test_content_no_bump_no_trailer_blocks(mod, tmp_path):
    inc, exc = _inc_exc(mod, tmp_path, ["README.md", "stage0.md", "VERSION"])
    rc, touched, _ = mod.decide(["README.md"], inc, exc, "just a page tweak")
    assert rc == 1 and "README.md" in touched


def test_content_no_bump_with_trailer_passes(mod, tmp_path):
    inc, exc = _inc_exc(mod, tmp_path, ["README.md", "VERSION"])
    rc, _, _ = mod.decide(["README.md"], inc, exc,
                          "page first\n\n[no-release-needed: 页面先行随下版]")
    assert rc == 0


def test_shell_with_bump_hint(mod, tmp_path):
    inc, exc = _inc_exc(mod, tmp_path, ["README.md", "VERSION"])
    rc, touched, note = mod.decide(["VERSION", "notes.txt"], inc, exc, "bump")
    assert rc == 0 and touched == [] and "外壳不必升版" in note


def test_content_with_bump_passes(mod, tmp_path):
    inc, exc = _inc_exc(mod, tmp_path, ["README.md", "VERSION"])
    rc, _, note = mod.decide(["README.md", "VERSION"], inc, exc, "release")
    assert rc == 0 and note == ""


def test_shell_no_bump_passes(mod, tmp_path):
    inc, exc = _inc_exc(mod, tmp_path, ["README.md", "VERSION"])
    rc, _, _ = mod.decide(["notes.txt"], inc, exc, "tweak")
    assert rc == 0


def test_version_only_is_hint(mod, tmp_path):
    inc, exc = _inc_exc(mod, tmp_path, ["README.md", "VERSION"])
    rc, touched, note = mod.decide(["VERSION"], inc, exc, "bump")
    assert rc == 0 and touched == [] and note


def test_empty_trailer_reason_not_exempt(mod, tmp_path):
    inc, exc = _inc_exc(mod, tmp_path, ["README.md", "VERSION"])
    rc, _, _ = mod.decide(["README.md"], inc, exc, "[no-release-needed: ]")
    assert rc == 1


def test_trailer_chinese_colon(mod, tmp_path):
    inc, exc = _inc_exc(mod, tmp_path, ["README.md", "VERSION"])
    rc, _, _ = mod.decide(["README.md"], inc, exc, "[no-release-needed：页面先行]")
    assert rc == 0


def test_exclude_pattern(mod, tmp_path):
    inc, exc = _inc_exc(mod, tmp_path, ["docs/**", "!docs/secret.md", "VERSION"])
    assert mod.is_content("docs/a.md", inc, exc)
    assert not mod.is_content("docs/secret.md", inc, exc)


# --- B 真清单分类（钉住闸与打包同口径）---
def test_real_manifest_classification(mod):
    inc, exc = mod.load_manifest(REPO / "publish_manifest.txt")
    for f in ["README.md", "README.en.md", "assets/hero.svg", "tools/status.py",
              "skills/ai-video-pipeline/references/stage0_原文喂入.md",
              "Agent框架/02_流程层_交接防错.md"]:
        assert mod.is_content(f, inc, exc), f
    for f in ["tests/test_version_bump.py", ".githooks/pre-commit",
              "tools/check_version_bump.py", "docs/maintain/维护方法.md",
              "packaging/_style.py"]:
        assert not mod.is_content(f, inc, exc), f


# --- C 端到端 main()（临时仓，子进程）---
def _repo(tmp_path):
    root = new_repo(tmp_path / "r")
    copy_into(root, "tools/check_version_bump.py",
              "tools/build_public_package.py", "tools/verify_release.py")
    write(root, "publish_manifest.txt", "README.md\nstage0.md\nVERSION\n")
    write(root, "VERSION", "1.0.0 · 2026-01-01\n")
    write(root, "README.md", "# hi\n")
    write(root, "stage0.md", "stage0\n")
    write(root, "notes.txt", "shell\n")
    commit(root, "init")
    return root


def test_e2e_block(tmp_path):
    root = _repo(tmp_path)
    write(root, "README.md", "# changed\n")
    git(root, "add", "README.md")
    write(root, ".git/COMMIT_EDITMSG", "page tweak no trailer")
    r = run(root, "tools/check_version_bump.py")
    assert r.returncode == 1, r.stdout + r.stderr


def test_e2e_trailer_pass(tmp_path):
    root = _repo(tmp_path)
    write(root, "README.md", "# changed\n")
    git(root, "add", "README.md")
    write(root, ".git/COMMIT_EDITMSG", "page first\n\n[no-release-needed: 页面先行]")
    r = run(root, "tools/check_version_bump.py")
    assert r.returncode == 0, r.stdout + r.stderr


def test_e2e_shell_bump_hint(tmp_path):
    root = _repo(tmp_path)
    write(root, "VERSION", "1.0.1 · 2026-01-02\n")
    write(root, "notes.txt", "shell2\n")
    git(root, "add", "VERSION", "notes.txt")
    write(root, ".git/COMMIT_EDITMSG", "bump")
    r = run(root, "tools/check_version_bump.py")
    assert r.returncode == 0 and "外壳不必升版" in r.stdout, r.stdout + r.stderr
