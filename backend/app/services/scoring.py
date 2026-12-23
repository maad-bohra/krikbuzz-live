"""Pure cricket rules: no database, web or randomness."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Outcome:
    batter_runs: int = 0
    extra_type: str | None = None  # "wide" or "noball"
    wicket: bool = False

    @property
    def extra_runs(self) -> int:
        return 1 if self.extra_type else 0


@dataclass
class InningsState:
    overs_limit: int = 20
    target: int | None = None
    runs: int = 0
    wickets: int = 0
    legal_balls: int = 0
    extras: int = 0
    striker: int = 0       # positions in the batting order, 0 to 10
    non_striker: int = 1
    partnership: int = 0
    batters: dict = field(default_factory=dict)
    bowlers: dict = field(default_factory=dict)

    @property
    def bowler(self) -> int:
        """Five bowlers (order positions 6 to 10) take turns, 4 overs each."""
        return 6 + (self.legal_balls // 6) % 5

    @property
    def overs(self) -> str:
        return f"{self.legal_balls // 6}.{self.legal_balls % 6}"

    @property
    def complete(self) -> bool:
        chased = self.target is not None and self.runs >= self.target
        return chased or self.wickets >= 10 or self.legal_balls >= self.overs_limit * 6

    def apply(self, ball: Outcome) -> None:
        if self.complete:
            raise ValueError("Innings is already over")
        if ball.wicket and (ball.extra_type or ball.batter_runs):
            raise ValueError("A wicket must be a legal ball with no runs")
        total = ball.batter_runs + ball.extra_runs
        batter = self.batters.setdefault(self.striker, {"runs": 0, "balls": 0, "out": False})
        bowler = self.bowlers.setdefault(self.bowler, {"runs": 0, "balls": 0, "wickets": 0})
        self.runs += total
        self.extras += ball.extra_runs
        self.partnership += total
        bowler["runs"] += total
        batter["runs"] += ball.batter_runs
        if ball.extra_type != "wide":
            batter["balls"] += 1
        legal = ball.extra_type is None
        if legal:
            self.legal_balls += 1
            # bowler was chosen before this ball was counted
            bowler["balls"] += 1
        if ball.wicket:
            self.wickets += 1
            batter["out"] = True
            bowler["wickets"] += 1
            self.partnership = 0
            if self.wickets < 10:
                self.striker = self.wickets + 1
        elif ball.batter_runs % 2:
            self._swap()
        if legal and self.legal_balls % 6 == 0:
            self._swap()

    def _swap(self) -> None:
        self.striker, self.non_striker = self.non_striker, self.striker
