import os

import matplotlib.pyplot as plt
import pandas as pd

HERE = os.path.dirname(__file__)
FIG_DIR = os.path.join(HERE, "..", "paper", "figures")
os.makedirs(FIG_DIR, exist_ok=True)

df = pd.read_csv(os.path.join(HERE, "results.csv"))
found = df[df["route_found"]]
scenarios = list(dict.fromkeys(df["scenario"]))
LABELS = {"free_flow": "Free flow", "morning_rush": "Morning rush", "evening_rush": "Evening rush",
          "roadblock": "Roadblock", "flood": "Flood"}

live_algos = [a for a in dict.fromkeys(df["algorithm"]) if not a.startswith("Static")]
means = found.groupby(["scenario", "algorithm"])["nodes_expanded"].mean().unstack()[live_algos]
means = means.loc[scenarios].rename(index=LABELS)
ax = means.plot(kind="bar", figsize=(8, 4.4), width=0.8)
ax.set_ylabel("Nodes expanded (average)")
ax.set_xlabel("")
ax.set_title("Search effort by algorithm and scenario")
ax.tick_params(axis="x", rotation=0)
ax.set_ylim(0, means.values.max() * 1.25)
ax.legend(frameon=False, ncol=3, loc="upper center")
plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, "nodes_expanded.png"), dpi=200)
plt.close()

pick = found[found["algorithm"].isin(["A*", "Static A* (no live data)"])]
tt = pick.groupby(["scenario", "algorithm"])["travel_min"].mean().unstack().loc[scenarios]
blocked = (~df[(df["scenario"] == "flood") & df["algorithm"].str.startswith("Static")]["route_found"]).sum()
flood_pairs = (df["scenario"] == "flood").sum() // df["algorithm"].nunique()
tt = tt.rename(index=LABELS)
ax = tt.plot(kind="bar", figsize=(8, 4.4), width=0.7, color=["#1f77b4", "#bbbbbb"])
ax.annotate(f"{blocked} of {flood_pairs} static\nroutes hit a flood", xy=(4.17, tt.iloc[4, 1]),
            xytext=(4.0, 45), ha="center", fontsize=9, arrowprops=dict(arrowstyle="->", color="#555555"))
ax.set_ylabel("Travel time (minutes, average)")
ax.set_xlabel("")
ax.set_title("Travel time with and without live delay data")
ax.tick_params(axis="x", rotation=0)
ax.legend(frameon=False)
plt.tight_layout()
plt.savefig(os.path.join(FIG_DIR, "live_vs_static.png"), dpi=200)
plt.close()

sweep_path = os.path.join(HERE, "epsilon_sweep.csv")
if os.path.exists(sweep_path):
    sw = pd.read_csv(sweep_path).groupby("epsilon").mean(numeric_only=True)
    fig, ax1 = plt.subplots(figsize=(7, 4))
    ax1.plot(sw.index, sw["nodes_expanded"], marker="o", color="#1f77b4")
    ax1.set_xlabel("epsilon")
    ax1.set_ylabel("Nodes expanded (average)", color="#1f77b4")
    ax2 = ax1.twinx()
    ax2.plot(sw.index, sw["slower_than_best_pct"], marker="s", color="#d62728")
    ax2.set_ylabel("Route slower than best (%)", color="#d62728")
    ax1.set_title("Weighted A*: search effort vs route quality (morning rush)")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "epsilon_tradeoff.png"), dpi=200)
    plt.close(fig)


commute_path = os.path.join(HERE, "daily_commute.csv")
if os.path.exists(commute_path):
    cm = pd.read_csv(commute_path)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(cm["hour"], cm["usual_route_min"], marker="o", color="#999999", label="Usual route (car)")
    ax.plot(cm["hour"], cm["live_route_min"], marker="o", color="#1f77b4", label="Planned route (A*, car)")
    if "brt_route_min" in cm:
        ax.plot(cm["hour"], cm["brt_route_min"], marker="s", linestyle="--", color="#2e9e6b", label="BRT bus (no waiting time)")
    ax.set_xticks(cm["hour"])
    ax.set_xlabel("Departure hour")
    ax.set_ylabel("Travel time (minutes)")
    ax.set_title("Ikorodu Garage to Maryland by departure time")
    ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, -0.2))
    fig.tight_layout()
    fig.savefig(os.path.join(FIG_DIR, "daily_commute.png"), dpi=200)
    plt.close(fig)

print(f"Charts saved in {os.path.abspath(FIG_DIR)}")
