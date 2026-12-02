#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""升版闸：包内内容件改了而 VERSION 没升，须写 [no-release-needed: 理由] 才放行。

内容件按 publish_manifest.txt 白名单判定（仓根 README 在包内）。语义：
  - 内容件改 ＋ VERSION 未变 ＋ 无 [no-release-needed: 理由] → 阻断（1）。
    页面先行（仓根 README 改而不升版）靠这个 trailer 放行，不做成永久阻断。
  - VERSION 变 ＋ 内容件未改 → 提示「外壳不必升版」，不阻断（0）。
  - 其余 → 0。
退出码：0 绿／1 阻断（与本仓 pre-commit 约定一致；提示只打印不退非零）。

内容件判定镜像 build_public_package.load_manifest（同一份白名单，避免两套口径漂移）。
提交信息：闸挂在 commit-msg（不是 pre-commit）——实测 pre-commit 阶段 git 尚未把本次
信息写进 .git/COMMIT_EDITMSG（仍是上一条），trailer 豁免会失真；commit-msg 的 "$1" 才是本次
信息。故 .githooks/commit-msg 以 --message-file "$1" 调用本闸。COMMIT_EDITMSG 回退仅供手动
跑／用例，不用于 pre-commit。
"""

import argparse
import pathlib
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

_HERE = pathlib.Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))
from build_public_package import load_manifest  # noqa: E402  单一事实源

TAG_RE = re.compile(r"\[no-release-needed[:：][^\]\n]{2,}\]")


def is_content(posix, inc, exc):
    """与 build_public_package 打包判定同口径：命中白名单且不被排除。"""
    if not any(r.match(posix) for r in inc):
        return False
    if any(r.match(posix) for r in exc):
        return False
    return True


def decide(staged, inc, exc, msg):
    """纯判定：返回 (rc, touched, note)。staged 为 git 路径列表（posix）。"""
    touched = [f for f in staged
               if f != "VERSION" and is_content(f.replace("\\", "/"), inc, exc)]
    version_bumped = "VERSION" in staged
    exempt = TAG_RE.search(msg or "") is not None
    if touched and not version_bumped and not exempt:
        return 1, touched, "内容件改而 VERSION 未升，且无 [no-release-needed: 理由]"
    if version_bumped and not touched:
        return 0, [], "VERSION 升了但没改包内内容件——外壳不必升版"
    return 0, [], ""


def _git(repo, *args):
    r = subprocess.run(["git", "-c", "core.quotepath=false", *args],
                       cwd=str(repo), capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("git %s 失败：%s" % (" ".join(args),
                            r.stderr.decode("utf-8", "replace").strip()[:200]))
    return r.stdout.decode("utf-8", "replace")


def staged_files(repo):
    out = _git(repo, "diff", "--cached", "--name-only", "-z")
    return [p for p in out.split("\0") if p]


def read_msg(repo, message_file):
    if message_file:
        return pathlib.Path(message_file).read_text(encoding="utf-8", errors="replace")
    gitdir = _git(repo, "rev-parse", "--absolute-git-dir").strip()
    p = pathlib.Path(gitdir) / "COMMIT_EDITMSG"
    if p.exists():
        return p.read_text(encoding="utf-8", errors="replace")
    return ""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(_HERE.parent))
    ap.add_argument("--message-file", default="")
    a = ap.parse_args(argv)
    repo = pathlib.Path(a.repo).resolve()
    man = repo / "publish_manifest.txt"
    if not man.exists():
        print("[升版闸] 阻断：找不到 publish_manifest.txt，无法判定内容件。", file=sys.stderr)
        return 1
    try:
        inc, exc = load_manifest(man)
        staged = staged_files(repo)
        msg = read_msg(repo, a.message_file)
    except RuntimeError as e:
        print("[升版闸] 阻断：%s" % e, file=sys.stderr)
        return 1
    if not staged:
        return 0
    rc, touched, note = decide(staged, inc, exc, msg)
    if rc == 1:
        print("[升版闸] 阻断：改了包内内容件而 VERSION 没升，也没写 [no-release-needed: 理由]。")
        for f in touched:
            print("   - " + f)
        print("   要么升 VERSION 走发版轮，要么提交信息加 [no-release-needed: 理由]（页面先行）。")
        return 1
    if note:
        print("[升版闸] 提示：" + note + "。（不阻断）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
