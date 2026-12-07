"""Orchestrates the eight processing stages. Independent of Flask routes and authentication."""
import datetime as dt
import json
import os
import time

from . import cleaning, interpret, loader, plots, stats
from .config import (CORRELATION_PAIRS, DATASET, DDOF, HIGH_QUANTILE, IQR_K, LOW_QUANTILE,
                     PROFILE_MAX, PROFILE_MIN, SAMPLING_HZ, TEMP_VALID_RANGE)

STATS_COLS = ["stator_winding", "pm", "i_s"]


def _native(o):
    """JSON helper: NumPy scalars to plain Python."""
    try:
        return o.item()
    except AttributeError:
        raise TypeError(f"Cannot serialise {type(o)}")


def _save(df, path):
    df.to_csv(path, index=False, float_format="%.4f", encoding="utf-8-sig")


def run_pipeline(raw_path, output_dir, cleaned_dir=None):
    """Run stages 1-8 and return the summary dict (also saved as outputs/tables/summary.json)."""
    t_start = time.perf_counter()
    timing, log = {}, []
    cleaned_dir = cleaned_dir or os.path.join(os.path.dirname(os.path.dirname(raw_path)), "cleaned")
    fig_dir = os.path.join(output_dir, "static")
    anim_dir = os.path.join(output_dir, "animations")
    tab_dir = os.path.join(output_dir, "tables")
    for d in (cleaned_dir, fig_dir, anim_dir, tab_dir):
        os.makedirs(d, exist_ok=True)

    def mark(name, t0):
        timing[name] = round(time.perf_counter() - t0, 2)

    # 1 Load
    t0 = time.perf_counter()
    raw = loader.load_raw(raw_path)
    raw_rows, raw_profiles = int(len(raw)), int(raw["profile_id"].nunique())
    log.append({"stage": "1 Load", "operation": "Read CSV and verify the 13 required columns",
                "rows_in": raw_rows, "rows_out": raw_rows})
    mark("load", t0)

    # 2 Standardize
    t0 = time.perf_counter()
    std, failures = loader.standardize(raw)
    del raw  # original file on disk is untouched; free memory
    log.append({"stage": "2 Standardize",
                "operation": f"Numeric conversion ({sum(failures.values())} failures); no unit conversion needed; derived i_s",
                "rows_in": raw_rows, "rows_out": int(len(std))})
    mark("standardize", t0)

    # 3 Filter
    t0 = time.perf_counter()
    sub = cleaning.filter_profiles(std, PROFILE_MIN, PROFILE_MAX)
    n_profiles = int(sub["profile_id"].nunique())
    log.append({"stage": "3 Filter",
                "operation": f"Keep profile_id {PROFILE_MIN} to {PROFILE_MAX} ({n_profiles} profiles present); derive elapsed time",
                "rows_in": raw_rows, "rows_out": int(len(sub))})
    mark("filter", t0)

    # 4 Clean
    t0 = time.perf_counter()
    df, rep = cleaning.clean(sub)
    log.append({"stage": "4 Clean",
                "operation": (f"Missing removed {rep['missing_removed']}; duplicates removed {rep['duplicates_removed']}; "
                              f"invalid removed {rep['invalid_removed']}; outliers flagged, not removed"),
                "rows_in": rep["rows_in"], "rows_out": rep["final_rows"]})
    mark("clean", t0)

    # 5 Analyze
    t0 = time.perf_counter()
    desc = stats.descriptive(df, STATS_COLS)
    dist = stats.distribution(df, STATS_COLS)
    outl, _ = stats.outliers(df, STATS_COLS)
    corr = stats.correlation(df, CORRELATION_PAIRS)
    low, high, low_cut, high_cut = stats.assign_groups(df)
    groups = stats.compare_groups(df, low, high, ["stator_winding", "pm"])
    text = interpret.build(desc, dist, outl, corr, groups, low_cut, high_cut)
    log.append({"stage": "5 Analyze", "operation": "Descriptive, distribution, IQR outliers, correlation, group comparison",
                "rows_in": rep["final_rows"], "rows_out": rep["final_rows"]})
    mark("analyze", t0)

    # 6 Visualize
    t0 = time.perf_counter()
    plots.fig_histogram(df, low, high, os.path.join(fig_dir, "winding_hist_by_group.png"))
    plots.fig_boxplot(df, low, high, os.path.join(fig_dir, "winding_box_by_group.png"))
    plots.fig_hexbin(df, low_cut, high_cut, os.path.join(fig_dir, "current_vs_winding_hexbin.png"))
    longest = int(df["profile_id"].value_counts().idxmax())
    plots.anim_time_series(df, longest, os.path.join(anim_dir, "temperature_time_series.html"))
    profile_ids = sorted(int(p) for p in df["profile_id"].unique())
    plots.anim_profiles(df, profile_ids, low_cut, high_cut, os.path.join(anim_dir, "profiles_scatter.html"))
    log.append({"stage": "6 Visualize", "operation": "3 static PNG graphs and 2 playable HTML animations",
                "rows_in": rep["final_rows"], "rows_out": rep["final_rows"]})
    mark("visualize", t0)

    # 7-8 Present data and Export
    t0 = time.perf_counter()
    import pandas as pd
    _save(desc, os.path.join(tab_dir, "descriptive.csv"))
    _save(dist, os.path.join(tab_dir, "distribution.csv"))
    _save(outl, os.path.join(tab_dir, "outliers.csv"))
    _save(corr, os.path.join(tab_dir, "correlation.csv"))
    _save(groups, os.path.join(tab_dir, "group_comparison.csv"))
    cleaning_tbl = pd.DataFrame([
        {"step": "Rows in file", "rows": raw_rows},
        {"step": f"Rows after filter (profile_id {PROFILE_MIN}-{PROFILE_MAX})", "rows": int(len(sub))},
        {"step": "Missing values removed", "rows": rep["missing_removed"]},
        {"step": "Duplicate rows removed", "rows": rep["duplicates_removed"]},
        {"step": "Invalid values removed", "rows": rep["invalid_removed"]},
        {"step": "Final rows analysed", "rows": rep["final_rows"]},
    ])
    _save(cleaning_tbl, os.path.join(tab_dir, "cleaning_summary.csv"))
    _save(pd.DataFrame(log), os.path.join(tab_dir, "stage_log.csv"))
    preview_cols = ["profile_id", "elapsed_s", "i_s", "stator_winding", "pm", "coolant", "ambient", "motor_speed", "torque"]
    _save(df[preview_cols].head(20), os.path.join(tab_dir, "cleaned_preview.csv"))
    df.to_csv(os.path.join(cleaned_dir, f"cleaned_profiles_{PROFILE_MIN}_{PROFILE_MAX}.csv"), index=False)
    mark("export_tables", t0)
    timing["total"] = round(time.perf_counter() - t_start, 2)

    summary = {
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "dataset": DATASET,
        "filter": {"profile_min": PROFILE_MIN, "profile_max": PROFILE_MAX, "profiles_present": n_profiles,
                   "profile_ids": profile_ids, "applied_at": "Stage 3 (before cleaning)"},
        "rows": {"raw": raw_rows, "raw_profiles": raw_profiles, "after_filter": int(len(sub)),
                 "missing_removed": rep["missing_removed"], "duplicates_removed": rep["duplicates_removed"],
                 "invalid_removed": rep["invalid_removed"], "final_rows": rep["final_rows"],
                 "conversion_failures": failures},
        "groups": {"low_cut": low_cut, "high_cut": high_cut, "n_low": int(low.sum()), "n_high": int(high.sum()),
                   "rule": f"low-load: i_s <= {LOW_QUANTILE:.0%} percentile; high-load: i_s >= {HIGH_QUANTILE:.0%} percentile"},
        "conventions": {"ddof": DDOF, "skewness": "population moment coefficient g1", "iqr_k": IQR_K,
                        "sampling_hz": SAMPLING_HZ, "temp_valid_range_degC": list(TEMP_VALID_RANGE),
                        "elapsed_time": "derived: row position within profile / sampling rate",
                        "i_s": "derived: sqrt(i_d^2 + i_q^2)"},
        "timing_seconds": timing,
        "timing_scope": f"Wall-clock time of run_pipeline() on this machine, reading {raw_rows:,} rows, filtering to {len(sub):,}.",
        "interpretations": text,
        "figures": [
            {"file": "winding_hist_by_group.png", "title": "Winding temperature by load group",
             "question": "Does winding temperature distribution shift between low-load and high-load rows?",
             "finding": text["fig_histogram"]},
            {"file": "winding_box_by_group.png", "title": "Winding temperature spread by load group",
             "question": "How do the median, spread, and flagged extremes compare between the groups?",
             "finding": text["fig_boxplot"]},
            {"file": "current_vs_winding_hexbin.png", "title": "Winding temperature versus current magnitude",
             "question": "How does winding temperature relate to current magnitude across the whole subset?",
             "finding": text["fig_hexbin"]},
        ],
        "animations": [
            {"file": "temperature_time_series.html", "title": f"Temperature reveal, profile {longest}",
             "frame_variable": "Derived elapsed time in minutes (row position / 2 Hz); frames reveal cumulative data on fixed axes.",
             "explains": "Shows how winding and magnet temperatures rise and fall as the profile progresses, and which responds faster."},
            {"file": "profiles_scatter.html", "title": "Winding temperature versus current, profile by profile",
             "frame_variable": "profile_id (one frame per measurement profile; frames are NOT time).",
             "explains": "Shows whether the current-temperature pattern is similar across profiles or specific to some of them."},
        ],
        "stage_log": log,
    }
    with open(os.path.join(tab_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2, default=_native)
    return summary
