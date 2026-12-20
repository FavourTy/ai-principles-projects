# Danfo/BRT Dynamic Commute Router

**Live demo:** [danfo-router.vercel.app](https://danfo-router.vercel.app)

![Danfo Router on a laptop](docs/screenshot.png)

Fastest-route planning for the Ikorodu to Maryland corridor in Lagos (Ikorodu Garage, Mile 12, Ketu, Ojota, Maryland) under changing traffic conditions, using A* and dynamically weighted A* search.

Road data comes from OpenStreetMap. Delays are simulated and applied to edge costs: hour-of-day congestion on main roads, extra slowdown around known jam points (Mile 12, Ketu, Ojota, Ikorodu Garage), random roadblocks and flooded roads. The router compares:

- Uniform-cost search (Dijkstra), as a baseline
- A* with a straight-line, top-speed heuristic
- Dynamically weighted A* (Pohl, 1973)
- The usual route: the path chosen on night-time travel times, driven at the actual time of day

## Setup

```bash
pip install -r requirements.txt
python -c "from router.graph import download_corridor; download_corridor()"
```

## Usage

```bash
pytest -v
python experiments/run_experiments.py
python experiments/plots.py
streamlit run app.py
```

`run_experiments.py` writes:

- `results.csv`, `summary.csv`: random trips across five scenarios
- `daily_commute.csv`: Ikorodu Garage to Maryland for every departure hour from 05:00 to 22:00
- `epsilon_sweep.csv`: weighted A* search effort vs route quality

Use `--grid` to run on a synthetic street grid without downloading the map.

## Website

`web/` is a static site (HTML, CSS, JavaScript with Leaflet). The road network is exported from the downloaded map to `web/data/graph.json`, and the same search algorithms run in the browser (`web/js/search.js`).

```bash
python router/export_web.py      # after downloading the map
cd web && python3 -m http.server 8000
```

Then open http://localhost:8000. To deploy on Vercel, import the repository and set the project's root directory to `project-01-commute-router/web`.

## Structure

```
router/
  graph.py         road network loading, stop locations
  delays.py        scenario and time-of-day delays, fuel estimate
  search.py        UCS, A*, weighted A*
experiments/
  run_experiments.py
  plots.py
tests/
  test_search.py
  export_web.py    exports the road network for the website
web/               static website (index.html, css/, js/, data/graph.json)
app.py             Streamlit demo
```

## Notes

- Cars and danfos are kept off the BRT lane (tagged `busway` in OpenStreetMap). The BRT mode lets buses use it, slowed only by stations and junction crossings. BRT times do not include waiting at the station.
- Stop coordinates are approximate and are snapped to the nearest road node.
- Congestion levels, hotspot factors and fuel figures in `router/delays.py` are assumptions.
- Map data © OpenStreetMap contributors, ODbL.
