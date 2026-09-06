# Kaggriculture — Heuristic Agent

> Two-player farming sim (720 turns, 30 days) — maximize bank. This repo contains a **competitive heuristic agent** that beats the official `starter` on ~95% of seeds (+3k avg).

## Project Layout

```
submit/kaggriculture-agent.ipynb -> Kaggle notebook (runs on kaggle.com, internet-enabled):
                                    agent cells + smoke test + packs submission.tar.gz
experiment/agent_dev.ipynb        -> local dev notebook: agent in cells + tests vs starter
experiment/                       -> dev sandbox: any libs, online research OK, never submitted
  run_match.py                      local batch harness
  analyze_replay.py                 daily money/price trace
src/sample-code/                 -> reference notebooks (community strategies)
scripts/validate_submit.py       -> gates a submission (.py / .ipynb / .tar.gz) before upload
```

**Notebook-first.** The agent lives in notebook cells. `experiment/` is a free-form
sandbox; `submit/` is the curated, offline-compliant notebook. The two are NOT
synced — port proven ideas from experiment into submit manually.

## How to Use (end-to-end)

### 0. One-time setup

```bash
python3 -m venv /tmp/kaggri_venv
/tmp/kaggri_venv/bin/pip install -U kaggle-environments kaggle nbformat

# Kaggle CLI token (already joined the competition):
# https://www.kaggle.com/settings/api -> Create New Token -> download kaggle.json
mkdir -p ~/.kaggle
mv ~/Downloads/kaggle.json ~/.kaggle/   # or copy it there
chmod 600 ~/.kaggle/kaggle.json
# alternatives: /tmp/kaggri_venv/bin/kaggle auth login  (OAuth flow)
#               export KAGGLE_API_TOKEN=<token from kaggle.json>
/tmp/kaggri_venv/bin/kaggle competitions list -s "kaggriculture"   # verify access
```

### 1. Experiment locally (daily dev)

Open `experiment/agent_dev.ipynb` in **VS Code** (select the venv as the Jupyter
kernel: Command Palette -> "Python: Select Interpreter" -> `/tmp/kaggri_venv/bin/python`).
Run cells top to bottom: constants/helpers -> `agent(obs)` -> 10-game test vs
starter -> replay dump. Edit the agent cells freely and re-run to iterate.

For batch runs instead of the notebook:

```bash
cd experiment
/tmp/kaggri_venv/bin/python run_match.py --agent1 agent_dev.ipynb --episodes 20 --seed 0 --vs starter
/tmp/kaggri_venv/bin/python run_match.py --episodes 5 --seed 0 --vs random   # or --vs pass

# boardSize 10 is default (competition uses it); board 6 sanity test:
/tmp/kaggri_venv/bin/python -c "from kaggle_environments import make; env=make('kaggriculture', configuration={'episodeSteps':720,'boardSize':6,'seed':1}, debug=True); env.run(['agent_dev.ipynb','starter']); print([(i,s.reward) for i,s in enumerate(env.steps[-1])])"
```

### 2. Port to submit + validate locally

When an experiment change wins consistently, copy the edited agent cells into
`submit/kaggriculture-agent.ipynb` (cells tagged `agent`), then gate it:

```bash
/tmp/kaggri_venv/bin/python scripts/validate_submit.py submit/kaggriculture-agent.ipynb --match --episodes 3
```

Exit code 0 = safe to submit. It checks stdlib-only imports, `agent(obs)`, no
network/file I/O, size <100 MiB, and plays real games vs `starter` (`--match`).

### 3. On Kaggle (create once, then re-run)

1. kaggle.com -> **Create** -> **Notebook** (New Notebook) -> name it e.g. `kaggriculture-agent`.
2. Upload the notebook file: **File -> Upload Notebook** -> select
   `submit/kaggriculture-agent.ipynb` (or paste the cell contents into a blank notebook).
3. In the notebook settings (right panel): **Internet: ON** (required for the
   `%pip install -U kaggle-environments` cell). Keep it private.
4. **Run All** — cells install the env, load the agent, smoke-test vs starter,
   and the last cell writes `submission.tar.gz` (contains `main.py` at root).
5. Download `submission.tar.gz` from the notebook's **Output** file list.

### 4. Submit + monitor

```bash
/tmp/kaggri_venv/bin/kaggle competitions submit kaggriculture -f submission.tar.gz -m "heuristic v1"
/tmp/kaggri_venv/bin/kaggle competitions submissions kaggriculture            # status
/tmp/kaggri_venv/bin/kaggle competitions episodes <SUBMISSION_ID> -v          # games played
/tmp/kaggri_venv/bin/kaggle competitions replay <EPISODE_ID> -p ./replays     # watch a game
/tmp/kaggri_venv/bin/kaggle competitions leaderboard kaggriculture -s         # LB rank

# multi-file (if you add helpers to the notebook): tar.gz with main.py at root
/tmp/kaggri_venv/bin/tar -czf submission.tar.gz main.py helper.py
/tmp/kaggri_venv/bin/kaggle competitions submit kaggriculture -f submission.tar.gz -m "multi-file v1"
```

