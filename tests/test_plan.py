from itertools import combinations

import numpy as np
import pandas as pd
import pytest

from sellerscout import plan


def planner(shops, markets, cfg):
    return plan.Planner(plan.leads(shops, markets, cfg), markets, cfg)


def test_ring_first_only_when_the_map_is_less_than_three_quarters_sure():
    assert plan.call_first_below(12, 3) == 0.75
    minutes = plan.lead_minutes([0.5, 0.75, 0.9, 0.5], [1, 1, 1, 0], 12, 3)
    assert minutes.tolist() == [9, 12, 12, 12]  # the last shop lists no phone


def test_chances_follow_the_evidence(make_shops, markets, cfg):
    shops = pd.concat([make_shops(["Karol Bagh"], 1), make_shops(["Sarojini Nagar"], 1), make_shops(["Karol Bagh"], 1, says_so=True)])
    yes = sorted(plan.leads(shops, markets, cfg)["yes"])
    assert yes == [cfg["chance"]["ordinary"], cfg["chance"]["used_market"], cfg["chance"]["says_so"]]


def test_a_closed_market_is_never_planned(make_shops, markets, cfg):
    p = planner(make_shops(["Sarojini Nagar", "Karol Bagh", "Chandni Chowk"], 40), markets, cfg)
    week = p.week(cfg["week"])
    assert week[0]["day"] == "Mon"
    assert week[0]["markets"] == ["Chandni Chowk"]  # the other two close on Monday


def test_going_to_a_closed_market_earns_nothing(make_shops, markets, cfg):
    p = planner(make_shops(["Sarojini Nagar"], 40), markets, cfg)
    assert p.fixed_week(["Mon"], ["Sarojini Nagar"])[0]["signups"] == 0
    assert p.fixed_week(["Tue"], ["Sarojini Nagar"])[0]["signups"] > 0


def test_the_day_never_runs_over_and_no_shop_is_visited_twice(make_shops, markets, cfg):
    p = planner(make_shops(markets["name"].tolist(), 12, confidence=0.6, has_phone=1), markets, cfg)
    week = p.week(cfg["week"])
    for d in week:
        assert p.minutes[d["rows"]].sum() + d["travel"] <= cfg["day"]["minutes"] + 1e-6
        assert len(d["markets"]) <= cfg["day"]["most_stops"]
    rows = np.concatenate([d["rows"] for d in week])
    assert len(rows) == len(set(rows.tolist()))


def test_best_day_matches_trying_every_set_of_markets(make_shops, markets, cfg):
    names = ["Sarojini Nagar", "Janpath", "Karol Bagh", "Azad Market", "Tilak Nagar", "Malviya Nagar"]
    rng = np.random.default_rng(3)
    shops = make_shops(names, 14, has_phone=1)
    shops["confidence"] = rng.uniform(0.2, 1, len(shops)).round(2)
    small = markets[markets["name"].isin(names)].reset_index(drop=True)
    p = planner(shops, small, cfg)
    free = np.ones(len(shops), dtype=bool)
    brute = 0.0
    for size in range(1, 4):
        for s in combinations(range(len(names)), size):
            budget = cfg["day"]["minutes"] - p.travel[p.sets.index(s)]
            brute = max(brute, p.value("Tue", p.fill(s, budget, free, p.openness("Tue"))))
    assert p.value("Tue", p.best_day("Tue", free)[1]) == pytest.approx(brute)


def test_route_takes_the_shortest_order(make_shops, markets, cfg):
    p = planner(make_shops(["Malviya Nagar", "Kamla Nagar"], 2), markets, cfg)
    pair = tuple(sorted((p.names.index("Malviya Nagar"), p.names.index("Kamla Nagar"))))
    order = p.order[p.sets.index(pair)]
    assert [p.names[i] for i in order] == ["Malviya Nagar", "Kamla Nagar"]  # the near one first


def test_right_days_beats_or_equals_any_order_given(make_shops, markets, cfg):
    names = cfg["famous_week"]
    p = planner(make_shops(names, 40), markets, cfg)
    given = sum(d["signups"] for d in p.fixed_week(cfg["week"], names))
    right = p.same_markets_right_days(cfg["week"], names)
    assert sum(d["signups"] for d in right) > given
    assert sorted(d["markets"][0] for d in right) == sorted(names)


def test_goal_needs_more_agreement_when_the_goal_doubles(make_shops, markets, cfg):
    p = planner(make_shops(["Karol Bagh", "Chandni Chowk"], 40), markets, cfg)
    week = p.week(cfg["week"])
    once, twice = (plan.needed_chance(week, p.table, g) for g in (50, 100))
    assert twice == pytest.approx(2 * once)


def test_scenarios_repeat_exactly_and_do_not_depend_on_workers(make_shops, markets, cfg):
    cfg["scenarios"]["runs"] = 40
    shops = make_shops(["Sarojini Nagar", "Karol Bagh", "Janpath", "Chandni Chowk"], 12)
    small = markets[markets["name"].isin(shops["market"])].reset_index(drop=True)
    pd.testing.assert_frame_equal(plan.scenarios(shops, small, cfg, workers=1), plan.scenarios(shops, small, cfg, workers=2))
