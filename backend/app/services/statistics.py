"""Statistics worked out from stored deliveries. Pure functions, no database."""


def compute(deliveries: list[dict]) -> dict[int, dict]:
    by_innings: dict[int, list[dict]] = {}
    for row in deliveries:
        by_innings.setdefault(row["innings"], []).append(row)
    return {number: innings_stats(rows) for number, rows in sorted(by_innings.items())}


def innings_stats(rows: list[dict]) -> dict:
    batters, bowlers, overs, fall = {}, {}, {}, []
    runs = wickets = legal = wides = noballs = dots = boundaries = 0
    for d in rows:
        total = d["batter_runs"] + d["extra_runs"]
        is_legal = d["extra_type"] is None
        runs += total
        legal += is_legal
        wides += d["extra_type"] == "wide"
        noballs += d["extra_type"] == "noball"
        dots += is_legal and total == 0
        boundaries += d["batter_runs"] in (4, 6)

        for name in (d["striker"], d["non_striker"]):
            batters.setdefault(name, {"name": name, "runs": 0, "balls": 0, "fours": 0, "sixes": 0, "out": False})
        bat = batters[d["striker"]]
        bat["runs"] += d["batter_runs"]
        bat["balls"] += d["extra_type"] != "wide"
        bat["fours"] += d["batter_runs"] == 4
        bat["sixes"] += d["batter_runs"] == 6

        bowl = bowlers.setdefault(d["bowler"], {"name": d["bowler"], "legal": 0, "runs": 0,
                                                "wickets": 0, "dots": 0, "extras": 0, "spells": {}})
        spell = bowl["spells"].setdefault(d["over"], [0, 0])  # [legal balls, runs] in this over
        bowl["runs"] += total
        bowl["legal"] += is_legal
        bowl["dots"] += is_legal and total == 0
        bowl["extras"] += not is_legal
        spell[0] += is_legal
        spell[1] += total

        row = overs.setdefault(d["over"], {"over": d["over"] + 1, "runs": 0, "wickets": 0})
        row["runs"] += total
        if d["wicket"]:
            wickets += 1
            bat["out"] = True
            bowl["wickets"] += 1
            row["wickets"] += 1
            fall.append({"wicket": wickets, "score": runs, "player": d["striker"],
                         "over": f"{d['over']}.{d['ball']}"})

    cumulative, per_over = 0, []
    for key in sorted(overs):
        cumulative += overs[key]["runs"]
        per_over.append(overs[key] | {"cumulative": cumulative})
    batting = [b | {"strike_rate": round(b["runs"] * 100 / b["balls"], 1) if b["balls"] else 0.0,
                    "status": "out" if b["out"] else "not out"} for b in batters.values()]
    bowling = [{"name": b["name"], "overs": f"{b['legal'] // 6}.{b['legal'] % 6}",
                "maidens": sum(1 for balls, r in b["spells"].values() if balls == 6 and r == 0),
                "runs": b["runs"], "wickets": b["wickets"], "dots": b["dots"], "extras": b["extras"],
                "economy": round(b["runs"] * 6 / b["legal"], 2) if b["legal"] else 0.0}
               for b in bowlers.values()]
    powerplay = [o for key, o in overs.items() if key < 6]
    top = max(batting, key=lambda b: b["runs"], default=None)
    best = max(bowling, key=lambda b: (b["wickets"], -b["runs"]), default=None)
    return {
        "total": {"runs": runs, "wickets": wickets, "overs": f"{legal // 6}.{legal % 6}"},
        "batting": batting, "bowling": bowling,
        "extras": {"wides": wides, "noballs": noballs, "total": wides + noballs},
        "fall_of_wickets": fall, "runs_per_over": per_over,
        "summary": {
            "boundary_pct": round(boundaries * 100 / legal, 1) if legal else 0.0,
            "dot_pct": round(dots * 100 / legal, 1) if legal else 0.0,
            "powerplay": {"runs": sum(o["runs"] for o in powerplay), "wickets": sum(o["wickets"] for o in powerplay)},
            "highest_scorer": top and {"name": top["name"], "runs": top["runs"]},
            "best_bowler": best and {"name": best["name"], "wickets": best["wickets"], "runs": best["runs"]},
        },
    }
