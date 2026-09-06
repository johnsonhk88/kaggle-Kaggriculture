#!/usr/bin/env python3
"""Quick market/shed trace for debugging price collapse."""
import json
from kaggle_environments import make

def trace(agent="main.py", seed=0):
    env = make("kaggriculture", configuration={"episodeSteps": 720, "seed": seed}, debug=True)
    env.run([agent, "starter"])
    # iterate steps
    for idx, step in enumerate(env.steps):
        obs = step[0].observation
        if obs["day"] != env.steps[idx-1][0].observation["day"] if idx>0 else True:
            # daily print
            farm = obs["farms"][obs["player"]]
            priv = obs["private"]
            market = obs["market"]
            print(f"Day {obs['day']:2d} step {idx:3d} money ${farm['money']:.0f} shed {dict(list(priv['shed'].items())[:5])} seeds {priv['seeds']} prices W{market['prices']['WHEAT']} C{market['prices']['CARROT']} M{market['prices']['MELON']} E{market['prices']['EGG']}")

if __name__ == "__main__":
    trace()
