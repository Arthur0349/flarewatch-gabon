"""rule-v3 on nights it was not designed on, April 2022 to June 2024. Protocol: docs/RULE_V3.md (public before the download).

    PYTHONPATH=src:analysis python analysis/rule_v3_test.py --check   # are all files there? shows no result
    PYTHONPATH=src:analysis python analysis/rule_v3_test.py           # the single scoring run

Runs on the computer that holds the licensed files. The result stays in data/raw/ (not committed): it holds alarm dates.
"""
import argparse
import hashlib
import sys
from datetime import datetime, timezone

import nightfire_backtest as b
import numpy as np
import pandas as pd
from sklearn.neighbors import BallTree

from flarewatch import rule_v2, rule_v3, vnf
from flarewatch.config import DATA

FIRST, SCORE_FROM, LAST = pd.Timestamp("2022-04-06"), pd.Timestamp("2022-09-01"), pd.Timestamp("2024-06-30")
SAT = ("j01", "N20")
EVENTS = DATA / "reference" / "rule_v3_events.csv"
SITES = DATA / "raw" / "rule_v3_sites.csv"                     # from EOG's catalog: local, fixed by its hash
SITES_SHA256 = "4eafc209931a916649364eba3b42fa06ff213d46be9ed5d32864513af329bcdb"
RESULT = DATA / "raw" / "rule_v3_result.txt"
BOXES = {"Nigeria": ((3.0, 6.0), (4.0, 8.6)), "Angola": ((-8.5, -4.3), (10.5, 13.5))}   # lat, lon
ETAME = 1281                                                   # former Etame ship; rule-v2 joins it to C01 (M'Bya)
GABON = {"C28": ("Dussafu", "scored"), "ETAME": ("Etame", "info"), "C25": ("", "out"), "X05": ("", "out")}   # two neighbours out
MIN_OBSERVABLE, MIN_CAUGHT, MAX_P, MAX_RATIO = 6, 0.5, 0.05, 0.5


# ---------------------------------------------------------------- files
def planned() -> set:
    return set(pd.date_range(FIRST, LAST))


def check(raw=None) -> tuple[list, list]:
    """(nights neither held nor marked absent, nights marked absent)."""
    raw = raw or rule_v2.RAW
    meta = [vnf.parse_name(p) for p in raw.glob("VNF_*") if vnf.NAME.search(p.name)]
    held = {m["night"] for m in meta if m["satellite"] == SAT[1]} & planned()
    f = raw / "absent_on_eog.txt"
    marked = {pd.Timestamp(k[4:]) for k in (f.read_text().split() if f.exists() else []) if k.startswith(SAT[0])}
    absent = (marked & planned()) - held
    return sorted(planned() - held - absent), sorted(absent)


def sites() -> dict:
    """{area: site_id, lat, lon, unit, field, role}. role: scored, info (reported, does not decide), out, or empty (compared)."""
    if hashlib.sha256(SITES.read_bytes()).hexdigest() != SITES_SHA256:
        raise SystemExit(f"{SITES.name} is not the list fixed in the protocol.")
    s = pd.read_csv(SITES, keep_default_na=False)
    out = {a: s[s.area == a].reset_index(drop=True) for a in BOXES}
    g = rule_v2.sites()
    g["unit"] = g.unit.where(g.complex != "C25", "C25").where(g.site_id != ETAME, "ETAME")
    g["field"], g["role"] = (g.unit.map({u: v[i] for u, v in GABON.items()}).fillna("") for i in (0, 1))
    return {**out, "Gabon": g}


def load(s: dict, raw=None, match_km=1.0) -> tuple[dict, pd.DataFrame]:
    """{area: detections on its sites, with temp_k}, and the passes. Only the planned nights are read."""
    raw = raw or rule_v2.RAW
    files = [(p, vnf.parse_name(p)) for p in sorted(raw.glob("VNF_*")) if vnf.NAME.search(p.name)]
    files = [(p, m) for p, m in files if m["satellite"] == SAT[1] and FIRST <= m["night"] <= LAST]
    got, passes = {a: [] for a in s}, []
    for p, m in files:
        pid = f"{m['night']:%Y-%m-%d}_{m['satellite']}"
        passes.append((m["night"], m["satellite"], pid))
        d = vnf.read_file(p)                                   # cut to the Gabon region, as in rule-v2
        d = vnf.match(d) if len(d) else d.assign(site_id=-1, in_gabon=False)
        got["Gabon"].append(d.loc[d.in_gabon.astype(bool), ["site_id", "temp_k"]].assign(date=m["night"], pass_id=pid))
        c = {k: v[1 if m["version"] >= 40 else 0] for k, v in vnf.COLUMNS.items() if k in ("lat", "lon", "temp_k")}
        d = pd.read_csv(p, usecols=list(c.values()), low_memory=False).rename(columns={v: k for k, v in c.items()})
        d = d.apply(pd.to_numeric, errors="coerce").astype(float).replace(vnf.FILL, np.nan)
        for a, (la, lo) in BOXES.items():
            x = d[d.lat.between(*la) & d.lon.between(*lo)]
            if len(x):
                dist, i = BallTree(np.radians(s[a][["lat", "lon"]]), metric="haversine").query(np.radians(x[["lat", "lon"]]), k=1)
                x = x.assign(site_id=s[a].site_id.to_numpy()[i[:, 0]])[dist[:, 0] * 6371.0 <= match_km]
                got[a].append(x[["site_id", "temp_k"]].assign(date=m["night"], pass_id=pid))
    empty = pd.DataFrame(columns=["site_id", "temp_k", "date", "pass_id"])
    dets = {a: pd.concat(v, ignore_index=True) if v else empty for a, v in got.items()}
    dets = {a: d[d.site_id.isin(s[a].site_id)] for a, d in dets.items()}
    return dets, pd.DataFrame(passes, columns=["date", "satellite", "pass_id"])


