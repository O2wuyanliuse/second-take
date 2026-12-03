<div align="center">

# Second Take

[![release](https://img.shields.io/github/v/release/O2wuyanliuse/second-take)](https://github.com/O2wuyanliuse/second-take/releases) [![downloads](https://img.shields.io/github/downloads/O2wuyanliuse/second-take/total)](https://github.com/O2wuyanliuse/second-take/releases) [![license](https://img.shields.io/badge/license-Apache--2.0%20%7C%20CC%20BY--SA%204.0-blue)](LICENSE) [![python](https://img.shields.io/badge/python-3.11%2B-blue)](https://www.python.org/)

[简体中文](README.md) | English

![red -> fix -> green](assets/hero.svg)

</div>

Second Take is a workflow skeleton for long-form AI comic and video projects.

It lays the chain — source text, settings, storyboard, prompts, generation check — out in a fixed order: what each step hands over, what it keeps on record, and what counts as passing are all written down. If you have an idea but no clue where to start, you don't build the process yourself; you walk the skeleton one slot at a time.

The other problem it solves is tracing root causes. Thirty shots into a long project the output looks wrong and you often can't tell which step drifted; because every step keeps a record, you can flip back and compare, pin it to one slot and one line, and not re-roll the whole piece.

Plainly: at the high end it walks someone who has never run a long project through their first one; at the low end it at least keeps a trace of every step — when something goes wrong, or the output doesn't match what you expected, you can flip through the traces and find the root cause. For now, those two things.

Generation and editing are not its job. Keep using the skills or platforms you like; the skeleton only handles order, records, and the passing criteria. Whether the art and the acting are good is finally your eye's call.

To run it: download the zip, unpack, run `python tools/bootstrap.py`, see the three status lines; put your source text in `input/` and start from E0.

What we make is the confidence to call for a second take.

## What it does

It can: point at which line, which slot, which image drifted, and give you the fix and the comparison.

- A story → storyboard → reproducible prompts → an image, without coming back to ask a human halfway.
- Every slot writes down *why* it is shot that way — not "roll until something looks right".
- Every step has an acceptance test: what counts as passed, who decides when it fails.
- The skills you already use stay: they generate, the skeleton judges.

## What it doesn't do

It cannot: generate for you, edit for you, or decide for you whether the art is good.

- **It does not generate images, edit video, or voice anything.** Pictures and cuts still come from your own models and tools; the skeleton only decides whether a frame passes.
- **It does not decide for you.** Where judgement is needed it stops and asks, instead of walking on.
- **It is not a prompt template collection.** Copying it as templates will waste it (see "Boundaries and disclaimer").
- **No network, no upload, no reading elsewhere on your machine.** Criteria are files, not services: no MCP, no vector store, no memory plugin, no pile of skills, and no API key needed to self-check.

| Who you are | Where to start |
|---|---|
| Want to see what it actually does | [Three steps to start](#three-steps-to-start): get the package → install → see three lines → first image |
| Have a mature workflow, just want it to judge | Hang your existing skills on it; it only judges, never generates |
| Just looking, two minutes | Download the zip → run `python tools/bootstrap.py` → see three lines |

## Three steps to start

### Step 1: Get the package

Download `second-take-x.y.z-win.zip` from [Releases](https://github.com/O2wuyanliuse/second-take/releases), or `git clone` this repository (clone only matters if you want to follow updates).

**You need Python 3.11+**, nothing else. The `-win` in the file name is history, not a platform limit: the package is plain text and Python, no binaries; macOS and Linux use the same one.

### Step 2: Install

Installing only prepares the environment. It does not start work — that is step 3.

**A. Let your AI install it (recommended)**

Drag the zip straight into your AI workbench's chat (DSH, Claude Code, Cursor — any of them) together with this line:

> Unpack this archive into an empty directory, run `python tools/bootstrap.py` there, and paste back the three lines it prints. It only means the install worked, not that work has started.

**If you don't want to open a terminal, that is the whole install.**

**B. Do it yourself**

In the unpacked directory:

```bash
python tools/bootstrap.py           # create the workspace, then self-check once
python tools/bootstrap.py --check   # inspect only, writes nothing
```

**On a clean machine the first command is always `bootstrap.py`, never `--check`**: the workspace does not exist yet, so `--check` will fail — that is "not built yet", not "broken"; bootstrap is not starting work (see step 3).

`pytest` and `ruff` are optional: you can start without them. The test suite and CI dependencies are maintainer-only and not shipped with the package — see the repository page if you want to run them.

### Step 3: Read what it said, then paste the prompt

At this point it is still "waiting to start": it will not queue the steps on its own; you paste the whole kickoff prompt in.

What you get after installing is not a wall of green — it is these three lines:

```
我在哪：工作区已建好，但 input/ 里还没有原文   (where I am: workspace built, no source text in input/ yet)
能自动检查的：4/20（20%）                      (machine-checkable: 4 of 20, 20%)
下一步：① 放原文进 workspace/input/ ② 对 AI 说「按 E0 开工」（E0 会把 input/ 原文落一份到 00_原著/ 并登记投喂台账，覆盖率在这一步之后才涨） ③ 只想看看就说「跑一段样例」   (next: ① put source in input/, ② tell the AI "start at E0" — E0 copies input/ source into 00_原著/ and logs the feeding ledger, coverage only rises after this step; ③ just want a look? say "run a sample")
```

The same text is written to `workspace/开工报告.md`; to see it again at any time: `python tools/status.py`.

On the first run only 4 of the 20 items can be judged. Nothing has been fed in, so of course few can be judged. Once the source text is in `input/` and E0 registration has run, that rises to 5; as the steps move forward it keeps growing. Art direction and acting texture are not auto-judged; those are left to your eye.

Legend: skip = the machine does not judge (handed to the criteria table and your eye) | note = the machine can judge but only reminds for now | green = the machine judged it passed; fresh → filled is the two states "just unpacked → source in and E0 run".

| # | Item | What the machine judges | What is left to your eye | fresh → filled |
|---|---|---|---|---|
| 1 | Truth-source gate | Whether the state source and templates exist | Whether the state source is written right and current | skip → skip |
| 2 | Text-vs-ledger check | None (a method repo has no body text) | Whether text and final draft match the ledger | skip → skip |
| 3 | Retired-word residue | Whether old wording coexists after a rename | Which word counts as retired, whether the replacement fits | skip → skip |
| 4 | Reference anchors | Whether referenced paths exist | Whether the target is the current valid version | skip → skip |
| 5 | Criteria reference | Whether the anchor table exists, whether two places disagree | Whether the baseline is set right | skip → skip |
| 6 | Kickoff entry card | Whether the state card exists, whether derived numbers are hand-written | Whether "where we are now" on the card is accurate | skip → skip |
| 7 | Copy consistency | Whether the five copies are in sync | Which copy counts as the original | skip → skip |
| 8 | Layer purity | Whether the generic layer mixes in project layer | Which words count as project proper names | skip → skip |
| 9 | Proper-name reconciliation | None | Whether the name table is complete, whether terms drift | skip → skip |
| 10 | Old-constant residue | Numbers and wording against the ledger (now a note) | Whether a new number belongs in the ledger | note → note |
| 11 | Index-layer calibration | None | Whether index and final draft drift apart | skip → skip |
| 12 | Copyright red line | Whether the red-line file exists, whether the wordlist was deleted | Whether the red-line clauses are enough | green → green |
| 13 | Skill sync | Compares structure, not content | Whether skill behaviour is equivalent | skip → skip |
| 14 | Re-roll cost | None | Whether budget and responsibility layers are set reasonably | skip → skip |
| 15 | Asset usage | Whether the ledger exists, whether it is on disk | Whether these slots should reference the asset | skip → skip |
| 16 | Orphan files | Whether top-level files are referenced by any doc | Whether an orphan stays or goes | green → green |
| 17 | Sync break-guard | Whether the six ledgers are wanted | Whether ledger content is right | skip → skip |
| 18 | In-repo broken links | Whether relative links in docs resolve | Whether linked content is stale | green → green |
| 19 | Feed registration | 00_原著/ + ledger + three elements + data row | Whether the three are written right, whether genre is judged right | note → green |
| 20 | Slot mounting | Whether mount-point shapes are complete | Whether what is mounted belongs there | green → green |

Items the machine could judge but has not wired up yet are listed in the roadmap and added one by one; full automation is not promised. Pure human-judgement items (art direction, acting texture) are a design decision, deliberately not automated.

## Then: your first frame

Open `开工提示词.md` (Chinese) and paste that whole block into your AI. It asks you three questions first (where the source is / what genre / how it relates to the original), then takes you to your first frame. **You do not need to read any document before that.**

Stuck or nothing comes out: [open an Issue](https://github.com/O2wuyanliuse/second-take/issues) with the output of `python tools/doctor.py`.

## What's inside

| Directory | What it is |
|---|---|
| `Agent框架/` | Per-step norms and criteria tables (count with `ls`; docs don't quote numbers) |
| `shapes/` | Empty criteria / step / handoff forms. The questions; take just one if you like |
| `rules/` | The *shape* of a criterion is public; the *binding* is not shipped. Unbound reports "not green" explicitly |
| `skills/` | Two loadable skills: the main pipeline and character turnaround; install and invoke lines sit at the top of each SKILL.md |
| `tools/` | `bootstrap.py` installs, `status.py` shows progress, `doctor.py` health-checks, `evidence.py` stores proof; plus a batch panel and asset measurement |
| `docs/` | Upgrade and rollback (`docs/upgrade.md`); the release process is maintainer-only and lives on the repository page |

To read by pipeline stage, start at `Agent框架/00_主轴_按环节读_v1.md`; if you don't know where to start, open `INDEX.md`.

## Three premises

If you disagree with these three, the norms after them will feel awkward:

- **Long projects rely on ledgers, not memory.** Exactly one ledger decides which version counts; otherwise an old version comes back wearing the disguise of a summary.
- **Drafts are physically separated from the source.** Until every self-check passes, the source is not touched by a single character; anchor pollution is irreversible.
- **A character only judges on what that character knows.** What the author knows must not leak out of a character's mouth.

## Trust and verification

- **No network, no telemetry, no reading elsewhere on your machine**; Python is the only thing to install.
- Want to know **where you are and what will trip you**: `python tools/status.py` — plain language only: coverage, risks, next steps; it always exits 0 (it never blocks you).
- Want to know **the state of this repository and workspace**: `python tools/doctor.py` (six lines: python / git / version / workspace / config / last evidence).
- Want to know **whether you shipped something you shouldn't have**: de-identification and packing are maintainer-only and not shipped with the package — get them from the repository page. It never ships a wordlist: a wordlist spells out the words it bans once over, so it belongs to your project.

## Boundaries and disclaimer

**Never place this package in a global config**: placing its files in a user-level AI config directory (such as ~/.dsh/AGENTS.md) makes them read in every project you run, which is pollution. This package supports only one install: an AGENTS.md inside the project directory.

**This repository is not a prompt encyclopedia; it is criteria and gates.**

This tool does not replace production steps. It only turns the method you already use into machine-checkable rules, and points at contradictions in your operation and conflicts with the criteria.

Its responsibility boundary: when the result is off, it helps you tell whether the prompt was the problem or something else. If you already run a mature prompt skill, keep it — you can let the model turn this run's practice into a few criteria under this repo's rules, and use those to judge the next run.

The prompt experience in this repository is used in exactly two ways: **calibration** (does the skill's output contradict itself, does it turn literary words into numbers, does it fight the criteria) and **setting criteria** (does this slot pass).

**One line: skills generate, this repository judges.**

## The name

`Take 2` on a film set means "one more"; in everyday English `my take` means "how I see it". The name says what it actually does: **regenerate until it is right.**

## License

- Code (`*.py`, scripts, CI): [Apache-2.0](LICENSE) — commercial use allowed, modifications don't have to be open.
- Docs and methodology (`*.md`, images, prompt templates): [CC BY-SA 4.0](LICENSE-DOCS) — commercial use allowed, attribution required, derivatives under the same license.

Out of scope: any novel text, character settings, or media files. This repository contains none and does not accept submissions containing them.

## Contributing

Issues and PRs are welcome: the three-line code of conduct is in the package as `CODE_OF_CONDUCT.md`; the contribution rules (including the licensing clause) live on the repository page.
