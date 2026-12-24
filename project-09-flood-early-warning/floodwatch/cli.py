import argparse

from .model import assess_city, places


def main():
    ap = argparse.ArgumentParser(description="Ward flood risk from a Bayesian network")
    ap.add_argument("--city", choices=sorted(places()), default="lagos")
    ap.add_argument("--rain", type=float, help="rainfall in the last 24 hours, mm")
    ap.add_argument("--wet-days", type=int, help="days with rain in the last 3 days")
    ap.add_argument("--tide", choices=["normal", "high"], default="normal")
    ap.add_argument("--river", choices=["unknown", "normal", "near", "above"], default="unknown",
                    help="river report for wards with no gauge")
    ap.add_argument("--ward", help="show the reasons for one ward")
    a = ap.parse_args()
    cond = {"rain_mm": a.rain, "wet_days": a.wet_days, "tide": a.tide, "river_report": a.river}
    rows = assess_city(a.city, cond)
    for r in rows:
        print(f"{r['name']:22s} {r['risk'] * 100:5.1f}%  {r['level']}")
    if a.ward:
        r = next(x for x in rows if x["id"] == a.ward)
        print(f"\n{r['name']}: {r['risk'] * 100:.1f}% ({r['level']})")
        for c in r["causes"]:
            print(f"  {c['var']:8s} {c['state']:9s} +{c['points']} points")
        print(f"  with cleared drains: {r['if_cleared'] * 100:.1f}%")
        if r["unknown"]:
            print("  not observed:", ", ".join(r["unknown"]))


if __name__ == "__main__":
    main()
