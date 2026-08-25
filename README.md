# Kaggriculture — Heuristic Agent

> Two-player farming sim (720 turns, 30 days) — maximize bank. This repo contains a **competitive heuristic agent** that beats the official `starter` on ~95% of seeds (+3k avg).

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

## Quick Start

### 1. Environment (use venv, PEP 668)

```bash
python3 -m venv /tmp/kaggri_venv
/tmp/kaggri_venv/bin/pip install -U kaggle-environments kaggle
# verify
/tmp/kaggri_venv/bin/python -c "import kaggle_environments; print(kaggle_environments.__version__)"
/tmp/kaggri_venv/bin/kaggle --version
```

### 2. Test Locally

```bash
# single game vs starter (seed 0)
/tmp/kaggri_venv/bin/python -c "
from kaggle_environments import make
env = make('kaggriculture', configuration={'episodeSteps':720,'seed':0}, debug=True)
env.run(['main.py','starter'])
print([(i,s.reward) for i,s in enumerate(env.steps[-1])])
"

# harness: N episodes
/tmp/kaggri_venv/bin/python run_match.py --episodes 10 --seed 0 --vs starter
/tmp/kaggri_venv/bin/python run_match.py --episodes 5 --seed 0 --vs random
/tmp/kaggri_venv/bin/python run_match.py --episodes 5 --seed 0 --vs pass

# boardSize 10 is default; competition uses it. Board 6 test:
# /tmp/kaggri_venv/bin/python -c "from kaggle_environments import make; env=make('kaggriculture', configuration={'episodeSteps':720,'boardSize':6,'seed':1}, debug=True); env.run(['main.py','starter']); print([(i,s.reward) for i,s in enumerate(env.steps[-1])])"
```

### 3. Kaggle CLI Setup

```bash
/tmp/kaggri_venv/bin/pip install kaggle
# Get API token at https://www.kaggle.com/settings/api -> Generate New Token
mkdir -p ~/.kaggle
nano ~/.kaggle/access_token   # paste token
chmod 600 ~/.kaggle/access_token
# or: /tmp/kaggri_venv/bin/kaggle auth login   (OAuth flow)
# or: export KAGGLE_API_TOKEN=xxxxx

/tmp/kaggri_venv/bin/kaggle competitions list -s "kaggriculture"
# Accept rules on https://www.kaggle.com/competitions/kaggriculture -> Join Competition
/tmp/kaggri_venv/bin/kaggle competitions list --group entered  # verify
```

### 4. Submit

```bash
# Single file (required: main.py at root with agent(obs) -> action dict)
/tmp/kaggri_venv/bin/kaggle competitions submit kaggriculture -f main.py -m "heuristic v1 6.7k avg"

# Multi-file (if you add helpers)
/tmp/kaggri_venv/bin/tar -czf submission.tar.gz main.py helper.py
/tmp/kaggri_venv/bin/kaggle competitions submit kaggriculture -f submission.tar.gz -m "multi-file v1"

# Monitor
/tmp/kaggri_venv/bin/kaggle competitions submissions kaggriculture
/tmp/kaggri_venv/bin/kaggle competitions episodes <SUBMISSION_ID> -v
/tmp/kaggri_venv/bin/kaggle competitions replay <EPISODE_ID> -p ./replays
/tmp/kaggri_venv/bin/kaggle competitions logs <EPISODE_ID> 0 -p ./logs
/tmp/kaggri_venv/bin/kaggle competitions leaderboard kaggriculture -s
```

Limits: **1.6 vCPU, 100 MiB**, offline (no network), 5 subs/day, latest 2 tracked for final LB. Validation episode auto-runs vs self.

## File Map

```
main.py          -> submission entry, heuristic agent (only import random)
run_match.py     -> local harness: --episodes, --vs, --seed, --render
analyze_replay.py-> daily money/price trace
requirements.txt -> kaggle-environments 1.32.7, kaggle 2.2.4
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
