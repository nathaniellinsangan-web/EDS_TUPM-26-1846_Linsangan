"""Plain-language findings generated from the computed numbers (nothing is hard-coded)."""
import math


def _by_var(df, key="variable"):
    return {r[key]: r for r in df.to_dict("records")}


def strength(r):
    if r is None or math.isnan(r):
        return "undefined"
    a = abs(r)
    for limit, word in ((0.2, "very weak"), (0.4, "weak"), (0.6, "moderate"), (0.8, "strong")):
        if a < limit:
            return word
    return "very strong"


def skew_word(g):
    if math.isnan(g):
        return "undefined (constant variable)"
    a = abs(g)
    side = "right (hot-side)" if g > 0 else "left (cold-side)"
    if a < 0.5:
        return "roughly symmetric"
    return f"{'moderately' if a < 1 else 'strongly'} skewed to the {side}"


def build(desc, dist, outl, corr, groups, low_cut, high_cut):
    d, s, o = _by_var(desc), _by_var(dist), _by_var(outl)
    w, p = d["stator_winding"], d["pm"]
    out = {}

    gap = w["mean_minus_median"]
    if abs(gap) < 0.1 * w["std"]:
        gap_txt = "The winding mean and median are close, so extreme values do not pull the average much."
    else:
        gap_txt = (f"The winding mean is {abs(gap):.1f} \u00b0C {'above' if gap > 0 else 'below'} the median, "
                   f"which points to a longer {'hot' if gap > 0 else 'cold'}-side tail.")
    out["descriptive"] = (
        f"Stator winding temperature averages {w['mean']:.1f} \u00b0C (median {w['median']:.1f} \u00b0C, "
        f"SD {w['std']:.1f} \u00b0C, n = {w['count']:,}); permanent-magnet temperature averages "
        f"{p['mean']:.1f} \u00b0C (median {p['median']:.1f} \u00b0C, SD {p['std']:.1f} \u00b0C). {gap_txt} "
        f"Variance is in squared units, (\u00b0C)\u00b2; standard deviation is in \u00b0C.")

    sw = s["stator_winding"]
    spread = "wide" if sw["range"] > 4 * sw["iqr"] else "moderate"
    out["distribution"] = (
        f"Winding temperature is {skew_word(sw['skewness'])} (skewness {sw['skewness']:.2f}). Its middle half "
        f"spans {sw['iqr']:.1f} \u00b0C while the full range is {sw['range']:.1f} \u00b0C, a {spread} gap "
        f"between typical and extreme values.")

    ow = o["stator_winding"]
    out["outliers"] = (
        f"The IQR rule flags {ow['flagged_total']:,} winding observations ({ow['flagged_percent']:.2f}%): "
        f"{ow['flagged_above']:,} above {ow['upper_fence']:.1f} \u00b0C and {ow['flagged_below']:,} below "
        f"{ow['lower_fence']:.1f} \u00b0C. They are kept in the data. A flag is a statistical signal, not a "
        f"confirmed fault: it may reflect a demanding operating event, a measurement issue, or valid variation.")

    row = next(r for r in corr.to_dict("records") if r["variable_x"] == "i_s" and r["variable_y"] == "stator_winding")
    r_, rho = row["pearson_r"], row["spearman_rho"]
    if math.isnan(r_):
        out["correlation"] = "The correlation is undefined because one variable is constant."
    else:
        direction = "positive" if r_ > 0 else "negative"
        out["correlation"] = (
            f"Current magnitude and winding temperature show a {strength(r_)} {direction} association "
            f"(Pearson r = {r_:.2f}, Spearman \u03c1 = {rho:.2f}, n = {row['n']:,}). Pearson captures linear "
            f"association only; Spearman captures monotonic association. Rows sampled at 2 Hz are not independent, "
            f"and association does not establish that current causes the temperature change.")

    g = {(r["group"], r["variable"]): r for r in groups.to_dict("records")}
    lo, hi = g[("low-load", "stator_winding")], g[("high-load", "stator_winding")]
    diff = hi["mean"] - lo["mean"]
    out["groups"] = (
        f"High-load rows (i_s \u2265 {high_cut:.1f} A, n = {hi['n']:,}) average {hi['mean']:.1f} \u00b0C at the "
        f"winding versus {lo['mean']:.1f} \u00b0C for low-load rows (i_s \u2264 {low_cut:.1f} A, n = {lo['n']:,}), "
        f"a difference of {diff:+.1f} \u00b0C in this sample. Group limits are the 25th and 75th percentiles of i_s in "
        f"the cleaned subset; the comparison is descriptive.")

    out["fig_histogram"] = (
        f"Median winding temperature is {lo['median']:.1f} \u00b0C for low-load and {hi['median']:.1f} \u00b0C for "
        f"high-load rows. Greater separation between the two histograms means a larger load-related shift in winding temperature within this sample.")
    out["fig_boxplot"] = (
        f"The interquartile range is {lo['iqr']:.1f} \u00b0C (low-load) and {hi['iqr']:.1f} \u00b0C (high-load); "
        f"points beyond the whiskers follow the same 1.5\u00d7IQR rule used in the outlier table.")
    out["fig_hexbin"] = (
        f"Darker-to-brighter bins mark where most rows fall. The Spearman \u03c1 of {rho:.2f} summarizes the monotonic "
        f"trend between current magnitude and winding temperature across all {row['n']:,} rows.")
    return out
