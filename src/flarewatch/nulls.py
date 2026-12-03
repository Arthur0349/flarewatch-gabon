"""Null models for scoring the nightly alarm against random event dates (review 4, Dec 2026).

The alarm itself (`nightly.alarms`, tag rule-v1) is not touched here: these functions only decide where the
"random" copies of the truth events are placed when asking "how often would chance do as well?".

  uniform   any date in the field's active period (the original v3 test, `nightly.permutation`)
  season    same time of year (start day-of-year +/- `jitter` days), a different year
  clear     any date whose scoring window holds about as many clear passes for that field as the real one

Alarms cluster in the Sep-Nov cloud season and so do planned maintenances, so a uniform null understates
how often random events land on an alarm. The two matched nulls correct for that; see docs/RESULTS_v3.md.
"""
import numpy as np
import pandas as pd

from . import nightly


def _clear_window_counts(cl, field, lo, hi, pre, post, dur_days):
    """Clear passes for `field` in [start - pre, start + dur + post] for every candidate start in [lo, hi - dur]."""
    unit = {v: k for k, v in nightly.NAMES.items()}[field]
    days = pd.date_range(lo - pd.Timedelta(days=pre), hi + pd.Timedelta(days=post))
    n = cl[cl.unit == unit].groupby("date").size().reindex(days, fill_value=0).to_numpy()
    c = np.concatenate([[0], np.cumsum(n)])
    span = pre + dur_days + post + 1
    starts = pd.date_range(lo, hi - pd.Timedelta(days=dur_days))
    i = np.arange(len(starts))  # index of (start - pre) in `days`
    return starts, c[i + span] - c[i]


def clear_pools(truth, active, cl, tol=0.25, pre=3, post=21):
    """For each event (index of `truth`): candidate start dates with a similar clear-pass count in the scoring window."""
    pools = {}
    for j, r in truth.iterrows():
        lo, hi = map(pd.Timestamp, active[r.field])
        dur = (r.end - r.start).days
        starts, counts = _clear_window_counts(cl, r.field, lo, hi, pre, post, dur)
        real = _clear_window_counts(cl, r.field, r.start, r.start + pd.Timedelta(days=dur), pre, post, dur)[1][0]
        ok = np.abs(counts - real) <= max(2, tol * real)
        pools[j] = starts[ok] if ok.any() else starts
    return pools


def redate(truth, active, how, rng, pools=None, jitter=15):
    """One random copy of `truth`: same durations, new start dates drawn by the `season` or `clear` rule."""
    t = truth.copy()
    for j, r in truth.iterrows():
        lo, hi = map(pd.Timestamp, active[r.field])
        dur = r.end - r.start
        st = r.start
        if how == "clear":
            st = pools[j][int(rng.integers(0, len(pools[j])))]
        else:
            for _try in range(200):
                y = int(rng.integers(lo.year, hi.year + 1))
                if y == r.start.year:
                    continue
                try:
                    cand = r.start.replace(year=y) + pd.Timedelta(days=int(rng.integers(-jitter, jitter + 1)))
                except ValueError:  # 29 Feb
                    continue
                if cand >= lo and cand + dur <= hi:
                    st = cand
                    break
        t.at[j, "start"], t.at[j, "end"] = st, st + dur
    return t


def matched_permutation(truth, eps, active, how="season", cl=None, n=2000, seed=1, jitter=15, tol=0.25,
                        pre=3, post=21, fields=("Etame", "Dussafu", "Ezanga")):
    """Caught events and alarm precision for `n` random re-datings of `truth` (same durations).

    how="uniform": the original v3 null (`nightly.permutation`).
    how="season":  same start day-of-year +/- jitter, another year inside the active period.
    how="clear":   start drawn among dates whose scoring window has within +/- tol (relative, at least 2 passes)
                   of the real event's clear-pass count for that field; needs the clear-pass table `cl`.
    """
    if how not in ("uniform", "season", "clear"):
        raise ValueError(how)
    if how == "uniform":
        return nightly.permutation(truth, eps, active, n=n, seed=seed)
    if how == "clear" and cl is None:
        raise ValueError("how='clear' needs the clear-pass table cl")
    rng = np.random.default_rng(seed)
    t0 = truth[truth.field.isin(fields)]
    pools = clear_pools(t0, active, cl, tol, pre, post) if how == "clear" else None
    out = []
    for _ in range(n):
        t = redate(t0, active, how, rng, pools, jitter)
        h, _, g, ne, _ = nightly.score(t, eps, fields=fields, pre=pre, post=post)
        out.append((h, g / max(ne, 1)))
    return pd.DataFrame(out, columns=["caught", "precision"])
