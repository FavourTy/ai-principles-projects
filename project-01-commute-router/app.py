import math

import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from router.delays import SCENARIOS, costs_at_hour, make_costs, route_fuel_litres, route_length_km
from router.graph import STOPS, grid_graph, load_graph
from router.search import astar, uniform_cost_search, weighted_astar

st.set_page_config(page_title="Danfo/BRT Commute Router", layout="wide")
st.title("Danfo/BRT Dynamic Commute Router")
st.caption("Ikorodu to Maryland: A* routing under rush hour, roadblocks and flooding.")

MAP_OSM = "Ikorodu-Maryland (OpenStreetMap)"
MAP_GRID = "Synthetic grid (offline)"
CLICK = "Click on map"
BY_HOUR = "by_departure_hour"


@st.cache_resource
def get_graph(source):
    return load_graph() if source == MAP_OSM else grid_graph(40, 40, seed=0)


def path_cost(path, c):
    return sum(c[(u, v)] for u, v in zip(path, path[1:]))


with st.sidebar:
    source = st.radio("Map", [MAP_OSM, MAP_GRID])
    stop_names = list(STOPS)
    origin = st.selectbox("From", stop_names + [CLICK], index=0)
    destination = st.selectbox("To", stop_names + [CLICK], index=len(stop_names) - 1)
    scenario = st.selectbox("Conditions", [BY_HOUR] + SCENARIOS, index=0,
                            format_func=lambda s: "By departure time" if s == BY_HOUR
                            else s.replace("_", " ").title())
    hour = st.slider("Departure hour", 5, 22, 7) if scenario == BY_HOUR else None
    seed = st.number_input("Random seed", 0, 999, 0)
    epsilon = st.slider("Weighted A* epsilon", 0.0, 2.0, 0.5, 0.1)
    show = st.selectbox("Route to draw", ["A*", "UCS (Dijkstra)", "Weighted A*", "Usual route"])

graph = get_graph(source)
if scenario == BY_HOUR:
    costs = costs_at_hour(graph, hour, seed=int(seed))
    free = costs_at_hour(graph, 3, seed=int(seed))
else:
    costs = make_costs(graph, scenario, seed=int(seed))
    free = make_costs(graph, "free_flow")

start = graph.stop_node(origin) if origin != CLICK else st.session_state.get("click_start")
goal = graph.stop_node(destination) if destination != CLICK else st.session_state.get("click_goal")
if start is None:
    start = graph.stop_node(stop_names[0])
if goal is None:
    goal = graph.stop_node(stop_names[-1])

results = {
    "UCS (Dijkstra)": uniform_cost_search(graph, costs, start, goal),
    "A*": astar(graph, costs, start, goal),
    "Weighted A*": weighted_astar(graph, costs, start, goal, epsilon=epsilon),
}
usual = astar(graph, free, start, goal)
usual.cost = path_cost(usual.path, costs) if usual.path else math.inf
results["Usual route"] = usual

rows = []
for name, r in results.items():
    ok = r.cost != math.inf
    rows.append({
        "Route": name,
        "Travel time (min)": round(r.cost / 60, 1) if ok else None,
        "Distance (km)": round(route_length_km(graph, r.path), 2) if ok else None,
        "Fuel (L, est.)": round(route_fuel_litres(graph, r.path, costs), 2) if ok else None,
        "Nodes expanded": r.nodes_expanded,
    })

m = folium.Map(location=graph.nodes[start], zoom_start=12, tiles="OpenStreetMap")
for (u, v), c in costs.items():
    if c == math.inf:
        folium.PolyLine([graph.nodes[u], graph.nodes[v]], color="red", weight=5).add_to(m)
    elif scenario == "roadblock" and c > free[(u, v)] + 300:
        folium.PolyLine([graph.nodes[u], graph.nodes[v]], color="orange", weight=7).add_to(m)

for name, (lat, lon) in STOPS.items():
    folium.CircleMarker((lat, lon), radius=5, color="#444444", fill=True, tooltip=name).add_to(m)

route = results[show].path
if route:
    folium.PolyLine([graph.nodes[n] for n in route], color="blue", weight=5).add_to(m)
folium.Marker(graph.nodes[start], tooltip="Start", icon=folium.Icon(color="green")).add_to(m)
folium.Marker(graph.nodes[goal], tooltip="Destination", icon=folium.Icon(color="black")).add_to(m)

left, right = st.columns([3, 2])
with left:
    if CLICK in (origin, destination):
        st.write("Click the map to set the start, then the destination.")
    out = st_folium(m, height=540, use_container_width=True, key="map")
with right:
    st.subheader("Comparison")
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    ucs, ast = results["UCS (Dijkstra)"], results["A*"]
    if ast.cost != math.inf:
        saving = 100 * (1 - ast.nodes_expanded / max(ucs.nodes_expanded, 1))
        st.metric("Fewer nodes expanded by A* vs Dijkstra", f"{saving:.0f}%")
        if usual.cost != math.inf:
            st.metric("Time saved vs usual route", f"{(usual.cost - ast.cost) / 60:.1f} min")

click = (out or {}).get("last_clicked")
if CLICK in (origin, destination) and click and click != st.session_state.get("last_click"):
    st.session_state["last_click"] = click
    node = graph.nearest_node(click["lat"], click["lng"])
    if origin == CLICK and (destination != CLICK or st.session_state.get("next") != "goal"):
        st.session_state["click_start"] = node
        st.session_state["next"] = "goal"
    else:
        st.session_state["click_goal"] = node
        st.session_state["next"] = "start"
    st.rerun()