def runs(dets, passes, s, rule) -> dict:
    """{area: (drop episodes, testable days)} for 'rule-v2' or 'rule-v3'."""
    out = {}
    for a, d in dets.items():
        if rule == rule_v3.RULE:
            d = d[d.temp_k >= rule_v3.MIN_TEMP_K]
        d = d[["site_id", "pass_id", "date"]].drop_duplicates()
        if rule == rule_v3.RULE:
            cl, e = rule_v3.run(d, passes, s[a])
        else:
            cl, _, e = rule_v2.run(d, passes, s[a])
        out[a] = (e[e.kind == "drop"].reset_index(drop=True), b.testable_days(cl))
    return out


# ---------------------------------------------------------------- scoring
def units(s, *roles) -> set:
    return set(s[s.role.isin(roles)].unit)


def control_rate(r, s) -> tuple[int, int]:
    """Drops and testable days on the compared flares, over the scored period."""
    n = [0, 0]
    for a, pair in r.items():
        ok = units(s[a], "")
        for j, (frame, col) in enumerate(zip(pair, ("start", "date"))):
            n[j] += int((frame.unit.isin(ok) & frame[col].between(SCORE_FROM, LAST)).sum()) if len(frame) else 0
    return tuple(n)


def score(events, r3, r2, s) -> dict:
    """events: area, field, start, end, role. r3, r2: runs() of each rule. s: sites()."""
    rows, matched = [], set()
    for e in events.itertuples():
        drops, days = r3[e.area]
        unit = s[e.area].loc[s[e.area].field == e.field, "unit"].iloc[0]
        hit = b.in_window(drops[drops.unit == unit], "start", e)
        seen = len(b.in_window(days[days.unit == unit], "date", e)) > 0
        ctl = set(b.in_window(days, "date", e).unit) & units(s[e.area], "")
        n = len(set(b.in_window(drops, "start", e).unit) & ctl)
        rows.append({"field": e.field, "area": e.area, "start": e.start.date(), "end": e.end.date(), "role": e.role,
                     "observable": seen, "caught": bool(seen and len(hit)),
                     "first_alarm": hit.start.min().date() if seen and len(hit) else None,
                     "control": f"{n}/{len(ctl)}", "chance": (n + 1) / (len(ctl) + 2)})
        if seen and e.role == "scored":
            matched |= {(e.area, i) for i in hit.index}
    t = pd.DataFrame(rows)
    o = t[t.observable & (t.role == "scored")]
    caught = int(o.caught.sum())
    p = b.tail(o.chance, caught) if len(o) else 1.0
    alarms = sum(int((d.unit.isin(units(s[a], "scored")) & d.start.between(SCORE_FROM, LAST)).sum()) for a, (d, _) in r3.items() if len(d))
    (d3, t3), (d2, t2) = control_rate(r3, s), control_rate(r2, s)
    ratio = (d3 / t3) / (d2 / t2) if t3 and d2 else float("nan")
    marks = (caught >= MIN_CAUGHT * len(o), p < MAX_P, ratio <= MAX_RATIO)
    v = "INCONCLUSIVE: too few observable stops" if len(o) < MIN_OBSERVABLE else "PASS" if all(marks) else "FAIL"
    return {"table": t, "observable": len(o), "caught": caught, "expected": float(o.chance.sum()), "p": p, "alarms": alarms,
            "matched": len(matched), "v3": (d3, t3), "v2": (d2, t2), "ratio": ratio, "marks": marks, "verdict": v}


def report(r) -> str:
    ok = ["yes" if m else "NO" for m in r["marks"]]
    return "\n".join([
        f"== rule-v3: {r['verdict']}", r["table"].assign(chance=r["table"].chance.round(2)).to_string(index=False),
        f"1. caught {r['caught']} of {r['observable']} observable stops, at least half: {ok[0]}",
        f"2. by chance {r['expected']:.1f}, p = {r['p']:.4f}, under {MAX_P}: {ok[1]}",
        "3. drops per 1,000 testable days on the compared flares: " + ", ".join(
            f"{k} {1000 * d / max(n, 1):.2f} ({d} in {n})" for k, (d, n) in (("rule-v3", r["v3"]), ("rule-v2", r["v2"])))
        + f"; ratio {r['ratio']:.2f}, at most {MAX_RATIO}: {ok[2]}",
        f"For information: {r['alarms']} drop alarms on the scored fields, {r['matched']} matching a stop.", ""])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="count the files only; shows no result")
    a = ap.parse_args(argv)
    s = sites()
    missing, absent = check()
    print(f"Planned {len(planned())} files: {len(planned()) - len(missing) - len(absent)} held, {len(absent)} marked absent, "
          f"{len(missing)} still to download.")
    if a.check or missing:
        print("Not ready: nothing was scored." if missing else "Ready to score.")
        return 1 if missing else 0
    if RESULT.exists():
        print(f"Already scored once: see {RESULT}. The protocol allows one run.")
        return 1
    dets, passes = load(s)
    r3, r2 = (runs(dets, passes, s, k) for k in (rule_v3.RULE, rule_v2.RULE))
    text = f"rule-v3 test, scored {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. Private: holds alarm dates.\n\n"
    text += report(score(pd.read_csv(EVENTS, parse_dates=["start", "end"]), r3, r2, s))
    RESULT.write_text(text)
    print(text + f"Saved in {RESULT} (not committed).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
