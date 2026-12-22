# Where the data comes from

| File | What it holds |
|---|---|
| `shops.csv` | 7,562 fashion shops in Delhi: name, kind, the map's confidence that the shop exists, whether it lists a phone (1 or 0), position |
| `glow.csv` | How many places of any kind sit in each small square of the city. Draws the dotted map |
| `thrift_names.csv` | The 34 places with "thrift" in their name, and what the map says they are |

`sellerscout run` then drops shops with confidence under 0.2 and leftover chain names, which leaves 6,918.

## Places

Overture Maps Foundation, places theme, release 2026-12-16.0, <https://docs.overturemaps.org/guides/places/>. Changed for this project: cut to Delhi, cut to fashion shops, chains and repeats removed, contact details dropped.

| Source inside Overture | Licence |
|---|---|
| Meta, Microsoft, Uberall, PinMeTo | CDLA-Permissive-2.0 |
| Foursquare | Apache-2.0 |
| AllThePlaces | CC0-1.0 |

To rebuild the files: `pip install -e ".[extract]"`, then `python scripts/build_extract.py`.

## Weekly closing days

Two market guides, read on 22 December 2026. Where they disagree, for example on Rajouri Garden and Karol Bagh, `config.yml` holds my reading. Check before you travel.

- <https://www.magicpin.in/blog/india/delhi/Travel/which-market-closed-which-day-delhi-ncr>
- <https://lbb.in/delhi/lbb-market-guide>

## Where used clothes are sold

- The Patriot, 13 November 2022, on Ghoda Mandi and Raghubir Nagar: <https://thepatriot.in/?p=31272>
- The Patriot, 11 April 2019, on Azad Market, Sarojini Nagar and Janpath. It says Janpath had mostly moved to new stock by then: <https://thepatriot.in/reports/hand-me-downs-8551/amp>
- Business Today, 12 July 2026, on Sarojini Nagar: <https://www.businesstoday.in/latest/trends/story/from-new-york-closets-to-sarojini-stalls-how-branded-clothes-end-up-selling-for-just-a-few-hundred-rupees-542413-2026-07-12>

## The goal of 50 sellers a month

From a Zoop advert for a full-time associate: <https://joinsaarthi.com/jobs/zoop/seller-success-supply-growth-associate-new-delhi/8589aa66-1fca-4144-90b4-2ebd0119efba>
