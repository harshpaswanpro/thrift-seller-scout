"""Load shops, check them, and assign each one to a market."""

import re
from pathlib import Path

import numpy as np
import pandas as pd

KM_LAT, KM_LON = 110.9, 97.9  # km per degree around Delhi
COLUMNS = ["name", "kind", "confidence", "has_phone", "lat", "lon"]
DAYS = {"Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun", "unknown"}


class DataError(ValueError):
    pass


def km(lat1, lon1, lat2, lon2):
    return np.hypot((np.asarray(lat1) - lat2) * KM_LAT, (np.asarray(lon1) - lon2) * KM_LON)


def check_markets(markets: list[dict], base_radius: float) -> pd.DataFrame:
    table = pd.DataFrame(markets)
    if table["name"].duplicated().any():
        raise DataError("two markets in config.yml share a name")
    wrong = set(table["closed"]) - DAYS
    if wrong:
        raise DataError(f"closing days not understood: {sorted(map(str, wrong))}")
    for column, default in (("used", False), ("radius_km", base_radius)):
        table[column] = table[column] if column in table else default
        table[column] = table[column].astype(object).where(table[column].notna(), default)
    return table.astype({"used": bool, "radius_km": float})


def load(path: Path, rules: dict) -> pd.DataFrame:
    shops = pd.read_csv(path)
    missing = set(COLUMNS) - set(shops.columns)
    if missing:
        raise DataError(f"{path.name} has no column {sorted(missing)}")
    if shops[COLUMNS].isna().any().any():
        raise DataError(f"{path.name} has empty cells")
    if not shops["confidence"].between(0, 1).all():
        raise DataError("confidence must be between 0 and 1")
    if not (shops["lat"].between(28.3, 29) & shops["lon"].between(76.7, 77.5)).all():
        raise DataError("some shops are not in Delhi")
    lower = shops["name"].str.lower()
    shops["says_so"] = lower.str.contains(re.compile(rules["says_so"]))
    chain = lower.str.contains(re.compile(rules["chains"]))
    return shops[(~chain | shops["says_so"]) & (shops["confidence"] >= rules["least_confidence"])].reset_index(drop=True)


def assign(shops: pd.DataFrame, markets: pd.DataFrame) -> pd.DataFrame:
    """Give each shop the nearest market whose circle it stands in. Shops outside every circle are dropped."""
    distance = np.stack([km(shops["lat"], shops["lon"], m.lat, m.lon) / m.radius_km for m in markets.itertuples()], axis=1)
    nearest = distance.argmin(axis=1)
    inside = distance[np.arange(len(shops)), nearest] <= 1
    return shops.assign(market=markets["name"].to_numpy()[nearest])[inside].reset_index(drop=True)


def placeholder_piles(shops: pd.DataFrame, radius: float = 0.35, least: int = 40, doubt: float = 0.35) -> pd.DataFrame:
    """Dense piles of doubtful shops: where a map drops listings whose address it does not know."""
    lat, lon, sure = (shops[c].to_numpy() for c in ("lat", "lon", "confidence"))
    cell = shops.groupby([(shops["lat"] / 0.002).round(), (shops["lon"] / 0.002).round()]).agg(
        lat=("lat", "mean"), lon=("lon", "mean"), n=("lat", "size")
    )
    piles = []
    for spot in cell[cell["n"] >= 8].itertuples():
        near = km(lat, lon, spot.lat, spot.lon) <= radius
        if near.sum() >= least and sure[near].mean() < doubt:
            piles.append((int(near.sum()), spot.lat, spot.lon, sure[near].mean()))
    kept = []
    for pile in sorted(piles, reverse=True):
        if all(km(pile[1], pile[2], k[1], k[2]) > 2 * radius for k in kept):
            kept.append(pile)
    return pd.DataFrame(kept, columns=["shops", "lat", "lon", "confidence"]).round(4)
