# The World Today — Friday 4 December 2026 in one image

[![make.fun · news-image-20261204](https://make.fun/badge/news-image-20261204.svg)](https://make.fun/bounty/news-image-20261204?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261204)
[![rank](https://make.fun/badge/news-image-20261204/Rizaltri13/news-image-20261204/rank.svg)](https://make.fun/bounty/news-image-20261204/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261204)
[![reward](https://make.fun/badge/news-image-20261204/Rizaltri13/news-image-20261204/reward.svg)](https://make.fun/bounty/news-image-20261204?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261204)

Entry for the [make.fun](https://make.fun) bounty
[**news-image-20261204: Sum up 4 December's world news in one
image**](https://make.fun/bounty/news-image-20261204).

A Python 3.13 program (standard library only, no network) that draws a
newspaper front page — masthead, hero story, six more stories and a news
ticker — and writes one 1024x1024 PNG to `/output/entry.png`.

## The day's news

- **Hero: Tanker blast in the Gulf.** An oil tanker burns after a mine
  blast in the Strait of Hormuz as Trump hails his blockade — and
  Tehran vows to break it. (Washington Post / Time)
- **Ressa steps down.** Nobel laureate Maria Ressa ends four days on
  the stand at Duterte's ICC trial; the second witness is due Friday.
  (Rappler / ICC)
- **Women's quota passes.** Parliament clears three bills paving the
  way for women's reservation in India's legislatures. (Indian press)
- **UAE quits Sudan Quad.** The UAE quits the Quad group on Sudan,
  citing differences over how to reach peace. (AP)
- **Woolworths faked deals.** A court rules Woolworths misled shoppers
  with fake discounts on Australian shelves. (BBC)
- **Quake shakes Turkey.** A magnitude 5.5 quake strikes Corum
  province in central Turkey, officials say. (BBC)
- **3,302 billionaires.** Billionaire wealth hits a record $19.7
  trillion; 3,302 billionaires, up 13% in a year. (UBS)

Ticker: UK migration 77,000 — lowest since 1997; El Nino strongest on
record; Gaza floods displace thousands; moon-rover wheel stolen, sold
on Facebook.

## Run it

```sh
mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 main.py
```

Three runs write byte-identical `entry.png` files (451,495 bytes,
1024x1024). The hero photo (`hero.png`) is an AI illustration of a
burning tanker in the Strait of Hormuz, generated for this entry; all
text and pictograms are drawn by the program itself with its own
bitmap font.
