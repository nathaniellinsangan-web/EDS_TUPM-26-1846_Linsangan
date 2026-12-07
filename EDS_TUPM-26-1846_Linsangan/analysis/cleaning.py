"""Stages 3-4: apply the approved unique filter, then clean."""
import numpy as np

from .config import REQUIRED_COLUMNS, SAMPLING_HZ, TEMP_COLUMNS, TEMP_VALID_RANGE


def filter_profiles(df, lo, hi):
    """Stage 3 - keep profile_id in [lo, hi] and derive elapsed time.

    Elapsed time = row position within each profile / sampling rate. This assumes
    rows are stored in time order, as described by the dataset; it is a derived
    variable, not a measured timestamp.
    """
    sub = df.loc[df["profile_id"].between(lo, hi)].copy()
    if sub.empty:
        raise ValueError(f"No rows found for profile_id {lo} to {hi}.")
    sub["elapsed_s"] = sub.groupby("profile_id").cumcount() / SAMPLING_HZ
    sub["profile_id"] = sub["profile_id"].astype(int)
    return sub


def clean(sub):
    """Stage 4 - missing values, duplicates, invalid values (in that order).

    * Missing: rows with any missing analysis field are dropped. Sensor values are
      not imputed, so no invented observations enter the statistics.
    * Duplicates: rows identical in every measured column are removed (first kept).
    * Invalid: rows with a non-finite value or a temperature outside the physical
      plausibility range are excluded and counted.
    * Outliers are NOT removed here; they are flagged later by the IQR rule.
    """
    report = {"rows_in": int(len(sub))}
    cols = REQUIRED_COLUMNS + ["i_s"]

    missing = sub[cols].isna().any(axis=1)
    report["missing_removed"] = int(missing.sum())
    df = sub.loc[~missing]

    dup = df.duplicated(subset=REQUIRED_COLUMNS, keep="first")
    report["duplicates_removed"] = int(dup.sum())
    df = df.loc[~dup]

    lo, hi = TEMP_VALID_RANGE
    bad_temp = ((df[TEMP_COLUMNS] < lo) | (df[TEMP_COLUMNS] > hi)).any(axis=1)
    not_finite = ~np.isfinite(df[cols].to_numpy(dtype=float)).all(axis=1)
    invalid = bad_temp | not_finite
    report["invalid_removed"] = int(invalid.sum())
    df = df.loc[~invalid]

    if len(df) < 2:
        raise ValueError("Fewer than two valid observations remain after cleaning.")
    report["final_rows"] = int(len(df))
    return df.reset_index(drop=True), report
