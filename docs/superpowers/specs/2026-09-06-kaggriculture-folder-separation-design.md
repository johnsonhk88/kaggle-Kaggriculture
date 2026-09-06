# Kaggriculture — Submit/Experiment Folder Separation

**Date:** 2026-09-06
**Status:** Approved by user ("go")

## Context

The repo currently mixes submission code and experiment code in `src/experiment/`.
The user wants:

- A **submit** folder containing only the curated Kaggle artifact (offline-compliant,
  stdlib-only `main.py` with `agent(obs)`).
- An **experiment** folder as a free-form dev sandbox (any libraries, online
  research allowed — different environment from Kaggle).
- Explicitly **no automated sync** between the two: `submit/main.py` is a
  hand-curated port of experiment ideas, not a copy.
- A validation script that gates the submit artifact (does NOT auto-submit; the
  user runs `kaggle competitions submit` themselves).

## Constraints (from competition rules, documented in README)

- Submission: `main.py` at archive root, `agent(obs)` -> action dict, offline
  (no network), only stdlib-safe imports, <100 MiB, 1.6 vCPU.
- 5 submissions/day limit.
- User has joined the competition but has NOT installed the Kaggle CLI — README
  must cover CLI install + token setup.

## Target Layout

```
kaggle-Kaggriculture/
├── README.md                    # updated: layout, CLI setup, validate-then-submit workflow
├── requirements.txt
├── submit/                      # Kaggle-only artifact (hand-curated, offline, stdlib-only)
│   └── main.py                  # agent(obs) -> action; validated before each submit
├── experiment/                  # dev sandbox (any tech; online research OK)
│   ├── main.py                  # current working agent (moved from src/experiment/)
│   ├── run_match.py             # local harness
│   ├── analyze_replay.py
│   ├── replays/                 # gitignored
│   └── results/                 # gitignored
├── src/sample-code/             # reference notebooks (unchanged)
└── scripts/
    └── validate_submit.py       # gates submit/main.py
```

## Components

### `submit/main.py`
- Hand-curated, self-contained agent (starts as a copy of the current
  `experiment/main.py` since it already meets constraints).
- Only `import random` (stdlib). No file/network I/O.
- Tested locally via `run_match.py` before shipping.

### `scripts/validate_submit.py`
AST-based static gate, no kaggle dependency. Checks:
1. Only stdlib imports allowed (allowlist: `random`; error on anything else).
2. `agent(obs)` callable exists.
3. No network/file I/O builtins (`open`, `socket`, `requests`, `urllib`,
   `http`, `subprocess`, `os.system`, `eval`/`exec` on untrusted input).
4. File size < 100 MiB.
5. Optional `--match` flag: runs a quick local game vs `starter` via
   `kaggle-environments` to smoke-test the artifact.
Exit code 0 = safe to submit, 1 = blocked (prints reasons).

### README updates
- New folder layout documentation.
- Kaggle CLI install + token setup (user joined, CLI not installed).
- Workflow: edit/experiment in `experiment/` -> port ideas into `submit/main.py`
  -> `python scripts/validate_submit.py submit/main.py --match` -> `kaggle
  competitions submit kaggriculture -f submit/main.py -m "..."`.
- 5 subs/day reminder.

### .gitignore
- Add `experiment/results/` (keep existing `replays/`).

## Non-Goals
- No auto-sync/copy between experiment and submit.
- No auto-submit in the validation script.
- No changes to `src/sample-code/` notebooks.