"""Cloud pilot: does the VIIRS cloud mask predict whether a steady flare is seen, better than rule-v1's proxy?

Reads data/processed/cloud_sites.csv.gz (python -m flarewatch.clouds) and rule-v1's FIRMS history, on NOAA-20
passes only (the cloud mask and the detections then come from the same overpass). Writes docs/CLOUDS_PILOT.md.

"Steady" units are those seen on at least 40% of the passes the proxy calls clear over the pilot period (rule-v1's
own p_on): for them, a miss on a truly clear night is rare, so how well each method separates seen from unseen
nights measures how well it reads visibility. Exploratory: no rule is changed by this script.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from flarewatch import clouds, eog_monthly, live, nightly  # noqa: E402


def auc(score, y) -> float:
    """Probability that a seen night scores higher than an unseen one (ties count half)."""
    score, y = np.asarray(score, float), np.asarray(y, bool)
    pos, neg = score[y], score[~y]
    if len(pos) == 0 or len(neg) == 0:
        return np.nan
    order = np.argsort(np.r_[pos, neg], kind="mergesort")
    ranks = np.empty(len(order))
    vals = np.r_[pos, neg][order]
    i = 0
    while i < len(vals):  # average ranks over ties
        j = i
        while j + 1 < len(vals) and vals[j + 1] == vals[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2 + 1
        i = j + 1
    return (ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg))


def build(cloud: pd.DataFrame, det: pd.DataFrame, passes: pd.DataFrame) -> pd.DataFrame:
    """One row per (unit, NOAA-20 night): seen in FIRMS, proxy clear, mean ring cloud values over the unit's sites."""
    s = eog_monthly.sites()
    s = s.assign(unit=s.complex.astype(str).replace(nightly.MERGE))
    c = cloud[cloud.satellite == "N20"].merge(s[["site_id", "unit"]], on="site_id")
    c = c.groupby(["unit", "date"])[["ring_conf_clear", "ring_clear", "ring_csc"]].mean().reset_index()
    p = passes[passes.satellite.astype(str).str.contains("20")][["pass_id", "date", "satellite"]].drop_duplicates("pass_id")
    d = det.merge(s[["site_id", "unit"]], on="site_id")
    seen = d[d.pass_id.isin(p.pass_id)].groupby(["unit", "date"]).size().gt(0).rename("seen")
    cl = nightly.field_passes(det, passes[["pass_id", "date", "satellite"]].drop_duplicates("pass_id"))
    cl = cl[cl.satellite.astype(str).str.contains("20")]
    proxy = cl.assign(proxy_clear=True).set_index(["unit", "date"]).proxy_clear
    out = c.set_index(["unit", "date"]).join(seen).join(proxy)
    out["seen"] = out.seen.fillna(False).astype(bool)
    out["proxy_clear"] = out.proxy_clear.fillna(False).astype(bool)
    return out.reset_index()


def report(t: pd.DataFrame) -> str:
    rate = t[t.proxy_clear].groupby("unit").seen.mean()
    steady = rate[rate >= 0.4].index
    st = t[t.unit.isin(steady)]
    lines = [f"# Cloud pilot ({t.date.min():%d %b %Y} to {t.date.max():%d %b %Y}, NOAA-20)", "",
             f"{t.date.nunique()} nights, {len(steady)} steady units "
             f"({', '.join(nightly.NAMES.get(u, u) for u in steady)}), {len(st)} unit-nights.", "",
             "## How well each method separates nights the flare was seen from nights it was not",
             "AUC: 0.5 is chance, 1.0 is perfect.", "",
             "| Method | AUC |", "| --- | --- |",
             f"| rule-v1 proxy (clear or not) | {auc(st.proxy_clear, st.seen):.2f} |",
             f"| Cloud mask: share of confident-clear pixels in the ring | {auc(st.ring_conf_clear, st.seen):.2f} |",
             f"| Cloud mask: share of clear pixels in the ring | {auc(st.ring_clear, st.seen):.2f} |",
             f"| Cloud mask: mean clear-sky confidence in the ring | {auc(st.ring_csc, st.seen):.2f} |", "",
             "## Detection rate of steady flares by clear-sky confidence", "",
             "| Mean clear-sky confidence in the ring | Unit-nights | Flare seen |", "| --- | --- | --- |"]
    bins = pd.cut(st.ring_csc, [-0.01, 0.1, 0.3, 0.5, 0.7, 0.9, 1.0])
    for b, g in st.groupby(bins, observed=True):
        lines.append(f"| {b} | {len(g)} | {g.seen.mean():.0%} |")
    lines += ["", "Seen on nights the mask calls cloudy (confidence < 0.1): "
              f"{st[st.ring_csc < 0.1].seen.mean():.0%} (a high share means flares shine through cloud the mask counts as "
              "cloud, so the yes/no mask alone would throw away useful nights)."]
    return "\n".join(lines) + "\n"


def main():
    if not clouds.OUT.exists():
        sys.exit("No cloud data yet: run python -m flarewatch.clouds first.")
    cloud = pd.read_csv(clouds.OUT, parse_dates=["granule_start", "date"])
    det, passes = live.load_history()
    t = build(cloud, det, passes)
    text = report(t)
    (ROOT / "docs" / "CLOUDS_PILOT.md").write_text(text)
    print(text)


if __name__ == "__main__":
    main()
