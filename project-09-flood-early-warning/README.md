# Flood Watch: ward flood risk for Lagos and Akure

Flood Watch gives each ward a chance of flooding in the next 24 hours. It combines four kinds of evidence: rainfall, residents' reports of blocked drains, how wet the soil already is, and river gauge levels. Every number comes with the reasons behind it, and with what the risk would be if the drains were cleared.

![Flood Watch website](docs/screenshot.png)

## The problem

Every rainy season, parts of Lagos go under water. Some wards flood when a river rises (Isheri, Kara, Ikorodu, mostly after Oyan Dam releases). Some flood when heavy rain meets blocked drains (Mushin, Surulere, Ikeja). Coastal wards flood when high tide stops the drains from emptying (Lekki, Victoria Island, Ajah). Akure has the same mix on a smaller scale, around the Ala River and the Ayedun and Araromi channels. Flood outlooks are usually issued per state or per LGA. Flood Watch works one level lower, per ward, and says which cause matters most in each one.

## How it works

1. **Bayesian network.** Ten variables in `kb/network.json`. Six are observed: rain, soil, low-lying ward, blocked drains, tide and river level. Three are hidden: surface runoff, drains overwhelmed and river overflow. The last one is the answer: flood. The tables use noisy-OR, so each cause adds its own chance and a leak term covers causes the network does not model.
2. **Inference.** Exact enumeration and variable elimination give the same answer and are used by the website and the command line. Likelihood weighting is included as the sampling method and is checked against the exact answer.
3. **Soft evidence for drains.** A ward rarely has all its drains blocked or all clear. The share of drains reported blocked, f, becomes a likelihood over clear, partly and blocked of (1 - f)², 2f(1 - f) and f². A ward with 60% blocked therefore scores between "partly" and "blocked" instead of jumping from one state to the next.
4. **Kalman filter.** Gauge readings jump because of waves, debris and reading errors. A one-dimensional Kalman filter smooths the readings before they are compared with the flood level. In the Isheri example a single high reading on day 7 crosses the flood level, but the smoothed level only crosses on day 10, after three days of high readings.
5. **Explanation.** For each observed cause, the risk is worked out again with that cause set to its safest value. The difference is the number of points that cause adds. The website shows these as bars.

Risk levels: under 25% Low, 25 to 50% Moderate, 50 to 75% High, over 75% Severe.

## Usage

```bash
pip install -r requirements.txt
pytest -v
python experiments/run_experiments.py
python -m floodwatch --city lagos --rain 85 --wet-days 2 --tide high
python -m floodwatch --city lagos --rain 85 --wet-days 2 --tide high --ward isheri
python -m floodwatch --city akure --rain 130 --wet-days 3 --river above
```

`run_experiments.py` writes CSV files and figures to `experiments/results/`.

**Past floods.** Four floods from news and agency reports were replayed with the conditions of the day. The table shows the mean risk of the wards that were reported flooded against the other wards.

| Event | Reported wards | Mean risk, reported | Mean risk, others |
|---|---|---|---|
| Oyan Dam release, Oct 2024 | 4 | 77.5% | 30.5% |
| 10-hour downpour, Jul 2025 | 7 | 61.2% | 64.6% |
| Lagos floods, 1 Jul 2026 | 6 | 63.1% | 62.2% |
| Akure downpour, Jun 2023 | 3 | 86.1% | 60.9% |
| Dry day, Lagos | 0 | | 9.6% |

River floods are picked out clearly. In the two citywide downpours every Lagos ward comes out High, which matches how widespread those floods were, but the network does not separate the wards that the news named from the ones it did not. News reports name the best known places, so a ward that was not named may still have flooded.

**Inference.** Variable elimination takes about 0.6 ms per query and enumeration about 1.3 ms. Likelihood weighting needs about 5,000 samples to get within one percentage point of the exact answer, and that takes about 60 ms.

**Sensitivity.** From a heavy-rain day with damp soil, the biggest single change comes from the river going above its flood level (+37 points), then a river near its flood level (+13) and high tide (+13). Blocked drains move the risk by about 5 points either way.

## Website

`web/` is a static site. The browser runs the same network (`web/js/engine.js`) on a copy of `kb/`, so nothing is sent to a server. A test runs 60 random cases through both the Python and the JavaScript code and checks that they agree.

```bash
python -m floodwatch.build_network   # after changing the tables
python -m floodwatch.export_web
cd web && python3 -m http.server 8000
```

Then open http://localhost:8000. To deploy on Vercel, import the repository and set the root directory to `project-09-flood-early-warning/web`.

## Structure

```
kb/
  network.json      variables, states and probability tables (generated)
  places.json       gauges, readings and wards for Lagos and Akure
floodwatch/
  build_network.py  writes the probability tables
  bn.py             enumeration, variable elimination, likelihood weighting
  kalman.py         Kalman filter for gauge readings
  model.py          ward evidence, risk, explanation
  cli.py            command line
  export_web.py     copies kb/ into the website
experiments/
  run_experiments.py
  results/          CSV files and figures
tests/
  test_floodwatch.py
  parity.js         runs the website engine for the parity test
web/                static website
```

## Data and limits

- The gauge stations (Kara, Isheri-North GRA, Majidun, Falomo) are real Lagos State stations. The ten days of readings and the flood levels are examples set near reported values, not a live feed.
- The probability tables are set by hand from flood outlooks and reports. They have not been fitted to measured flood records, because ward-level records are not public.
- Wards are placed on a schematic grid, not a real map.
- There is no public gauge on the Ala River in Akure. Riverside wards use a reported river level, and when there is no report the network leaves that variable unobserved.
- A guide for planning, not a warning service. Always follow LASEMA, the Lagos State Ministry of Environment and SEMA in Ondo State.

## Sources

- Nigeria Hydrological Services Agency (NIHSA), Annual Flood Outlook 2025 and 2026.
- Lagos State Ministry of Environment and Water Resources, flood alerts and gauge reports (Kara, Isheri-North GRA, Majidun, Falomo), 2024.
- News reports of the Lagos floods of July 2025 and 1 July 2026, and the Akure flood of June 2023.
- Russell, S. and Norvig, P. (2021). Artificial Intelligence: A Modern Approach, 4th ed. Chapters 13 and 14.
