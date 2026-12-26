"""Write docs/tool/index.html: one self-contained page where you scout Delhi for a week."""

import json
from pathlib import Path

import pandas as pd


def page_data(table: pd.DataFrame, markets: pd.DataFrame, glow: pd.DataFrame, trips, week: list[dict], cfg: dict, summary: dict) -> dict:
    place = table.groupby("market").cumcount().to_numpy()  # each shop's position in its own market's list
    names = markets["name"].tolist()
    steps = []
    for d in week:
        rows, market = d["rows"], table["market"].to_numpy()[d["rows"]]
        steps.append([[names.index(m), [int(v) for v in place[rows[market == m]]]] for m in d["markets"]])
    kinds = sorted(table["kind"].unique())
    stalls = []
    for m in markets.itertuples():
        own = table[table["market"] == m.name]
        # shops stay unnamed on the page: the replies are dice, so they must not be pinned on a real shop
        stalls.append(
            [
                [kinds.index(r.kind), round(r.confidence, 2), round(r.yes, 4), round(r.minutes, 2), int(r.call_first)]
                for r in own.itertuples()
            ]
        )
    return {
        "cfg": {k: cfg[k] for k in ("base", "week", "day", "chance", "goal_per_month")},
        "kinds": kinds,
        "markets": [[m.name, m.lat, m.lon, m.closed, int(m.used)] for m in markets.itertuples()],
        "stalls": stalls,
        "trips": [[round(float(v), 1) for v in row] for row in trips],
        "glow": [[round(r.lon, 3), round(r.lat, 4), int(r.places)] for r in glow.itertuples()],
        "plan": [{"day": d["day"], "steps": s, "signups": d["signups"]} for d, s in zip(week, steps, strict=True)],
        "summary": summary,
    }


def write_page(out: Path, data: dict) -> None:
    template = Path(__file__).with_name("bazaar_template.html").read_text(encoding="utf-8")
    if template.count("/*DATA*/null") != 1:
        raise ValueError("the page template has no single data slot")
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(template.replace("/*DATA*/null", text), encoding="utf-8", newline="\n")
