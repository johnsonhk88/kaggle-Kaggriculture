# Kaggriculture — Submit/Experiment Folder Separation

**Date:** 2026-09-06
**Status:** Approved by user ("go"); revised 2026-09-07 to notebook-first format

## Context

The repo currently mixes submission code and experiment code in `src/experiment/`.
The user wants:

- A **submit** folder containing only the curated Kaggle artifact (offline-compliant,
  stdlib-only `main.py` with `agent(obs)`).
- An **experiment** folder as a free-form dev sandbox (any libraries, online
  research allowed — different environment from Kaggle).
- Explicitly **no automated sync** between the two: `submit/` is a
  hand-curated port of experiment ideas, not a copy.
- A validation script that gates the submit artifact (does NOT auto-submit; the
  user runs `kaggle competitions submit` themselves).

## Revision: notebook-first (2026-09-07)

Community convention (bovard's getting-started notebook, top-team packager in
`src/sample-code/`) is notebook-driven: agent code lives in notebook cells, and
the final cell packages `submission.tar.gz` with `main.py` at root.

- `submit/` is a **self-contained notebook** that runs on kaggle.com
  (internet-enabled): pip install cell -> agent cells -> smoke test -> packager
  cell that rebuilds `main.py` from the agent cells (via `inspect.getsource`,
  no duplication) and writes `submission.tar.gz` (round-trip verified).
- `experiment/` is a **local notebook** with the agent split into cells plus
  test/replay cells; `run_match.py`/`analyze_replay.py` remain for batch runs
  (`run_match.py` loads `.ipynb` agents by exec'ing cells tagged `agent`).
- The `agent` cell tag is the machine-readable contract: `scripts/validate_submit.py`
  and `run_match.py` both extract tagged cells.
- `main.py` files removed from both folders; the notebooks are the source of truth.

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
├── submit/                      # Kaggle notebook (runs on kaggle.com)
│   └── kaggriculture-agent.ipynb  # agent cells (tagged "agent") + test + packager
├── experiment/                  # dev sandbox (any tech; online research OK)
│   ├── agent_dev.ipynb            # agent in cells + tests (tagged "agent")
│   ├── run_match.py               # local batch harness (accepts .py/.ipynb)
│   ├── analyze_replay.py
│   ├── replays/                   # gitignored
│   └── results/                   # gitignored
├── src/sample-code/             # reference notebooks (unchanged)
└── scripts/
    └── validate_submit.py       # gates .py / .ipynb / .tar.gz
```

## Components

### `submit/kaggriculture-agent.ipynb`
- Runs on Kaggle (internet enabled; `%pip install -U kaggle-environments` first).
- Cells tagged `agent`: constants + helpers, then `agent(obs)` — the same curated
  code as the old `submit/main.py`.
- Smoke-test cell (vs starter/random) and packager cell: rebuilds `main.py` from
  the tagged cells via `inspect.getsource` (single source of truth, no embedded
  duplicate), writes `submission.tar.gz` (mode 0644, deterministic mtime),
  verifies round-trip + SHA-256.

### `experiment/agent_dev.ipynb`
- Local notebook: constants/helpers cell, `agent(obs)` cell, 10-game test vs
  starter with W-L-T summary, replay dump cell. Both agent cells tagged `agent`.

### `scripts/validate_submit.py`
AST-based static gate, no kaggle dependency. Accepts `.py`, `.ipynb` (validates
cells tagged `agent`), and `.tar.gz` (validates `main.py` inside). Checks:
1. Only stdlib imports allowed (allowlist: `random`; error on anything else).
2. `agent(obs)` callable exists.
3. No network/file I/O builtins (`open`, `socket`, `requests`, `urllib`,
   `http`, `subprocess`, `os.system`, `eval`/`exec` on untrusted input).
4. File size < 100 MiB.
5. Optional `--match` flag: exec's the extracted source and runs a quick local
   game vs `starter` via `kaggle-environments` to smoke-test the artifact.
Exit code 0 = safe to submit, 1 = blocked (prints reasons).

### README updates
- New folder layout documentation (notebook-first).
- Kaggle CLI install + token setup (user joined, CLI not installed).
- Workflow: develop in `experiment/agent_dev.ipynb` -> port ideas into
  `submit/kaggriculture-agent.ipynb` -> validate locally -> run notebook on
  Kaggle -> download `submission.tar.gz` -> `kaggle competitions submit`.
- 5 subs/day reminder.

### .gitignore
- Add `experiment/results/`, `.ipynb_checkpoints/` (keep existing `replays/`).

## Non-Goals
- No auto-sync/copy between experiment and submit.
- No auto-submit in the validation script.
- No changes to `src/sample-code/` notebooks.