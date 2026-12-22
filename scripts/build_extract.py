"""Rebuild data/shops.csv, data/glow.csv and data/thrift_names.csv from Overture Maps places.

    python scripts/build_extract.py places.parquet     use a file you already have
    python scripts/build_extract.py                    read the release straight from Overture (needs internet)

Phone numbers, emails and social links are never written: only whether a shop lists a phone.
"""

import re
import sys
from pathlib import Path

import duckdb
import numpy as np

RELEASE = "2026-12-16.0"
REMOTE = f"s3://overturemaps-us-west-2/release/{RELEASE}/theme=places/type=place/*.parquet"
BOX = "bbox.xmin BETWEEN 76.83 AND 77.36 AND bbox.ymin BETWEEN 28.40 AND 28.89"
KINDS = {
    "clothes": [
        "clothing_store",
        "womens_clothing_store",
        "mens_clothing_store",
        "childrens_clothing_store",
        "fashion_and_apparel_store",
        "fashion_boutique",
        "lingerie_store",
        "sportswear_store",
        "discount_store",
        "second_hand_clothing_store",
    ],
    "shoes": ["shoe_store"],
    "bags": ["fashion_accessories_store", "luggage_store", "handbag_store", "leather_goods_store"],
}
NOT_A_SHOP = (
    r"\b(?:atm|bank|branch|hoho|bus stop|metro station|rally|parking|laundry|tailors?|institute|cafe|jewell?ers?|flooring|indane)\b"
    r"|\b(?:market|bazaar|bazar)(?:,? (?:new )?delhi)?$"
)
PRIVATE = re.compile(r"\d[\d\s-]{7,}\d|@|https?:|www\.", re.I)


def plain(names):
    return names.str.lower().str.replace(r"[^\w ]", "", regex=True).str.split().str.join(" ")


def find_chains(names, confidence, tagged):
    """Chains will not sell on a thrift app. A shop is one if the map tags its brand, if its name starts with
    a tagged brand, or if the same well-confirmed name turns up again and again across the city."""
    key = plain(names)
    brands = {b for b in plain(tagged.dropna()) if len(b) >= 4}
    starts = key.map(lambda k: any(" ".join(k.split()[:n]) in brands for n in range(1, 5)))
    count, sure = key.map(key.value_counts()), confidence.groupby(key).transform("mean")
    return starts | ((count >= 4) & (sure >= 0.75)) | ((count >= 3) & (sure >= 0.85))


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    con = duckdb.connect()
    if len(sys.argv) > 1:
        source, where = f"'{sys.argv[1]}'", "true"
    else:
        con.execute("INSTALL httpfs; LOAD httpfs; SET s3_region='us-west-2'")
        source, where = f"read_parquet('{REMOTE}')", BOX
    con.execute(f"""CREATE TABLE p AS SELECT id, names.primary AS name, taxonomy.primary AS type, confidence,
        (bbox.xmin + bbox.xmax) / 2 AS lon, (bbox.ymin + bbox.ymax) / 2 AS lat, phones[1] AS phone,
        brand.names.primary AS brand, brand IS NOT NULL AS chain, coalesce(operating_status, '') AS status,
        coalesce(addresses[1].region, '') AS region, coalesce(addresses[1].postcode, '') AS pin
        FROM {source} WHERE {where}""")
    con.execute("DELETE FROM p WHERE NOT (region IN ('IN-DL', 'DL', 'Delhi') OR pin LIKE '110%')")

    places = con.sql("SELECT lon, lat FROM p").df()
    glow = places.assign(lon=(places["lon"] / 0.004).round() * 0.004, lat=(places["lat"] / 0.0036).round() * 0.0036)
    glow = glow.round(4).value_counts().rename("places").reset_index().query("places >= 3").sort_values(["lat", "lon"])
    glow.to_csv(root / "data" / "glow.csv", index=False)

    thrift = con.sql("SELECT name, type FROM p WHERE lower(name) LIKE '%thrift%' ORDER BY name, type").df()
    thrift.to_csv(root / "data" / "thrift_names.csv", index=False)

    kind_of = {t: k for k, types in KINDS.items() for t in types}
    shops = con.sql("""SELECT * FROM p WHERE status <> 'permanently_closed' AND name IS NOT NULL
        ORDER BY confidence DESC, id""").df()
    shops["kind"] = shops["type"].map(kind_of)
    shops = shops.dropna(subset=["kind"])
    chain = shops["chain"] | find_chains(shops["name"], shops["confidence"], shops["brand"])
    chains, shops = int(chain.sum()), shops[~chain]
    shops = shops[~shops["name"].str.lower().str.contains(NOT_A_SHOP, regex=True)]
    shops = shops[~shops["name"].map(lambda s: bool(PRIVATE.search(s)))]
    listed = len(shops)
    shops = shops[shops["phone"].isna() | ~shops["phone"].duplicated()]
    spot = (
        shops["name"].str.lower().str.replace(r"\W", "", regex=True)
        + "|"
        + shops["lon"].round(3).astype(str)
        + shops["lat"].round(3).astype(str)
    )
    shops = shops[~spot.duplicated()]
    shops = shops.assign(
        has_phone=np.where(shops["phone"].notna(), 1, 0),
        confidence=shops["confidence"].round(2),
        lon=shops["lon"].round(5),
        lat=shops["lat"].round(5),
        name=shops["name"].str.split().str.join(" "),
    )
    shops = shops.sort_values(["lat", "lon", "name"])[["name", "kind", "confidence", "has_phone", "lat", "lon"]]
    shops.to_csv(root / "data" / "shops.csv", index=False)
    print(
        f"{len(places):,} places in Delhi, {listed:,} independent fashion listings ({chains:,} chain stores left out), "
        f"{len(shops):,} after removing repeats, {len(thrift)} named thrift"
    )


if __name__ == "__main__":
    main()
