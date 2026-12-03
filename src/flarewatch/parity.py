"""NRT vs archive comparison helpers for analysis/parity_check.py (outer joins: nothing missing is dropped)."""
import pandas as pd


def compare_passes(p_nrt: pd.DataFrame, p_sp: pd.DataFrame) -> dict:
    """Satellite passes (date, satellite) present in both pass lists, or in only one."""
    a = set(zip(p_nrt.date, p_nrt.satellite))
    b = set(zip(p_sp.date, p_sp.satellite))
    return {"both": len(a & b), "nrt_only": len(a - b), "archive_only": len(b - a)}


def compare_field_passes(w_nrt: pd.DataFrame, w_sp: pd.DataFrame) -> dict:
    """Clear (pass, field) rows: in both with the same / a different detection, or clear in one version only.

    A row missing from one version means that pass was missing there, or not judged clear for that field.
    """
    m = w_nrt.merge(w_sp, on=["date", "satellite", "unit"], how="outer", suffixes=("_nrt", "_sp"), indicator=True)
    both = m[m._merge == "both"]
    same = int((both.detected_nrt == both.detected_sp).sum())
    return {
        "both": len(both),
        "both_agree": same,
        "both_disagree": len(both) - same,
        "nrt_only": int((m._merge == "left_only").sum()),
        "archive_only": int((m._merge == "right_only").sum()),
        "agreement_all": round(same / len(m), 3) if len(m) else None,  # one-sided rows count as disagreements
        "agreement_matched": round(same / len(both), 3) if len(both) else None,
    }
