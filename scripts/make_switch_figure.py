"""Figure: what the tuned 'stage-aware' hybrid actually does.

Panel A contrasts the weight schedule proposed in the FYP proposal (Figure 2,
a gradual shift) with the schedule that actually won the validation grid search
(a hard switch at the first added item).
Panel B shows the consequence: the tuned hybrid traces OnboardingPrior at
stage 0 and ItemCooccurrence at stages 1-3 exactly, so the entire gain over the
co-occurrence baseline comes from stage 0.

    python scripts/make_switch_figure.py            # reads results/first_order/hybrid_test.csv

Output: results/figures/stage_switch.png (+ .pdf for the thesis).
"""
import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

# --- validated palette (dataviz reference instance, light surface) ------------
ONBOARDING = "#1baf7a"   # categorical slot 3 (aqua)
BASKET = "#eb6834"       # categorical slot 2 (orange)
HYBRID = "#2a78d6"       # categorical slot 1 (blue)
REFERENCE = "#898781"    # muted ink - de-emphasised baseline series
SURFACE = "#fcfcfb"
INK = "#0b0b0b"
INK_2 = "#52514e"
MUTED = "#898781"
GRID = "#e1e0d9"
AXIS = "#c3c2b7"

plt.rcParams.update({
    "figure.dpi": 200, "savefig.dpi": 200,
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Segoe UI", "Helvetica", "Arial"],
    "font.size": 9, "text.color": INK,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK_2, "axes.titlecolor": INK,
    "axes.spines.top": False, "axes.spines.right": False,
    "xtick.color": MUTED, "ytick.color": MUTED,
    "xtick.labelcolor": INK_2, "ytick.labelcolor": INK_2,
    "grid.color": GRID, "grid.linewidth": 0.8,
    "axes.titleweight": "bold", "axes.titlesize": 9.5, "axes.titlepad": 9,
})

STAGES = [0, 1, 2, 3]


def proposed_weights(stage):
    """The hand-picked schedule from the proposal / MVP (default_weight_schedule)."""
    return max(0.2, 1.0 - 0.3 * stage), min(1.0, 0.2 + 0.35 * stage)


def tuned_weights(stage):
    """The schedule that won the validation grid search (WEIGHT_SCHEDULES['tuned_2way'])."""
    return (1.0, 0.0) if stage == 0 else (0.0, 1.0)


