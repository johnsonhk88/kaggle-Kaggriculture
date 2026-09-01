"""
Kaggriculture agent - heuristic farm manager
Beats starter by: multi-tile farming, hired hands, land expansion,
drip selling, weed/fertilize handling, and wheat/carrot/melon rotation.

Submission entry: agent(obs) -> {"farmer": [...], "hands": [...], "market": [...]}
No external deps, no I/O, <1.6 vCPU.
"""
import random

CROPS = {
    "WHEAT": {"seed": 10, "first": 2, "max": 4, "ongoing": False, "max_yield": 6},
    "CARROT": {"seed": 20, "first": 2, "max": 3, "ongoing": False, "max_yield": 4},
    "TOMATO": {"seed": 50, "first": 8, "max": 11, "ongoing": True, "interval": 1, "max_yield": 4},
    "STRAWBERRY": {"seed": 100, "first": 10, "max": 16, "ongoing": True, "interval": 2, "max_yield": 4},
    "MELON": {"seed": 80, "first": 10, "max": 10, "ongoing": False, "max_yield": 6},
}
ANIMALS = {
    "GOOSE": {"cost": 300, "structure": "COOP", "product": "EGG"},
    "COW": {"cost": 400, "structure": "PASTURE", "product": "MILK"},
    "SHEEP": {"cost": 500, "structure": "PASTURE", "product": "WOOL"},
}
PRODUCTS = ["WHEAT", "CARROT", "TOMATO", "STRAWBERRY", "MELON", "EGG", "MILK", "WOOL", "FERTILIZER"]
BASE_PRICE = {"WHEAT": 25, "CARROT": 35, "TOMATO": 60, "STRAWBERRY": 120, "MELON": 250, "EGG": 50, "MILK": 160, "WOOL": 200, "FERTILIZER": 100}

def _shed_tiles(board_size=10):
    half = board_size // 2
    return [(half-1, half-1), (half, half-1), (half-1, half), (half, half)]

def _is_shed_adjacent(pos, board_size=10):
    return tuple(pos) in _shed_tiles(board_size)

def _move_towards(src, dst, board_size=10):
    sx, sy = src
    dx, dy = dst
    if sx < dx:
        return "EAST"
    if sx > dx:
        return "WEST"
    if sy < dy:
        return "SOUTH"
    if sy > dy:
        return "NORTH"
    return "PASS"

def _quadrant(x, y, board_size=10):
    half = board_size // 2
    return ("N" if y < half else "S") + ("W" if x < half else "E")

def _choose_crop(day, money, seeds, remaining_override=None):
    remaining = remaining_override if remaining_override is not None else (30 - day)
    candidates = []
    # Order by paper profit/day but allow filtering by remaining time
    if remaining >= 10 and money >= 80:
        candidates.append("MELON")
    if remaining >= 3 and money >= 20:
        candidates.append("CARROT")
    if remaining >= 2 and money >= 10:
        candidates.append("WHEAT")
    if remaining >= 11 and money >= 50 and remaining <= 15:
        candidates.append("TOMATO")
    if not candidates:
        if money >= 10:
            candidates.append("WHEAT")
        else:
            return None
    for c in candidates:
        if seeds.get(c, 0) == 0:
            return c
    return candidates[0]

