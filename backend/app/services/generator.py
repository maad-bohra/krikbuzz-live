import random

from app.services.scoring import Outcome

# Change these weights to make scores higher or lower.
WEIGHTS = {"0": 34, "1": 34, "2": 8, "3": 1, "4": 11, "6": 5, "W": 5, "wide": 3, "noball": 1}


def next_outcome(rng: random.Random | None = None) -> Outcome:
    rng = rng or random
    key = rng.choices(list(WEIGHTS), weights=list(WEIGHTS.values()))[0]
    if key == "W":
        return Outcome(wicket=True)
    if key == "wide":
        return Outcome(extra_type="wide")
    if key == "noball":
        return Outcome(batter_runs=rng.choice([0, 1, 4]), extra_type="noball")
    return Outcome(batter_runs=int(key))


def commentary(ball: Outcome, batter: str, bowler: str) -> str:
    if ball.wicket:
        text = f"OUT! {batter} has to go."
    elif ball.extra_type == "wide":
        text = "Wide ball, one extra run."
    elif ball.extra_type == "noball":
        text = f"No-ball! {batter} scores {ball.batter_runs} off it."
    else:
        text = {0: "No run.", 4: f"FOUR! {batter} finds the boundary.",
                6: f"SIX! {batter} clears the rope."}.get(ball.batter_runs, f"{ball.batter_runs} run(s).")
    return f"{bowler} to {batter}: {text}"
