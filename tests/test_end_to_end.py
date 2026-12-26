import json
import re
import shutil

import openpyxl
import pandas as pd
import pytest
import yaml

from sellerscout.__main__ import main


@pytest.fixture(scope="module")
def built(root, tmp_path_factory):
    out = tmp_path_factory.mktemp("project")
    shutil.copytree(root / "data", out / "data")
    cfg = yaml.safe_load((root / "config.yml").read_text(encoding="utf-8"))
    cfg["scenarios"]["runs"] = 6
    (out / "config.yml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    assert main(["run", "--root", str(out)]) == 0
    return out


def test_the_published_numbers_are_reproduced(built, root):
    new, published = (json.loads((r / "results" / "summary.json").read_text(encoding="utf-8")) for r in (built, root))
    for key in ("shops", "name_search", "plan", "famous", "famous_right_days", "needed_chance"):
        assert new[key] == published[key]


def test_the_plan_beats_both_other_weeks(built):
    s = json.loads((built / "results" / "summary.json").read_text(encoding="utf-8"))
    assert s["plan"]["signups"] > s["famous_right_days"]["signups"] > s["famous"]["signups"]


def test_the_page_carries_the_same_plan_and_no_shop_names(built):
    html = (built / "docs" / "tool" / "index.html").read_text(encoding="utf-8")
    data = json.loads(re.search(r"^const D=(.*);$", html, re.M).group(1))
    visits = pd.read_csv(built / "results" / "visits.csv")
    assert sum(len(shops) for day in data["plan"] for _, shops in day["steps"]) == len(visits)
    for day in data["plan"]:
        worth = 0
        for market, shops in day["steps"]:
            chance = data["cfg"]["chance"]["open_if_unknown"] if data["markets"][market][3] == "unknown" else 1
            worth += sum(data["stalls"][market][i][1] * data["stalls"][market][i][2] * chance for i in shops)
        assert worth == pytest.approx(day["signups"], abs=0.002)
    assert "Star Surplus Garments" in visits["name"].values
    assert "Star Surplus Garments" not in html


def test_the_workbook_tracks_a_seller_through_the_funnel(built):
    book = openpyxl.load_workbook(built / "results" / "seller_pipeline.xlsx")
    assert book.sheetnames == ["Tracker", "Funnel", "Scripts", "Markets"]
    visits = pd.read_csv(built / "results" / "visits.csv")
    tracker = book["Tracker"]
    assert tracker.max_row == len(visits) + 1
    assert all(tracker.cell(r, 4).data_type == "s" for r in range(2, tracker.max_row + 1))
    assert book["Funnel"]["B2"].value.count("COUNTIF") == 6  # everyone still in the funnel
    assert book["Funnel"]["B7"].value.count("COUNTIF") == 1  # only first live sales


def test_no_contact_details_are_published(built, root):
    for path in [*(root / "data").glob("*.csv"), built / "results" / "visits.csv"]:
        names = pd.read_csv(path).select_dtypes(exclude="number")
        text = names[[c for c in names if c != "map"]].to_csv(index=False)
        assert not re.search(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)", text)
        assert "@" not in text


def test_a_missing_file_gives_a_clean_error(tmp_path, root):
    shutil.copy(root / "config.yml", tmp_path)
    assert main(["run", "--root", str(tmp_path)]) == 1