def agent(obs):
    player = obs.get("player", 0)
    farms = obs.get("farms", [])
    if not farms or player >= len(farms):
        return {"farmer": ["PASS"], "hands": [], "market": []}
    farm = farms[player]
    private = obs.get("private", {}) or {}
    market = obs.get("market", {}) or {}
    day = obs.get("day", 0)
    hour = obs.get("hour", 0)

    board_size = len(farm["tiles"]) if farm.get("tiles") else 10
    tiles = farm["tiles"]
    money = farm["money"]
    shed = private.get("shed", {}) or {}
    seeds = private.get("seeds", {}) or {}
    inventories = private.get("inventories", [{}]) or [{}]
    farmer_pos = tuple(farm["farmer"])
    hands_pos = [tuple(p) for p in farm.get("hands", [])]
    hires_today = farm.get("hires_today", 0)

    # ---------- MARKET LOGIC ----------
    market_orders = []

    # Hire logic: Fibonacci cost 1,1,2,3,5,8... cheap early, hire up to 4 hands per day
    # Hire early each day if we have work and money
    def hire_cost(n):
        a, b = 1, 1
        for _ in range(n):
            a, b = b, a + b
        return a

    # Count empty vs planted to decide if we need labor
    empty_count = 0
    planted_count = 0
    weed_count = 0
    for y in range(board_size):
        for x in range(board_size):
            t = tiles[y][x]
            if t is None:
                if farm["unlocked_quadrants"] and _quadrant(x, y, board_size) in farm["unlocked_quadrants"]:
                    empty_count += 1
                elif t is None:
                    # unlocked tiles counted; locked are "LOCKED" string
                    pass
            elif isinstance(t, dict) and t.get("kind") == "PLANT":
                planted_count += 1
            elif isinstance(t, dict) and t.get("kind") == "WEED":
                weed_count += 1

    # Simple heuristic: need ~1 hand per 10 planted tiles
    desired_hands = min(5, max(0, (planted_count // 8) + (1 if empty_count > 5 else 0)))
    # Early game always want 2 hands
    if day < 15 and planted_count >= 8:
        desired_hands = max(desired_hands, 2)
    if day >= 15 and planted_count >= 15:
        desired_hands = max(desired_hands, 3)

    next_cost = hire_cost(hires_today)
    # Keep cash buffer: don't hire if we'd go below 50
    while len(hands_pos) < desired_hands and money - next_cost >= 50 and hires_today < 7:
        market_orders.append(["HIRE"])
        money -= next_cost
        hires_today += 1
        next_cost = hire_cost(hires_today)
        # simulate: we would get a hand but don't know pos yet
        hands_pos.append(None)

    # Land expansion: buy when we have spare cash and have filled current land >60%
    unlocked = set(farm.get("unlocked_quadrants", ["NW"]))
    # compute fill ratio of unlocked area
    unlocked_tiles = 0
    filled = 0
    for y in range(board_size):
        for x in range(board_size):
            if tiles[y][x] == "LOCKED":
                continue
            unlocked_tiles += 1
            if tiles[y][x] is not None:
                filled += 1
    fill_ratio = filled / max(1, unlocked_tiles)
    land_prices = {"NE": 1000, "SW": 2000, "SE": 4000}
    land_order = ["NE", "SW", "SE"]
    for q in land_order:
        if q not in unlocked:
            price = land_prices[q]
            # thresholds: need fill_ratio >0.5 and money > price + buffer
            buffer = 500 if q == "NE" else 800 if q == "SW" else 1000
            if fill_ratio > 0.55 and money >= price + buffer and day < 26:
                market_orders.append(["BUY_LAND"])
                money -= price
                unlocked.add(q)
            break  # only one per turn due to order

    # Seed buying: keep buffer of 3-5 seeds of chosen crop
    remaining = 30 - day
    # Determine best crop for current phase
    best_crop = _choose_crop(day, farm["money"], seeds, remaining)
    if best_crop:
        # want at least 5 seeds if we have empty tiles
        have = seeds.get(best_crop, 0)
        want = min(8, max(3, empty_count // 2))
        need = max(0, want - have)
        # also consider money
        affordable = int(farm["money"] // CROPS[best_crop]["seed"])
        need = min(need, affordable, 5)  # cap per turn due to market order limit
        if need > 0:
            market_orders.append(["BUY_SEED", best_crop, need])
        # secondary crop: if we have only one type and empty many, add wheat as filler
        if empty_count > 12 and best_crop != "WHEAT" and seeds.get("WHEAT", 0) < 3 and farm["money"] >= 30:
            market_orders.append(["BUY_SEED", "WHEAT", min(3, int((farm["money"] - CROPS[best_crop]["seed"]*need)//10))])

    # Animal buying: very conservative - only after day 12 if we have stable wheat and money
    # Count existing animals
    animal_count = 0
    coop_empty = 0
    pasture_empty = 0
    for y in range(board_size):
        for x in range(board_size):
            t = tiles[y][x]
            if isinstance(t, dict) and "animal" in t:
                animal_count += 1
            elif isinstance(t, dict) and t.get("kind") == "COOP" and "animal" not in t:
                coop_empty += 1
            elif isinstance(t, dict) and t.get("kind") == "PASTURE" and "animal" not in t:
                pasture_empty += 1
    # Buy goose for fertilizer loop if we have shed wheat or money and not many animals
    if day >= 8 and day <= 22 and animal_count < 4 and farm["money"] > 800:
        # need a coop; if no empty coop we will build later, but need animal in shed
        goose_in_shed = shed.get("GOOSE", 0)
        if goose_in_shed == 0 and farm["money"] >= 300 and sum(shed.values()) < 95:
            # only buy 1 per turn
            market_orders.append(["BUY_ANIMAL", "GOOSE", 1])

    # Fertilizer buying: rarely needed if we have geese, but cheap insurance for wheat bonus
    # Only buy if we have no fertilizer and have wheat plants in bonus window
    has_fertilizer_in_shed = shed.get("FERTILIZER", 0) > 0 or any(inv.get("FERTILIZER", 0) > 0 for inv in inventories)
    if not has_fertilizer_in_shed and day >= 2:
        # check if any plant is in bonus window and not fertilized
        need_fert = False
        for y in range(board_size):
            for x in range(board_size):
                t = tiles[y][x]
                if isinstance(t, dict) and t.get("kind") == "PLANT":
                    crop = t["crop"]
                    cd = CROPS[crop]
                    if not cd["ongoing"]:
                        age = day - t["planted_day"]
                        ws = (cd["max"] + 1)//2
                        if ws <= age <= cd["max"] and t.get("fertilized_until_day", -1) < day:
                            need_fert = True
                            break
            if need_fert:
                break
        if need_fert and farm["money"] > 200 and sum(shed.values()) < 95:
            # don't overdo, price linear 100 base
            market_orders.append(["BUY_PRODUCT", "FERTILIZER", 1])

    # Selling: drip to avoid floor. Sell all low-value quickly, premium in small batches
    # Keep some wheat for feeding if we have animals
    reserve_wheat = animal_count * 3  # 1 per animal per day * 3 days buffer
    # Strategy: if town has many shops, price may be high (scarcity), sell more; if we just sold a lot, price low, hold.
    # We have market prices available
    prices = market.get("prices", {}) or {}
    for prod in PRODUCTS:
        cnt = shed.get(prod, 0)
        if cnt <= 0:
            continue
        if prod == "WHEAT":
            cnt = max(0, cnt - reserve_wheat)
            if cnt <= 0:
                continue
        # decide sell amount based on price vs base
        base = BASE_PRICE.get(prod, 50)
        cur_price = prices.get(prod, base)
        if cur_price <= 1:
            continue  # floor, hold
        if prod in ("MELON", "STRAWBERRY", "MILK", "WOOL"):
            # premium: crash hard, drip 5 per turn max if price moderate
            if cur_price < base * 0.6:
                # hold, wait for town to drain
                continue
            sell_n = min(cnt, 5)
        elif prod in ("CARROT", "TOMATO", "EGG"):
            if cur_price < base * 0.5:
                sell_n = min(cnt, 3)
            else:
                sell_n = min(cnt, 10)
        else:  # wheat, fertilizer
            sell_n = min(cnt, 10)
        # endgame: on last 2 days, dump everything regardless
        if day >= 28:
            sell_n = cnt
        if sell_n > 0:
            # cap total orders to 10 per turn
            if len(market_orders) >= 10:
                break
            market_orders.append(["SELL", prod, sell_n])

    # Cap at 10 orders (spec)
    market_orders = market_orders[:10]

    # ---------- FIELD LOGIC ----------
    # Build task lists
    # For each tile, compute priority
    tasks = []  # (priority, y, x, action_needed)
    # priority lower = higher urgent: 0 harvest, 1 feed/care/collect, 2 water, 3 dig, 4 plant, 5 fertilize, 6 build, 7 move to shed
    for y in range(board_size):
        for x in range(board_size):
            t = tiles[y][x]
            if t == "LOCKED":
                continue
            if t is None:
                # empty: plant if we have seeds
                if best_crop and seeds.get(best_crop, 0) > 0:
                    tasks.append((4, y, x))
                elif any(seeds.get(c, 0) > 0 for c in CROPS):
                    tasks.append((4, y, x))
            elif isinstance(t, dict):
                kind = t.get("kind")
                if kind == "WEED":
                    tasks.append((3, y, x))
                elif kind == "PLANT":
                    # check harvestable
                    cd = CROPS[t["crop"]]
                    age = day - t["planted_day"]
                    # Ongoing: check yield_units >0 and age >= first
                    # One-time: yield_units >0 and age >= first
                    if t.get("yield_units", 0) > 0 and age >= cd["first"]:
                        # also check if decay imminent: max_lifespan_step
                        tasks.append((0, y, x))
                    elif not t.get("watered_today", False):
                        tasks.append((2, y, x))
                    # fertilize opportunity: during bonus window, not yet fertilized, and we have fert
                    elif t.get("fertilized_until_day", -1) < day:
                        cd = CROPS[t["crop"]]
                        if not cd["ongoing"]:
                            age = day - t["planted_day"]
                            ws = (cd["max"] + 1)//2
                            if ws <= age <= cd["max"]:
                                # need fertilizer in inventory
                                has_fert = any(inv.get("FERTILIZER", 0) > 0 for inv in inventories) or shed.get("FERTILIZER", 0) > 0
                                if has_fert:
                                    tasks.append((5, y, x))
                elif kind in ("COOP", "PASTURE"):
                    if "animal" in t:
                        # animal duties priority high
                        if t.get("fertilizer_available"):
                            tasks.append((1, y, x))
                        elif not t.get("fed_today"):
                            tasks.append((1, y, x))
                        elif t.get("yield_units", 0) > 0:
                            # harvest animal product
                            tasks.append((0, y, x))
                        elif not t.get("cared_today"):
                            tasks.append((1, y, x))
                    else:
                        # empty structure: can place animal if we have one in inventory or shed
                        # will handle via PICKUP/PLACE flow, but task to go there
                        has_animal = any(inv.get("GOOSE",0)>0 or inv.get("COW",0)>0 or inv.get("SHEEP",0)>0 for inv in inventories) or shed.get("GOOSE",0)>0 or shed.get("COW",0)>0 or shed.get("SHEEP",0)>0
                        if has_animal:
                            tasks.append((1, y, x))

    # Also need to build coop/pasture if we plan animals and have empty tiles
    if animal_count < 4 and day < 22 and farm["money"] > 600:
        # want to build if no empty structures
        if coop_empty + pasture_empty == 0 and empty_count > 2:
            # find empty tile nearest to shed to build
            tasks.append((6, -1, -1))  # special build task

    # Helper to find nearest task for a position
    def nearest_task(pos, task_list):
        if not task_list:
            return None
        best = None
        best_dist = 1e9
        for (prio, y, x) in task_list:
            if y == -1 and x == -1:
                # build task: find empty tile nearest to pos
                for yy in range(board_size):
                    for xx in range(board_size):
                        if tiles[yy][xx] is None:
                            d = abs(xx - pos[0]) + abs(yy - pos[1])
                            if d < best_dist:
                                best_dist = d
                                best = (xx, yy, 6)
                continue
            d = abs(x - pos[0]) + abs(y - pos[1])
            # weight by priority
            w = d + prio * 2
            if w < best_dist:
                best_dist = w
                best = (x, y, prio)
        if best is None:
            return None
        return best

    def decide_for_unit(pos, inv, idx):
        if pos is None:
            return ["PASS"]
        x, y = pos
        tile = tiles[y][x] if 0 <= y < board_size and 0 <= x < board_size else None

        # Inventory full? go drop at shed
        inv_total = sum(inv.values())
        shed_tiles = _shed_tiles(board_size)
        # shed capacity 100, but inventory can carry unlimited until end-of-day; still drop to free
        if inv_total >= 8 and not _is_shed_adjacent(pos, board_size):
            # move to nearest shed tile
            nearest = min(shed_tiles, key=lambda p: abs(p[0]-x)+abs(p[1]-y))
            return [_move_towards(pos, nearest, board_size)]
        if inv_total > 0 and _is_shed_adjacent(pos, board_size):
            # If adjacent, DROP entire inventory
            # Use DROP (preferred) - moves all to shed, respects cap
            return ["DROP"]
        if tile == "LOCKED":
            # move out of locked towards NW
            target = (board_size//4, board_size//4)  # centre of NW
            return [_move_towards(pos, target, board_size)]

        # Immediate tile actions
        if isinstance(tile, dict):
            kind = tile.get("kind")
            if kind == "WEED":
                return ["DIG"]
            if kind == "PLANT":
                cd = CROPS[tile["crop"]]
                age = day - tile["planted_day"]
                if tile.get("yield_units", 0) > 0 and age >= cd["first"]:
                    return ["HARVEST"]
                if not tile.get("watered_today", False):
                    return ["WATER"]
                if tile.get("fertilized_until_day", -1) < day and inv.get("FERTILIZER", 0) > 0:
                    # only fertilize in bonus window for one-time
                    if not cd["ongoing"]:
                        ws = (cd["max"] + 1)//2
                        if ws <= age <= cd["max"]:
                            return ["FERTILIZE"]
                    else:
                        # ongoing: fertilize if we expect production soon
                        if age >= cd["first"] -1:
                            return ["FERTILIZE"]
            elif kind in ("COOP", "PASTURE"):
                if "animal" in tile:
                    if tile.get("fertilizer_available"):
                        return ["COLLECT_FERTILIZER"]
                    if not tile.get("fed_today", False):
                        if inv.get("WHEAT", 0) > 0:
                            return ["FEED"]
                        else:
                            # need wheat: go to shed to pick up
                            if _is_shed_adjacent(pos, board_size):
                                if shed.get("WHEAT", 0) > 0:
                                    return ["PICKUP", "WHEAT", 1]
                                else:
                                    # no wheat, fallback
                                    return ["PASS"]
                            else:
                                nearest = min(_shed_tiles(board_size), key=lambda p: abs(p[0]-x)+abs(p[1]-y))
                                return [_move_towards(pos, nearest, board_size)]
                    if tile.get("yield_units", 0) > 0:
                        return ["HARVEST"]
                    if not tile.get("cared_today", False):
                        return ["CARE"]
                else:
                    # empty coop/pasture: place animal if we have one
                    for anim in ["GOOSE", "COW", "SHEEP"]:
                        if inv.get(anim, 0) > 0:
                            return ["PLACE", anim, 1]
                    # try to fetch from shed
                    if _is_shed_adjacent(pos, board_size):
                        for anim in ["GOOSE", "COW", "SHEEP"]:
                            if shed.get(anim, 0) > 0:
                                return ["PICKUP", anim, 1]
                        return ["PASS"]
                    # if we have animal in shed, go to this tile after pickup? but we are on empty structure
                    # if no animal, move away
            # BUILD actions if empty tile and tile is None handled below
        else:
            # tile is None (empty unlocked)
            if tile is None:
                # try to plant
                # choose best available seed
                plant_candidates = [c for c in CROPS if seeds.get(c, 0) > 0]
                if not plant_candidates and best_crop and seeds.get(best_crop, 0) > 0:
                    plant_candidates = [best_crop]
                if plant_candidates:
                    # pick highest profit remaining
                    for cand in ["MELON", "CARROT", "WHEAT", "TOMATO", "STRAWBERRY"]:
                        if cand in plant_candidates:
                            return ["PLANT", cand]
                    return ["PLANT", plant_candidates[0]]
                # no seeds: if we are farmer, try to pickup? seeds not in shed, so just wait
                # maybe build structure for animals if we have animals waiting
                if any(inv.get(a,0)>0 for a in ANIMALS) or any(shed.get(a,0)>0 for a in ANIMALS):
                    # decide structure type based on animal we have
                    if inv.get("GOOSE",0)>0 or shed.get("GOOSE",0)>0:
                        return ["BUILD_COOP"]
                    else:
                        return ["BUILD_PASTURE"]

        # If no immediate action, move towards nearest task
        # Filter tasks not already at our pos
        if not tasks:
            # no tasks, maybe patrol to empty area or go to shed to idle
            if inv_total == 0 and _is_shed_adjacent(pos, board_size):
                return ["PASS"]
            # move towards centre of farm that is unlocked
            target = (board_size//4, board_size//4)
            if pos == target:
                return ["PASS"]
            return [_move_towards(pos, target, board_size)]

        # Find nearest task excluding current tile if we already handled it
        nearest = nearest_task(pos, [(p, y, x) for (p, y, x) in tasks])
        if nearest is None:
            return ["PASS"]
        tx, ty, prio = nearest
        if (tx, ty) == pos:
            # we are on task tile but no immediate action triggered -> maybe dig plant in wrong state?
            # fallback
            return ["PASS"]
        return [_move_towards(pos, (tx, ty), board_size)]

    # Prepare inventories snapshots (mutable view)
    # Need to ensure inventories list length matches farmer+hands
    # private["inventories"] may be shorter than hands+1
    while len(inventories) < 1 + len(hands_pos):
        inventories.append({})
    farmer_inv = inventories[0] if len(inventories) > 0 else {}
    hand_invs = inventories[1:] if len(inventories) > 1 else []

    # Ensure hand_invs length matches hands_pos (after hires we appended None)
    # Filter None positions for decision but still need inv
    farmer_action = decide_for_unit(farmer_pos, farmer_inv, 0)
    # For hands: if pos is None (newly hired this turn), they don't act this turn (they spawn next day)
    # Actually hired hands appear immediately? In spec they appear adjacent same day, but we simulated hires_today, still they exist.
    # The None we appended for simulation shouldn't act; real hands list is shorter.
    real_hands_count = len(farm.get("hands", []))
    hands_actions = []
    for i in range(real_hands_count):
        pos = hands_pos[i] if i < len(hands_pos) else None
        inv = hand_invs[i] if i < len(hand_invs) else {}
        # Need to pass current tile info: actual pos from farm
        actual_pos = tuple(farm["hands"][i])
        hands_actions.append(decide_for_unit(actual_pos, inv, i+1))

    # Special handling: if we have fertilizer in shed and farmer is adjacent, pickup for use
    # Instead of relying on move logic, we handle PICKUP in decide loop when fed failed or fertilize needed
    # Also ensure we pickup fertilizer if we need it and are at shed
    # This is already partially handled

    # If farmer is at shed and we need fertilizer for plants, pickup
    # Lightweight: if no fertilizer in inventories but we have in shed and we have plants needing fert, pickup 1
    need_fert = False
    for y in range(board_size):
        for x in range(board_size):
            t = tiles[y][x]
            if isinstance(t, dict) and t.get("kind") == "PLANT" and t.get("fertilized_until_day", -1) < day:
                cd = CROPS[t["crop"]]
                if not cd["ongoing"]:
                    age = day - t["planted_day"]
                    ws = (cd["max"] + 1)//2
                    if ws <= age <= cd["max"] and not t.get("watered_today", False) is False:
                        need_fert = True
    if need_fert and farmer_inv.get("FERTILIZER", 0) == 0 and shed.get("FERTILIZER", 0) > 0 and _is_shed_adjacent(farmer_pos, board_size):
        # override farmer action to pickup fertilizer instead of other move
        # only if farmer not already doing critical harvest/water on same tile
        tile = tiles[farmer_pos[1]][farmer_pos[0]]
        if not (isinstance(tile, dict) and tile.get("kind") == "PLANT" and (tile.get("yield_units",0)>0 or not tile.get("watered_today", True))):
            farmer_action = ["PICKUP", "FERTILIZER", 1]

    # Also handle wheat pickup for animals if needed: if any animal needs feed and farmer has no wheat but shed has, pickup
    need_wheat = any(isinstance(tiles[y][x], dict) and "animal" in tiles[y][x] and not tiles[y][x].get("fed_today", False) for y in range(board_size) for x in range(board_size) if tiles[y][x] != "LOCKED")
    if need_wheat and farmer_inv.get("WHEAT", 0) == 0 and shed.get("WHEAT", 0) > 0 and _is_shed_adjacent(farmer_pos, board_size):
        # similar override
        tile = tiles[farmer_pos[1]][farmer_pos[0]]
        if tile is None or (isinstance(tile, dict) and tile.get("kind") in ("COOP","PASTURE") and "animal" not in tile):
            farmer_action = ["PICKUP", "WHEAT", 3]

    return {"farmer": farmer_action, "hands": hands_actions, "market": market_orders}
