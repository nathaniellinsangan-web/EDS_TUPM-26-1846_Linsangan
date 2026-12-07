"""Every analysis setting lives here so the dashboard and the paper use identical definitions."""

PROFILE_MIN = 61          # approved unique filter: profile_id 61 to 81 (inclusive)
PROFILE_MAX = 81
SAMPLING_HZ = 2.0         # dataset documentation: 2 Hz; elapsed time is DERIVED from row order
LOW_QUANTILE = 0.25       # low-load group  : i_s <= 25th percentile of the cleaned subset
HIGH_QUANTILE = 0.75      # high-load group : i_s >= 75th percentile of the cleaned subset
IQR_K = 1.5               # outlier rule: outside [Q1 - 1.5*IQR, Q3 + 1.5*IQR]
DDOF = 1                  # sample variance / standard deviation (n - 1 denominator)
TEMP_VALID_RANGE = (-40.0, 200.0)   # physical plausibility bounds (deg C) for invalid-value flags

REQUIRED_COLUMNS = [
    "u_q", "coolant", "stator_winding", "u_d", "stator_tooth", "motor_speed",
    "i_d", "i_q", "pm", "stator_yoke", "ambient", "torque", "profile_id",
]
TEMP_COLUMNS = ["coolant", "stator_winding", "stator_tooth", "stator_yoke", "pm", "ambient"]

UNITS = {
    "u_q": "V", "u_d": "V", "i_d": "A", "i_q": "A", "i_s": "A",
    "motor_speed": "rpm", "torque": "N.m",
    "coolant": "degC", "ambient": "degC", "stator_winding": "degC",
    "stator_tooth": "degC", "stator_yoke": "degC", "pm": "degC",
    "profile_id": "-", "elapsed_s": "s",
}

DATASET = {
    "name": "Electric Motor Temperature",
    "provider": "Paderborn University (uploaded to Kaggle by wkirgsn)",
    "url": "https://www.kaggle.com/datasets/wkirgsn/electric-motor-temperature",
    "file": "measures_v2.csv",
    "license": "CC BY-SA 4.0",
}

CORRELATION_PAIRS = [
    ("i_s", "stator_winding"),
    ("i_s", "pm"),
    ("coolant", "stator_winding"),
    ("motor_speed", "stator_winding"),
]
