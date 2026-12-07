"""Stage 6: three static graphs and two playable animations, all from the cleaned subset."""
import matplotlib

matplotlib.use("Agg")  # no display needed
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FuncAnimation

COLD, HOT, GREY = "#2f7fb8", "#d9402f", "#5a6672"
plt.rcParams["animation.embed_limit"] = 150  # MB, for embedded frames


def _style(ax):
    ax.grid(alpha=0.25)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)


def fig_histogram(df, low, high, path):
    w = df["stator_winding"].to_numpy(dtype=float)
    edges = np.histogram_bin_edges(w, bins=60)
    fig, ax = plt.subplots(figsize=(8, 4.8), dpi=150)
    ax.hist(w[low], bins=edges, color=COLD, alpha=0.65, label=f"Low-load (n = {int(low.sum()):,})")
    ax.hist(w[high], bins=edges, color=HOT, alpha=0.65, label=f"High-load (n = {int(high.sum()):,})")
    ax.axvline(np.median(w[low]), color=COLD, ls="--", lw=1.2)
    ax.axvline(np.median(w[high]), color=HOT, ls="--", lw=1.2)
    ax.set(title="Stator winding temperature by load group",
           xlabel="Stator winding temperature (\u00b0C)", ylabel="Number of rows")
    ax.legend(title="Dashed lines: group medians")
    _style(ax)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def fig_boxplot(df, low, high, path):
    w = df["stator_winding"].to_numpy(dtype=float)
    fig, ax = plt.subplots(figsize=(6.5, 4.8), dpi=150)
    bp = ax.boxplot([w[low], w[high]], whis=1.5, patch_artist=True,
                    flierprops={"marker": ".", "markersize": 2, "alpha": 0.3})
    for patch, color in zip(bp["boxes"], (COLD, HOT)):
        patch.set_facecolor(color); patch.set_alpha(0.65)
    ax.set_xticklabels([f"Low-load\n(n = {int(low.sum()):,})", f"High-load\n(n = {int(high.sum()):,})"])
    ax.set(title="Stator winding temperature spread by load group",
           ylabel="Stator winding temperature (\u00b0C)")
    _style(ax)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def fig_hexbin(df, low_cut, high_cut, path):
    fig, ax = plt.subplots(figsize=(8, 4.8), dpi=150)
    hb = ax.hexbin(df["i_s"], df["stator_winding"], gridsize=70, mincnt=1, bins="log", cmap="inferno")
    ax.axvline(low_cut, color="white", ls="--", lw=1)
    ax.axvline(high_cut, color="white", ls="--", lw=1)
    fig.colorbar(hb, ax=ax, label="Rows per bin (log scale)")
    ax.set(title="Stator winding temperature versus current magnitude",
           xlabel="Current magnitude i_s = sqrt(i_d\u00b2 + i_q\u00b2) (A)",
           ylabel="Stator winding temperature (\u00b0C)")
    ax.text(0.01, 0.98, "Dashed lines: 25th and 75th percentile of i_s", transform=ax.transAxes,
            va="top", color="white", fontsize=8)
    fig.tight_layout(); fig.savefig(path); plt.close(fig)


def _write_html(anim, path, title):
    body = anim.to_jshtml(fps=6, embed_frames=True, default_mode="loop")
    html = ("<!DOCTYPE html><html><head><meta charset='utf-8'><title>" + title +
            "</title></head><body style='margin:8px;font-family:sans-serif'>" + body + "</body></html>")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)


def anim_time_series(df, profile_id, path, frames=50, max_points=2500):
    """Cumulative reveal of winding and magnet temperature over derived elapsed time."""
    sub = df[df["profile_id"] == profile_id].sort_values("elapsed_s")
    step = max(1, len(sub) // max_points)      # display thinning only; statistics use all rows
    d = sub.iloc[::step]
    t = d["elapsed_s"].to_numpy(dtype=float) / 60.0
    w, p = d["stator_winding"].to_numpy(dtype=float), d["pm"].to_numpy(dtype=float)
    lo, hi = min(w.min(), p.min()), max(w.max(), p.max())
    pad = 0.05 * (hi - lo or 1.0)

    fig, ax = plt.subplots(figsize=(8, 4.4), dpi=80)
    ax.set(xlim=(t.min(), t.max()), ylim=(lo - pad, hi + pad),
           xlabel="Derived elapsed time within profile (min)", ylabel="Temperature (\u00b0C)")
    (lw,) = ax.plot([], [], color=HOT, label="Stator winding")
    (lp,) = ax.plot([], [], color=COLD, label="Permanent magnet (pm)")
    ax.legend(loc="upper left"); _style(ax)
    title = ax.set_title("")
    idx = np.unique(np.linspace(len(t) // frames, len(t), frames).astype(int))

    def update(k):
        n = idx[k]
        lw.set_data(t[:n], w[:n]); lp.set_data(t[:n], p[:n])
        title.set_text(f"Profile {profile_id}: temperatures up to {t[n - 1]:.0f} min (fixed axes)")
        return lw, lp, title

    anim = FuncAnimation(fig, update, frames=len(idx), interval=150, blit=False)
    _write_html(anim, path, "Temperature time-series reveal")
    plt.close(fig)


def anim_profiles(df, profile_ids, low_cut, high_cut, path, max_points=1500):
    """One frame per profile: i_s versus winding temperature, fixed axes across frames."""
    fig, ax = plt.subplots(figsize=(8, 4.6), dpi=80)
    ax.set(xlim=(0, df["i_s"].max() * 1.03),
           ylim=(df["stator_winding"].min() - 2, df["stator_winding"].max() + 2),
           xlabel="Current magnitude i_s (A)", ylabel="Stator winding temperature (\u00b0C)")
    ax.axvline(low_cut, color=GREY, ls="--", lw=1); ax.axvline(high_cut, color=GREY, ls="--", lw=1)
    _style(ax)
    scat = ax.scatter([], [], s=6, alpha=0.5, color=HOT)
    title = ax.set_title("")
    data = []
    for pid in profile_ids:
        sub = df[df["profile_id"] == pid]
        step = max(1, len(sub) // max_points)
        s = sub.iloc[::step]
        data.append((pid, len(sub), np.c_[s["i_s"].to_numpy(float), s["stator_winding"].to_numpy(float)]))

    def update(k):
        pid, n, xy = data[k]
        scat.set_offsets(xy)
        title.set_text(f"Profile {pid}: {n:,} rows (sample {len(xy):,})")
        return scat, title

    anim = FuncAnimation(fig, update, frames=len(data), interval=900, blit=False)
    _write_html(anim, path, "Winding temperature versus current by profile")
    plt.close(fig)
