"""Plan a week of seller visits: which markets on which day, and which shops first.

A shop is worth chance(it exists) x chance(it says yes). Its cost in minutes is one visit, or a quick call and
then a visit only if someone answers, whichever is shorter. A day is filled with the shops that give the most
expected sign-ups per minute, after paying for travel. Closed markets are worth nothing that day.
"""

import os
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations, permutations

import numpy as np
import pandas as pd

from .places import km

LEVELS = 160


def lead_minutes(confidence, has_phone, visit: float, call: float):
    call_first = call + np.asarray(confidence) * visit
    return np.where(np.asarray(has_phone) == 1, np.minimum(visit, call_first), visit)


def call_first_below(visit: float, call: float) -> float:
    """Ring before visiting when the map is less sure than this that the shop exists."""
    return 1 - call / visit


def leads(shops: pd.DataFrame, markets: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    day, chance = cfg["day"], cfg["chance"]
    used = shops["market"].map(markets.set_index("name")["used"]).astype(bool)
    yes = np.where(shops["says_so"], chance["says_so"], np.where(used, chance["used_market"], chance["ordinary"]))
    minutes = lead_minutes(shops["confidence"], shops["has_phone"], day["visit"], day["call"])
    out = shops.assign(yes=yes, minutes=minutes, call_first=(shops["has_phone"] == 1) & (minutes < day["visit"]))
    out["worth"] = out["confidence"] * out["yes"]
    out["rate"] = out["worth"] / out["minutes"]
    return out.sort_values(["rate", "confidence", "name", "lat"], ascending=[False, False, True, True]).reset_index(drop=True)


class Planner:
    def __init__(self, table: pd.DataFrame, markets: pd.DataFrame, cfg: dict):
        self.table, self.markets, self.cfg = table, markets, cfg
        self.names = markets["name"].tolist()
        self.where = table["market"].map({n: i for i, n in enumerate(self.names)}).to_numpy()
        self.worth, self.minutes, self.rate = (table[c].to_numpy() for c in ("worth", "minutes", "rate"))
        spots = np.vstack([[cfg["base"]["lat"], cfg["base"]["lon"]], markets[["lat", "lon"]].to_numpy()])
        distance = np.stack([km(spots[:, 0], spots[:, 1], a, b) for a, b in spots])
        self.trip = cfg["day"]["fixed_trip"] + cfg["day"]["per_km"] * distance
        self.sets, self.order, self.travel = self._routes(cfg["day"]["most_stops"])
        self.member = np.zeros((len(self.sets), len(self.names)))
        for i, s in enumerate(self.sets):
            self.member[i, list(s)] = 1

    def _routes(self, most: int):
        sets, orders, travel = [], [], []
        for size in range(1, most + 1):
            for s in combinations(range(len(self.names)), size):
                best = min(permutations(s), key=self.route_minutes)
                sets.append(s)
                orders.append(best)
                travel.append(self.route_minutes(best))
        return sets, orders, np.array(travel)

    def route_minutes(self, order) -> float:
        stops = [0, *(i + 1 for i in order)]
        return float(sum(self.trip[a, b] for a, b in zip(stops, stops[1:], strict=False)))

    def openness(self, day: str) -> np.ndarray:
        closed = self.markets["closed"]
        return np.where(closed == day, 0.0, np.where(closed == "unknown", self.cfg["chance"]["open_if_unknown"], 1.0))

    def fill(self, chosen, budget: float, free: np.ndarray, openness: np.ndarray) -> np.ndarray:
        """Rows visited in these markets, best value per minute first."""
        rows = np.flatnonzero(free & np.isin(self.where, chosen) & (openness[self.where] > 0))
        rows = rows[np.argsort(-self.rate[rows] * openness[self.where[rows]], kind="stable")]
        taken = []
        for r in rows:
            if self.minutes[r] <= budget + 1e-9:
                taken.append(r)
                budget -= self.minutes[r]
            if budget < 3:
                break
        return np.array(taken, dtype=int)

    def best_day(self, day: str, free: np.ndarray):
        openness = self.openness(day)
        rate = self.rate * openness[self.where]
        live = free & (rate > 0)
        if not live.any():
            return (), np.array([], dtype=int)
        levels = np.unique(np.quantile(rate[live], np.linspace(1, 0, LEVELS)))[::-1]
        minutes, value = np.zeros((len(self.names), len(levels))), np.zeros((len(self.names), len(levels)))
        step = np.searchsorted(-levels, -rate[live] - 1e-15, side="left").clip(0, len(levels) - 1)
        np.add.at(minutes, (self.where[live], step), self.minutes[live])
        np.add.at(value, (self.where[live], step), (self.worth * openness[self.where])[live])
        minutes, value = self.member @ minutes.cumsum(axis=1), self.member @ value.cumsum(axis=1)
        budget = self.cfg["day"]["minutes"] - self.travel
        fits = minutes <= budget[:, None] + 1e-9
        last = fits.sum(axis=1) - 1
        rows = np.arange(len(budget))
        base = np.where(last >= 0, value[rows, last], 0)
        spent = np.where(last >= 0, minutes[rows, last], 0)
        after = (last + 1).clip(max=len(levels) - 1)
        guess = base + np.where(last + 1 < len(levels), (budget - spent).clip(0) * levels[after], 0)
        guess[budget <= 0] = 0
        best, best_value = None, -1.0
        for i in np.argsort(-guess, kind="stable")[:25]:  # the levels are a sketch: score the front-runners exactly
            taken = self.fill(self.sets[i], budget[i], free, openness)
            v = float((self.worth[taken] * openness[self.where[taken]]).sum())
            if v > best_value + 1e-12:
                best, best_value = (self.order[i], taken), v
        order, taken = best
        return tuple(i for i in order if (self.where[taken] == i).any()), taken

    def value(self, day: str, rows: np.ndarray) -> float:
        return float((self.worth[rows] * self.openness(day)[self.where[rows]]).sum())

    def week(self, days: list[str], rounds: int = 6, starts: int = 3) -> list[dict]:
        """Plan each day in turn, then redo each day given the others until nothing improves."""
        best, best_total = None, -1.0
        for start in range(starts):
            order = days[start:] + days[:start]
            plan = {d: ((), np.array([], dtype=int)) for d in days}
            total = -1.0
            for _ in range(rounds):
                for d in order:
                    free = np.ones(len(self.table), dtype=bool)
                    for other in days:
                        if other != d:
                            free[plan[other][1]] = False
                    new = self.best_day(d, free)
                    if self.value(d, new[1]) > self.value(d, plan[d][1]) + 1e-12:
                        plan[d] = new
                now = sum(self.value(d, plan[d][1]) for d in days)
                if now <= total + 1e-9:
                    break
                total = now
            if total > best_total + 1e-9:
                best, best_total = plan, total
        return [self.report(d, *best[d]) for d in days]

    def fixed_week(self, days: list[str], stops: list[str]) -> list[dict]:
        """One named market a day, whatever its closing day."""
        free, out = np.ones(len(self.table), dtype=bool), []
        for d, name in zip(days, stops, strict=True):
            i = self.names.index(name)
            taken = self.fill([i], self.cfg["day"]["minutes"] - self.route_minutes([i]), free, self.openness(d))
            free[taken] = False
            out.append(self.report(d, (i,), taken))
        return out

    def same_markets_right_days(self, days: list[str], stops: list[str]) -> list[dict]:
        """The same markets, one a day, but in the best order for their closing days."""
        # the markets share no shops, so each market and day can be scored once on its own
        score = {(d, s): self.fixed_week([d], [s])[0]["signups"] for d in days for s in stops}

        def total(order):  # rounded, so that equal orders tie on every machine and the first one wins
            return round(sum(score[d, s] for d, s in zip(days, order, strict=True)), 6)

        return self.fixed_week(days, list(max(permutations(stops), key=total)))

    def report(self, day: str, order, rows: np.ndarray) -> dict:
        return {
            "day": day,
            "markets": [self.names[i] for i in order],
            "rows": rows,
            "leads": len(rows),
            "visits": round(
                float(np.where(self.table["call_first"].to_numpy()[rows], self.table["confidence"].to_numpy()[rows], 1).sum()), 1
            ),
            "travel": round(self.route_minutes(order), 1) if order else 0.0,
            "signups": round(self.value(day, rows), 3),
        }


def one_scenario(job: tuple) -> dict:
    shops, markets, cfg, draw = job
    chance = {
        **cfg["chance"],
        "ordinary": draw["ordinary"],
        "used_market": min(0.9, draw["ordinary"] * draw["used_times"]),
        "says_so": min(0.9, draw["ordinary"] * draw["says_so_times"]),
    }
    changed = {**cfg, "day": {**cfg["day"], "visit": draw["visit"]}, "chance": chance}
    week = Planner(leads(shops, markets, changed), markets, changed).week(cfg["week"], rounds=3, starts=1)
    rounded = {k: round(v, 4) for k, v in draw.items()}
    return {**rounded, "signups": round(sum(d["signups"] for d in week), 2), **{d["day"]: " + ".join(d["markets"]) for d in week}}


def scenarios(shops: pd.DataFrame, markets: pd.DataFrame, cfg: dict, workers: int = 4) -> pd.DataFrame:
    """Redo the week with every assumption drawn at random, and note which markets still get a day."""
    s = cfg["scenarios"]
    rng = np.random.default_rng(s["seed"])
    draws = [{k: float(rng.uniform(*s[k])) for k in ("ordinary", "used_times", "says_so_times", "visit")} for _ in range(s["runs"])]
    jobs = [(shops, markets, cfg, d) for d in draws]
    workers = min(workers, os.cpu_count() or 1)
    if workers < 2 or len(jobs) < 40:
        return pd.DataFrame([one_scenario(j) for j in jobs])
    with ProcessPoolExecutor(workers) as pool:
        return pd.DataFrame(list(pool.map(one_scenario, jobs, chunksize=10)))


def needed_chance(week: list[dict], table: pd.DataFrame, goal: float, weeks: float = 52 / 12) -> float:
    """The average yes-rate per open shop that this week's visits would need to reach the monthly goal."""
    rows = np.concatenate([d["rows"] for d in week])
    return goal / (float(table["confidence"].to_numpy()[rows].sum()) * weeks)
