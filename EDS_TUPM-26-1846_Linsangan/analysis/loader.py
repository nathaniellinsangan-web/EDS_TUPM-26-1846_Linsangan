"""Stages 1-2: load the approved dataset and standardize numeric fields."""
import os

import numpy as np
import pandas as pd

from .config import REQUIRED_COLUMNS


def load_raw(path):
    """Stage 1 - read the CSV and verify that every required column exists."""
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    df = pd.read_csv(path)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise KeyError(", ".join(missing))
    return df


def standardize(df):
    """Stage 2 - convert every field to numeric, record failures, derive i_s.

    The dataset is already in degC, rpm, A, V and N.m, so no unit conversion is
    applied. Values that cannot be converted become NaN and are counted.
    The original DataFrame is never modified.
    """
    out = df[REQUIRED_COLUMNS].copy()
    failures = {}
    for col in REQUIRED_COLUMNS:
        before = int(out[col].isna().sum())
        out[col] = pd.to_numeric(out[col], errors="coerce")
        failures[col] = int(out[col].isna().sum()) - before
    # Derived estimate (not a measured value): d-q current magnitude.
    out["i_s"] = np.sqrt(out["i_d"] ** 2 + out["i_q"] ** 2)
    return out, failures
