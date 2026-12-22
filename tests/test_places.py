import pandas as pd
import pytest

from sellerscout import places


def write(tmp_path, rows):
    path = tmp_path / "shops.csv"
    pd.DataFrame(rows, columns=places.COLUMNS).to_csv(path, index=False)
    return path


GOOD = ["Thrift Therapy", "clothes", 0.8, 1, 28.56, 77.19]


def test_chains_and_very_doubtful_shops_are_left_out(tmp_path, cfg):
    path = write(tmp_path, [GOOD, ["Levi's Store", "clothes", 0.9, 1, 28.6, 77.2], ["Maybe Shop", "clothes", 0.1, 1, 28.6, 77.2]])
    assert places.load(path, cfg["shops"])["name"].tolist() == ["Thrift Therapy"]


def test_a_surplus_shop_that_names_brands_is_kept(tmp_path, cfg):
    shops = places.load(write(tmp_path, [["Branded Surplus, Biba and Levi's", "bags", 0.9, 1, 28.6, 77.2]]), cfg["shops"])
    assert shops["says_so"].tolist() == [True]


@pytest.mark.parametrize(
    "name, expected",
    [
        ("Second Hand Jeans", True),
        ("Pre-Loved Closet", True),
        ("Export Surplus", True),
        ("Raj Garments", False),
        ("Radhika Exports", False),
    ],
)
def test_what_counts_as_saying_so(tmp_path, cfg, name, expected):
    assert places.load(write(tmp_path, [[name, "clothes", 0.9, 1, 28.6, 77.2]]), cfg["shops"])["says_so"].item() is expected


@pytest.mark.parametrize("column, value", [(2, 1.4), (4, 19.0), (0, None)])
def test_bad_rows_stop_the_run(tmp_path, cfg, column, value):
    row = list(GOOD)
    row[column] = value
    with pytest.raises(places.DataError):
        places.load(write(tmp_path, [row]), cfg["shops"])


def test_a_missing_column_stops_the_run(tmp_path, cfg):
    path = tmp_path / "shops.csv"
    pd.DataFrame({"name": ["a"]}).to_csv(path, index=False)
    with pytest.raises(places.DataError, match="confidence"):
        places.load(path, cfg["shops"])


def test_shops_go_to_the_nearest_market_and_far_ones_are_dropped(markets):
    spots = markets.set_index("name").loc[["Janpath", "Sarojini Nagar"]]
    shops = pd.DataFrame({"lat": [*spots["lat"], 28.41], "lon": [*spots["lon"], 77.0]})
    assert places.assign(shops, markets)["market"].tolist() == ["Janpath", "Sarojini Nagar"]


def test_unknown_closing_day_is_allowed_but_a_typo_is_not(cfg):
    places.check_markets([{"name": "A", "lat": 1, "lon": 1, "closed": "unknown"}], 0.3)
    with pytest.raises(places.DataError):
        places.check_markets([{"name": "A", "lat": 1, "lon": 1, "closed": "Monday"}], 0.3)
    with pytest.raises(places.DataError):
        places.check_markets([cfg["markets"][0], cfg["markets"][0]], 0.3)


def test_a_pile_of_doubtful_pins_is_found_but_a_real_market_is_not():
    pile = pd.DataFrame({"lat": 28.61, "lon": 77.23, "confidence": 0.25}, index=range(60))
    market = pd.DataFrame({"lat": 28.65, "lon": 77.19, "confidence": 0.6}, index=range(60))
    found = places.placeholder_piles(pd.concat([pile, market], ignore_index=True))
    assert found["shops"].tolist() == [60]
    assert found["lat"].item() == pytest.approx(28.61)