### 5. Daily loop

```
edit experiment/agent_dev.ipynb  ->  test (in-notebook or run_match.py)
  ->  port winning cells into submit/kaggriculture-agent.ipynb
  ->  validate_submit.py --match
  ->  Run All on Kaggle  ->  download submission.tar.gz  ->  submit
```

Watch the **5 submissions/day** limit — only your latest 2 count for the final LB.

Limits: **1.6 vCPU, 100 MiB**, offline (no network), 5 subs/day, latest 2 tracked for final LB. Validation episode auto-runs vs self.

## Results (local, `kaggle-environments 1.32.7`)

| Matchup | Seed | Our | Starter | Result |
|---|---|---|---|---|
| main vs starter | 0 | $7206 | $3747 | WIN |
| main vs starter | 3 | $9281 | $3638 | WIN |
| main vs starter | 9 | $7446 | $3799 | WIN |
| 10-seed avg (0-9) | — | **$6766** | **$3581** | **10-0** 100% |
| 20-seed avg (100-119) | — | **$6881** | **$3607** | 19-1 95% |

*Self vs self avg $3000 vs $2688 (near symmetric, player0 slight market-order edge).*

## Agent Highlights

- **Crops:** WHEAT/CARROT fast turnover + MELON for premium (capped early to avoid cash starvation)
- **Labor:** Fib-cost hiring (1,1,2,3,5…) auto-scales to field size (2-3 hands typical)
- **Land:** Buys NE/SW/SE when fill-ratio >55% and cash buffer $500-1000
- **Market:** Drip-sell (premium 5/turn, staples 10/turn), holds at floor $1, respects `maxMarketOrders 10`; reserve wheat for animals
- **Field:** Priority queue harvest(0) > feed/collect(1) > water(2) > dig(3) > plant(4) > fertilize(5) > build(6); Manhattan navigation; shed(drop) when inventory >=8
- **Animals:** Conservative GOOSEx1 for fertilizer loop after day 8 if $800+
- **Performance:** 0.04 ms/act, 2.3 ms/step, well under 1s `actTimeout`, <26KB

## File Map

```
submit/kaggriculture-agent.ipynb -> Kaggle notebook: agent cells (tagged "agent") + smoke test
                                    + packager -> submission.tar.gz (main.py at root)
experiment/agent_dev.ipynb       -> local dev notebook: agent cells + tests vs starter
experiment/run_match.py          -> local harness: --agent1 .py/.ipynb, --vs, --episodes, --seed
experiment/analyze_replay.py     -> daily money/price trace
scripts/validate_submit.py       -> gate .py / .ipynb / .tar.gz before upload (AST checks + --match)
src/sample-code/                 -> reference notebooks
requirements.txt                 -> kaggle-environments 1.32.7, kaggle 2.2.4
```

## How Agent Works (obs -> action)

Observation (`player, day, hour, farms[2], market{inventory,prices}, town{unlocked_shops}, private{shed,seeds,inventories}`) from `kaggle_environments/envs/kaggriculture/kaggriculture.py:Market mechanics` and `kaggle_environments/envs/kaggriculture/README.md`.

Action `{farmer:[op,...], hands:[[op,...]], market:[[op,...]]}` where farmer/hand ops = `NORTH/SOUTH/EAST/WEST/PASS, PICKUP/PLACE/DROP, PLANT/WATER/HARVEST/FERTILIZE, BUILD_COOP/PASTURE/FEED/COLLECT_FERTILIZER/CARE, DIG`.

See `kaggle_environments/envs/kaggriculture/README.md` for crop table and price function `price(inv)=base +/- amp*f(|inv-I0|)` with shapes `linear/sq/sqrt/log/hinge`.

## Competition Timeline

- **Jul 29 2026** Start
- **Sep 23 2026** Entry/Merger deadline (11:59 PM UTC)
- **Sep 30 2026** Final submission
- **Oct 1-15 2026** Convergence (extra games, LB freezes)

Prizes: **$50k = $5k x10**, CC-BY 4.0 license, tags Simulations / Custom Metric.

## Next Improvements

- Town demand forecasting (shop unlock prediction) for sell timing
- Co-op herd expansion after land bought (currently 1 goose cap)
- Fertilizer routing optimization (currently buy 1 when bonus window)
- Pathing: BFS for weed-blocked tiles vs Manhattan
- Self-play tuning vs stronger opponents (Elo shop)

---
*Built from `kaggle-environments/envs/kaggriculture/AGENTS.md` and live Kaggle pages 2026-08-26.*
