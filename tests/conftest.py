from pathlib import Path

import pandas as pd
import pytest
import yaml

from sellerscout import places

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def root():
    return ROOT


@pytest.fixture
def cfg():
    return yaml.safe_load((ROOT / "config.yml").read_text(encoding="utf-8"))


@pytest.fixture
def markets(cfg):
    return places.check_markets(cfg["markets"], cfg["shops"]["radius_km"])


@pytest.fixture
def make_shops(markets):
    """n shops standing in the middle of each named market."""

    def build(names, n=5, confidence=0.9, has_phone=0, says_so=False):
        at = markets.set_index("name").loc[names]
        rows = [
            {
                "name": f"{m} {i}",
                "kind": "clothes",
                "confidence": confidence,
                "has_phone": has_phone,
                "lat": r.lat,
                "lon": r.lon,
                "says_so": says_so,
                "market": m,
            }
            for m, r in at.iterrows()
            for i in range(n)
        ]
        return pd.DataFrame(rows)

    return build
