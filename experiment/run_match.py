#!/usr/bin/env python3
"""
Local test harness for Kaggriculture.
Usage:
  /tmp/kaggri_venv/bin/python run_match.py --episodes 5 --seed 0
  /tmp/kaggri_venv/bin/python run_match.py --vs starter --seed 42 --render
"""
import argparse
import json
from kaggle_environments import make

def load_agent(spec):
    """Return an agent callable for: 'name' (starter/random/pass), 'path.py', or 'path.ipynb'."""
    if not isinstance(spec, str):
        return spec
    if spec.endswith(".ipynb"):
        import ast as _ast
        nb = json.load(open(spec))
        parts = []
        for cell in nb.get("cells", []):
            if cell.get("cell_type") != "code":
                continue
            if "agent" in cell.get("metadata", {}).get("tags", []):
                parts.append("".join(cell.get("source", [])))
        ns = {}
        exec(compile("\n".join(parts), spec, "exec"), ns)
        return ns["agent"]
    return spec

def run_one(agent1="main.py", agent2="starter", seed=None, episode_steps=720, debug=False):
    cfg = {"episodeSteps": episode_steps}
    if seed is not None:
        cfg["seed"] = seed
    env = make("kaggriculture", configuration=cfg, debug=debug)
    env.run([load_agent(agent1), load_agent(agent2)])
    # rewards are final money
    final = env.steps[-1]
    r0 = final[0].reward
    r1 = final[1].reward
    info = {
        "seed": seed,
        "agent1": agent1,
        "agent2": agent2,
        "reward_0": r0,
        "reward_1": r1,
        "winner": 0 if r0 > r1 else 1 if r1 > r0 else -1,
    }
    return env, info

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent1", default="agent_dev.ipynb", help="path to .py/.ipynb, or name (starter|random|pass)")
    ap.add_argument("--vs", default="starter", help="second agent: starter|random|pass|path")
    ap.add_argument("--episodes", type=int, default=5)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--episode-steps", type=int, default=720)
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--debug", action="store_true")
    ap.add_argument("--output", default=None)
    args = ap.parse_args()

    wins = 0
    losses = 0
    ties = 0
    total0 = 0
    total1 = 0
    infos = []
    for i in range(args.episodes):
        seed = args.seed + i if args.seed is not None else None
        env, info = run_one(args.agent1, args.vs, seed=seed, episode_steps=args.episode_steps, debug=args.debug)
        infos.append(info)
        total0 += info["reward_0"]
        total1 += info["reward_1"]
        if info["winner"] == 0:
            wins += 1
        elif info["winner"] == 1:
            losses += 1
        else:
            ties += 1
        print(f"Episode {i} seed={seed}: {args.agent1} ${info['reward_0']:.0f} vs {args.vs} ${info['reward_1']:.0f} -> {'WIN' if info['winner']==0 else 'LOSS' if info['winner']==1 else 'TIE'}")
        if args.render and i == 0:
            print(env.render(mode="ansi"))
        if args.render:
            # save html if available
            try:
                html = env.render(mode="html")
                with open(f"replay_{i}.html", "w") as f:
                    f.write(html)
            except:
                pass
        if args.output:
            with open(args.output, "w") as f:
                json.dump(infos, f, indent=2)

    print(f"\n=== Summary {args.episodes} games vs {args.vs} (seed {args.seed}) ===")
    print(f"W-L-T: {wins}-{losses}-{ties}  winrate {wins/max(1,args.episodes):.2%}")
    print(f"Avg money: us ${total0/args.episodes:.0f} vs them ${total1/args.episodes:.0f}  diff {total0/args.episodes - total1/args.episodes:+.0f}")
    if args.episodes >1:
        print(f"Total: us ${total0:.0f} vs them ${total1:.0f}")

if __name__ == "__main__":
    main()