def _weight_panel(ax, fn, title, subtitle, stepped):
    ob = [fn(s)[0] for s in STAGES]
    ba = [fn(s)[1] for s in STAGES]
    style = dict(marker="o", markersize=5, linewidth=2,
                 markeredgecolor=SURFACE, markeredgewidth=1.6, zorder=3)
    if stepped:
        ax.step(STAGES, ob, where="post", color=ONBOARDING, **style)
        ax.step(STAGES, ba, where="post", color=BASKET, **style)
    else:
        ax.plot(STAGES, ob, color=ONBOARDING, **style)
        ax.plot(STAGES, ba, color=BASKET, **style)

    ax.axvspan(-0.35, 0.5, color=GRID, alpha=0.5, lw=0, zorder=0)
    ax.set(xlim=(-0.35, 4.55), ylim=(-0.08, 1.14), xticks=STAGES,
           xlabel="Items already in the basket (stage)")
    ax.set_yticks([0, 0.5, 1.0], ["0", "0.5", "1"])
    ax.set_ylabel("Component weight")
    ax.grid(axis="y", zorder=0)
    ax.set_title(title, loc="left", pad=20)
    ax.text(0, 1.035, subtitle, transform=ax.transAxes, ha="left", va="bottom",
            fontsize=8.3, color=INK_2)
    # direct labels (also the relief for aqua's sub-3:1 contrast on a light surface)
    ax.annotate("Onboarding", (3.12, ob[-1]), color=ONBOARDING, fontsize=8.3,
                fontweight="bold", va="center", ha="left")
    ax.annotate("Basket", (3.12, ba[-1]), color=BASKET, fontsize=8.3,
                fontweight="bold", va="center", ha="left")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results/first_order/hybrid_test.csv")
    ap.add_argument("--out-dir", default="results/figures")
    a = ap.parse_args()
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(a.results)
    df = df[df.stage != "all"].copy()
    df["stage"] = df["stage"].astype(int)
    series = {m: g.sort_values("stage")["Recall@10"].tolist()
              for m, g in df.groupby("model")}

    fig = plt.figure(figsize=(9.2, 7.6))
    gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.25], hspace=0.66, wspace=0.30,
                          left=0.085, right=0.965, top=0.845, bottom=0.115)

    # ---------- Panel A: the two weight schedules ----------
    _weight_panel(fig.add_subplot(gs[0, 0]), proposed_weights,
                  "A1  As proposed: a gradual shift",
                  "Weights slide across stages (proposal Fig. 2)", stepped=False)
    _weight_panel(fig.add_subplot(gs[0, 1]), tuned_weights,
                  "A2  What actually won: a switch",
                  "One component, then the other - nothing in between", stepped=True)

    # ---------- Panel B: the consequence ----------
    ax = fig.add_subplot(gs[1, :])
    ax.axvspan(-0.3, 0.5, color=GRID, alpha=0.5, lw=0, zorder=0)
    hyb = series["Hybrid[tuned-2way]"]

    # thick casing = the hybrid. Drawn as two pieces, because the model jumps between
    # components at the switch: a straight segment there would imply a value it never takes.
    ax.plot([0], [hyb[0]], color=HYBRID, marker="o", markersize=15, alpha=0.30, zorder=1)
    ax.plot(STAGES[1:], hyb[1:], color=HYBRID, linewidth=8, alpha=0.30,
            solid_capstyle="round", zorder=1)
    ax.plot([0.06, 0.94], [hyb[0], hyb[1]], color=HYBRID, linewidth=1.2, alpha=0.55,
            linestyle=(0, (2, 2.2)), zorder=1)

    marks = dict(marker="o", markersize=5.5, markeredgecolor=SURFACE, markeredgewidth=1.8,
                 linewidth=2)
    ax.plot(STAGES, series["GlobalPop[all]"], color=REFERENCE, linestyle=(0, (4, 2.5)), zorder=2, **marks)
    ax.plot(STAGES, series["OnboardingPrior"], color=ONBOARDING, zorder=3, **marks)
    ax.plot(STAGES, series["ItemCooc[count]"], color=BASKET, zorder=3, **marks)

    ax.set(xlim=(-0.3, 4.05), ylim=(0.050, 0.0965), xticks=STAGES,
           xlabel="Items already in the basket (stage)", ylabel="Recall@10")
    ax.grid(axis="y", zorder=0)
    ax.set_title("B   So the hybrid is its two components, switched — and only stage 0 is new",
                 loc="left", pad=20)
    ax.text(0, 1.035, "Each line is a model; the blue casing is the tuned hybrid, "
                      "which lies exactly on one component or the other",
            transform=ax.transAxes, ha="left", va="bottom", fontsize=8.3, color=INK_2)

    for name, color, key in [("Onboarding", ONBOARDING, "OnboardingPrior"),
                             ("Basket co-occurrence", BASKET, "ItemCooc[count]"),
                             ("Global popularity", REFERENCE, "GlobalPop[all]")]:
        ax.annotate(name, (3.1, series[key][-1]), color=color, fontsize=8.3,
                    fontweight="bold", va="center", ha="left")
    ax.annotate("Tuned hybrid", (3.1, hyb[-1] + 0.0030), color=HYBRID, fontsize=8.3,
                fontweight="bold", va="center", ha="left")

    # the one real gain
    ax.annotate("", xy=(0, series["OnboardingPrior"][0]), xytext=(0, series["GlobalPop[all]"][0]),
                arrowprops=dict(arrowstyle="<->", color=INK, lw=1.2, shrinkA=1, shrinkB=1))
    ax.annotate("+11% over popularity —\nthe only place the hybrid\nadds anything",
                xy=(0.045, 0.0742), xytext=(0.42, 0.0545), fontsize=8.2, color=INK_2,
                va="bottom", arrowprops=dict(arrowstyle="-", color=AXIS, lw=1))
    ax.annotate("from the first item onward the hybrid is\nidentical to co-occurrence alone",
                xy=(2.0, series["ItemCooc[count]"][2] + 0.0016), xytext=(2.05, 0.0925),
                fontsize=8.2, color=INK_2, ha="center", va="top",
                arrowprops=dict(arrowstyle="-", color=AXIS, lw=1))
    ax.text(0.10, 0.0500, "empty basket", fontsize=8, color=MUTED, va="bottom", ha="center")

    fig.text(0.085, 0.955, "The tuned “stage-aware” hybrid is a switch, not a blend",
             fontsize=13.5, fontweight="bold", color=INK)
    fig.text(0.085, 0.923,
             "Instacart · first_order protocol · 15,000 held-out test users · Recall@10",
             fontsize=8.6, color=INK_2)

    handles = [plt.Line2D([], [], color=ONBOARDING, lw=2, marker="o", markersize=5.5,
                          markeredgecolor=SURFACE, label="Onboarding prior"),
               plt.Line2D([], [], color=BASKET, lw=2, marker="o", markersize=5.5,
                          markeredgecolor=SURFACE, label="Basket co-occurrence"),
               plt.Line2D([], [], color=HYBRID, lw=7, alpha=0.32, label="Tuned hybrid (A2)"),
               plt.Line2D([], [], color=REFERENCE, lw=2, linestyle=(0, (4, 2.5)), marker="o",
                          markersize=5.5, markeredgecolor=SURFACE, label="Global popularity")]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.53, 0.005), ncol=4,
               frameon=False, fontsize=8.4, labelcolor=INK_2, handlelength=2.4,
               columnspacing=2.2)

    fig.savefig(out / "stage_switch.png", bbox_inches="tight")
    fig.savefig(out / "stage_switch.pdf", bbox_inches="tight")
    print(f"wrote {out/'stage_switch.png'} and .pdf")


if __name__ == "__main__":
    main()
