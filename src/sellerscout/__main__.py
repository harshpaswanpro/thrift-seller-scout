"""sellerscout run        rebuild results/, assets/ and docs/tool/index.html from data/"""

import argparse
import json
import logging
import sys
from pathlib import Path

import pandas as pd
import yaml

from . import charts, kit, places, plan, site

log = logging.getLogger("sellerscout")


def total(week: list[dict]) -> float:
    return round(sum(d["signups"] for d in week), 2)


def brief(week: list[dict]) -> list[dict]:
    return [{k: d[k] for k in ("day", "markets", "leads", "visits", "travel", "signups")} for d in week]


def run(root: Path) -> dict:
    cfg = yaml.safe_load((root / "config.yml").read_text(encoding="utf-8"))
    markets = places.check_markets(cfg["markets"], cfg["shops"]["radius_km"])
    everything = places.load(root / "data" / "shops.csv", cfg["shops"])
    shops = places.assign(everything, markets)
    log.info("%s shops, %s of them in %s markets", len(everything), len(shops), len(markets))

    table = plan.leads(shops, markets, cfg)
    planner = plan.Planner(table, markets, cfg)
    week = planner.week(cfg["week"])
    famous = planner.fixed_week(cfg["week"], cfg["famous_week"])
    right_days = planner.same_markets_right_days(cfg["week"], cfg["famous_week"])
    draws = plan.scenarios(shops, markets, cfg)
    planned = draws[cfg["week"]].apply(lambda row: {m for cell in row for m in cell.split(" + ")}, axis=1)
    share = pd.Series([m for week_set in planned for m in week_set]).value_counts() / len(draws)
    named = pd.read_csv(root / "data" / "thrift_names.csv")["name"].str.lower()
    summary = {
        "shops": len(everything),
        "shops_in_markets": len(shops),
        "markets": len(markets),
        "closed_monday": int((markets["closed"] == "Mon").sum()),
        "closing_day_unknown": int((markets["closed"] == "unknown").sum()),
        "name_search": {
            "places": len(named),
            "credit_societies": int(named.str.contains(r"credit|societ|co-?op|finance").sum()),
            "shops_that_say_so": int(everything["says_so"].sum()),
        },
        "doubtful_piles": places.placeholder_piles(everything).to_dict("records"),
        "call_first_below": round(plan.call_first_below(cfg["day"]["visit"], cfg["day"]["call"]), 3),
        "leads_to_call_first": round(float(table["call_first"].mean()), 3),
        "plan": {"signups": total(week), "days": brief(week)},
        "famous": {"signups": total(famous), "days": brief(famous)},
        "famous_right_days": {"signups": total(right_days), "days": brief(right_days)},
        "needed_chance": round(plan.needed_chance(week, table, cfg["goal_per_month"]), 4),
        "runs": len(draws),
        "market_share_of_runs": share[share >= 0.05].round(3).to_dict(),
    }

    results = root / "results"
    results.mkdir(exist_ok=True)
    visits = kit.visit_list(week, table)
    visits.to_csv(results / "visits.csv", index=False)
    kit.workbook(results / "seller_pipeline.xlsx", visits, week, markets, shops["market"].value_counts())
    draws.to_csv(results / "scenarios.csv", index=False)
    (results / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    charts.draw(root / "assets", summary)
    glow = pd.read_csv(root / "data" / "glow.csv")
    keep = {
        k: summary[k]
        for k in (
            "shops",
            "name_search",
            "plan",
            "famous",
            "famous_right_days",
            "needed_chance",
            "call_first_below",
            "runs",
            "market_share_of_runs",
        )
    }
    site.write_page(root / "docs" / "tool" / "index.html", site.page_data(table, markets, glow, planner.trip, week, cfg, keep))
    log.info("planned week %.1f sign-ups, famous markets %.1f, on the right days %.1f", total(week), total(famous), total(right_days))
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sellerscout", description=__doc__)
    parser.add_argument("command", choices=["run"])
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        run(args.root)
    except (places.DataError, FileNotFoundError, ValueError) as error:
        log.error("%s", error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
