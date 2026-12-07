"""Stage 5: statistics computed with NumPy on the cleaned, filtered subset.

Conventions: variance and standard deviation are SAMPLE statistics (ddof=1).
Skewness is the population moment coefficient g1 = m3 / m2^1.5. Quartiles use
NumPy's default linear interpolation. Constant variables give NaN, never 0.
"""
import numpy as np
import pandas as pd

from .config import DDOF, HIGH_QUANTILE, IQR_K, LOW_QUANTILE, UNITS


def _values(df, col):
    x = df[col].to_numpy(dtype=float)
    if x.size < 2:
        raise ValueError(f"Not enough observations in '{col}' (n = {x.size}).")
    return x


def skewness(x):
    d = x - np.mean(x)
    m2 = np.mean(d ** 2)
    if m2 == 0:
        return float("nan")
    return float(np.mean(d ** 3) / m2 ** 1.5)


def descriptive(df, cols):
    rows = []
    for c in cols:
        x = _values(df, c)
        mean, median = float(np.mean(x)), float(np.median(x))
        rows.append({
            "variable": c, "unit": UNITS[c], "count": int(x.size),
            "mean": mean, "median": median,
            "std": float(np.std(x, ddof=DDOF)),
            "variance": float(np.var(x, ddof=DDOF)),
            "variance_unit": f"({UNITS[c]})^2",
            "mean_minus_median": mean - median,
        })
    return pd.DataFrame(rows)


def distribution(df, cols):
    rows = []
    for c in cols:
        x = _values(df, c)
        q1, q3 = np.percentile(x, [25, 75])
        rows.append({
            "variable": c, "unit": UNITS[c], "skewness": skewness(x),
            "min": float(np.min(x)), "max": float(np.max(x)),
            "range": float(np.ptp(x)), "q1": float(q1), "q3": float(q3),
            "iqr": float(q3 - q1),
        })
    return pd.DataFrame(rows)


def outliers(df, cols):
    """IQR rule: flag values outside [Q1 - k*IQR, Q3 + k*IQR]. Flags only; nothing is removed."""
    rows, masks = [], {}
    for c in cols:
        x = _values(df, c)
        q1, q3 = np.percentile(x, [25, 75])
        iqr = q3 - q1
        lo, hi = q1 - IQR_K * iqr, q3 + IQR_K * iqr
        below, above = x < lo, x > hi
        masks[c] = below | above
        rows.append({
            "variable": c, "unit": UNITS[c], "lower_fence": float(lo), "upper_fence": float(hi),
            "flagged_below": int(below.sum()), "flagged_above": int(above.sum()),
            "flagged_total": int((below | above).sum()),
            "flagged_percent": float(100.0 * (below | above).mean()),
        })
    return pd.DataFrame(rows), masks


def _pearson(x, y):
    if np.std(x) == 0 or np.std(y) == 0:
        return float("nan")  # constant variable: coefficient is undefined
    return float(np.corrcoef(x, y)[0, 1])


def correlation(df, pairs):
    rows = []
    for a, b in pairs:
        x, y = _values(df, a), _values(df, b)
        pear = _pearson(x, y)
        spear = _pearson(pd.Series(x).rank().to_numpy(), pd.Series(y).rank().to_numpy())
        rows.append({
            "variable_x": a, "variable_y": b, "n": int(x.size),
            "pearson_r": pear, "spearman_rho": spear,
            "note": "undefined: a variable is constant" if np.isnan(pear) else "",
        })
    return pd.DataFrame(rows)


def assign_groups(df):
    """Low/high-load groups from quartiles of i_s in the cleaned subset."""
    s = _values(df, "i_s")
    low_cut = float(np.quantile(s, LOW_QUANTILE))
    high_cut = float(np.quantile(s, HIGH_QUANTILE))
    if not low_cut < high_cut:
        raise ValueError("The i_s quartile cut-offs coincide; load groups cannot be separated.")
    return s <= low_cut, s >= high_cut, low_cut, high_cut


def compare_groups(df, low, high, cols):
    rows = []
    for name, mask in (("low-load", low), ("high-load", high)):
        for c in cols:
            x = df.loc[mask, c].to_numpy(dtype=float)
            if x.size < 2:
                raise ValueError(f"Group '{name}' has fewer than two observations.")
            q1, q3 = np.percentile(x, [25, 75])
            rows.append({
                "group": name, "variable": c, "unit": UNITS[c], "n": int(x.size),
                "mean": float(np.mean(x)), "median": float(np.median(x)),
                "std": float(np.std(x, ddof=DDOF)), "variance": float(np.var(x, ddof=DDOF)),
                "iqr": float(q3 - q1),
            })
    return pd.DataFrame(rows)
