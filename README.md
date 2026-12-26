# Thrift seller scout

> **Six days in Delhi. Which markets?** Check the closing day first. It lifts sign-ups from 5.8 to 8.0 for free.

**You have six days to sign up second-hand and surplus sellers in Delhi for a live auction app. Which markets do you visit, on which day, and which doors do you knock on?**

A planner built on 6,918 real, independent fashion shops, with a game that lets you try to beat it.

### [▶ Go to the market](https://harshpaswanpro.github.io/thrift-seller-scout/) · [Open the full game](https://harshpaswanpro.github.io/thrift-seller-scout/tool/)

[![A sunny market lane in Delhi with painted shops, awnings and an auto-rickshaw](assets/lane.jpg)](https://harshpaswanpro.github.io/thrift-seller-scout/)

Walk into the market on the wrong day and every shutter says बंद (closed). The numbers come from the full tool behind it:

[![A week of scouting: a closed market, knocking on shutters, then the planned week](assets/week.gif)](https://harshpaswanpro.github.io/thrift-seller-scout/tool/)

Pick a market, travel there and knock on shutters. Go to Sarojini Nagar on a Monday and every shutter says बंद (closed). The full tool is one file, [`docs/tool/index.html`](docs/tool/index.html), so it also works offline.

## The answer

| Day | Markets | Doors to try |
|---|---|---|
| Mon | Chandni Chowk | 35 |
| Tue | Karol Bagh, Kamla Nagar | 33 |
| Wed | Sarojini Nagar, Janpath | 41 |
| Thu | Raghubir Nagar, Tank Road, Azad Market | 38 |
| Fri | South Extension, Chandni Chowk | 34 |
| Sat | Shahpur Jat, Lajpat Nagar | 36 |

![Expected sign-ups for three ways to spend the week](assets/weeks.png)

**Half of the gain is free: check the closing day.** Seven of the 28 markets close on Monday. Visiting six famous markets without checking is worth 5.8 sign-ups. The same six on the right days are worth 8.0. Better routes and better doors bring it to 10.1.

The sign-up totals rest on my guesses about how often a shop agrees, so use them to compare weeks, not to forecast. The guesses are listed below.

## Three things the data showed

**1. Searching for "thrift" finds the wrong people.** Of the 34 places in Delhi with "thrift" in their name, 28 are co-operative thrift and credit societies, which lend money. Only 17 independent fashion shops say thrift, vintage or surplus on the sign. That is less than one day of visits, so the rest have to be found street by street.

![Places with thrift in their name](assets/name_search.png)

**2. Ring first when the map is less than 75% sure a shop exists.** A visit takes 12 minutes and a call takes 3. Below that line, calling first saves time on average.

**3. Fifty sellers a month needs about 1 open shop in 15 to agree.** The goal comes from another Zoop job advert. This is the first number to measure in the field, because it shows whether the goal is a planning problem or a pitching problem.

## What you can use on Monday morning

- [`results/seller_pipeline.xlsx`](results/seller_pipeline.xlsx): every planned visit with a map link, a stage to update, a funnel that counts itself, and call and WhatsApp scripts in Hindi and English
- [`results/visits.csv`](results/visits.csv): the same visits in walking order of markets

## How sure is it?

I planned the week again 300 times, changing how often shops agree, how much better used-clothes markets are and how long a visit takes.

| Market | In the plan |
|---|---|
| Sarojini Nagar, Janpath, Chandni Chowk, South Extension, Lajpat Nagar | 100% of repeats |
| Shahpur Jat | 95% |
| Raghubir Nagar, Azad Market | 94% |
| Tank Road | 84% |
| Karol Bagh | 63% |
| Kamla Nagar | 61% |

**The first eight are good bets. Karol Bagh and Kamla Nagar are close calls**, so Tuesday is the day to change if you hear of somewhere better.

## What is real and what is assumed

| Real | Assumed (change it in [`config.yml`](config.yml)) |
|---|---|
| Shop names, places and the map's confidence in each, from Overture Maps, December 2026 | An open shop agrees 4% of the time, 12% in markets known for used clothes, 25% if its sign says thrift or surplus |
| Weekly closing days of 15 markets, from two market guides | 12 minutes a visit, 3 minutes a call |
| Four markets where newspapers found used clothes on sale | Travel time from straight-line distance |
| | Markets with no published closing day are open six days in seven |

**Limits**

- Street sellers are not on the map. Reporters describe Ghoda Mandi in West Delhi, a used-clothes market that runs from about 4 am to 11 am. Go and look.
- The map does not say what a shop really sells. "Clothes" may mean new or used.
- Chain stores were removed by brand tag, brand name and repeated names. Some still slip through, and a few entries are not shops at all.
- No guide lists a closing day for 13 of the 28 markets. Ask before you travel.
- Nobody has walked this plan yet. After one real week, replace the guesses with the tracker's numbers.

## How it works

1. `scripts/build_extract.py` takes Delhi's fashion shops from Overture Maps and removes chains and repeats. No phone numbers, emails or social links are kept, only whether a shop lists a phone.
2. `places.py` checks the data and gives each shop its nearest market. It also finds piles of doubtful pins on one spot: 73 "shops" share a default location near the city centre and are not treated as a market.
3. `plan.py` tries every set of up to three open markets for each day, in the shortest travel order, and fills the time with the doors worth most per minute. It then redoes each day given the others until nothing improves.
4. `kit.py` writes the visit list and the Excel tracker.
5. `site.py` writes the page.

## Run it

```
pip install -e ".[dev]"
sellerscout run
pytest
```

`sellerscout run` takes about 30 seconds, most of it for the 300 repeats.

With Docker: `docker build -t sellerscout . && docker run sellerscout`

The tests cover the data checks, closing days, routes, the ring-first rule, the workbook and the page. One compares the daily planner with a full search on a small case, one checks that no contact details are published, and one fails if the published results stop matching the code.

## Credits

Places: [Overture Maps Foundation](https://overturemaps.org), with data from Meta, Microsoft, Foursquare, AllThePlaces and others. Licences, market guides and news reports are listed in [`data/README.md`](data/README.md). Code: [MIT](LICENSE).

An independent project, not connected to Zoop or to any shop on the map.

**[See all my projects](https://harshpaswanpro.github.io/)** in one room.

## The 3D place

The entrance page is written with three.js. Its code is in `web/`. Build it with `npm install && npm run build`.
