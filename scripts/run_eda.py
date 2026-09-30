"""Exploratory data analysis focused on the questions the thesis must answer.

    python scripts/run_eda.py --data-dir data/raw

Writes results/eda/eda_summary.md plus PNG charts you can reuse in Chapter 4.
"""
import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from grocery_rec import load_instacart  # noqa: E402

BLUE, ORANGE, GREY = "#2E6FBA", "#E08A2E", "#6B7280"
plt.rcParams.update({"figure.dpi": 150, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "font.size": 10})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/raw")
    ap.add_argument("--out-dir", default="results/eda")
    a = ap.parse_args()
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    ds = load_instacart(a.data_dir)
    b = ds.baskets.merge(ds.products[["product_id", "department"]], on="product_id")
    sizes = b.groupby(["user_id", "order_number"]).size().rename("size").reset_index()
    first = sizes[sizes.order_number == 1]["size"]
    later = sizes[sizes.order_number > 1]["size"]
    n_orders = sizes.groupby("user_id").size()

    # P1: share of first-order items the user buys again later (habitual share)
    last_num = sizes.groupby("user_id")["order_number"].max()
    fb = b[b.order_number == 1][["user_id", "product_id"]].drop_duplicates()
    later_items = b[b.order_number > 1][["user_id", "product_id"]].drop_duplicates()
    later_items["again"] = 1
    fb = fb.merge(later_items, on=["user_id", "product_id"], how="left")
    p1_rep = fb["again"].fillna(0).mean()

    # P2: share of last-order items already bought before (repeat share)
    lb = b[b.order_number == b.user_id.map(last_num)]
    p2_rep = lb["reordered"].mean()

    item_counts = b["product_id"].value_counts()
    top100_share = item_counts.head(100).sum() / item_counts.sum()

    s = []
    s.append("# EDA summary\n")
    s.append(f"- Users: **{ds.n_users:,}** | Orders with products: **{len(sizes):,}** | "
             f"Order lines: **{len(b):,}** | Products bought at least once: **{b.product_id.nunique():,}** "
             f"of {len(ds.products):,}")
    s.append(f"- Orders per user: min {n_orders.min()}, median {n_orders.median():.0f}, max {n_orders.max()} "
             "(the hidden Kaggle 'test' order has no products, so this is orders-with-products; "
             "a '< 3 baskets' filter removes nobody)")
    s.append(f"- First-order basket size: mean {first.mean():.1f}, median {first.median():.0f}; "
             f"later orders: mean {later.mean():.1f}, median {later.median():.0f}")
    for k in (1, 2, 3, 4):
        s.append(f"  - First orders with > {k} items (usable at stage {k}): {(first > k).mean():.1%}")
    s.append(f"- **Protocol first_order**: {p1_rep:.1%} of first-basket items are bought again later "
             "(these become 'repeat/habitual' labels; the rest 'explore')")
    s.append(f"- **Protocol masked_last**: {p2_rep:.1%} of last-basket items were bought before "
             "(repeat); the rest are explore")
    s.append(f"- Top-100 products = {top100_share:.1%} of all purchases (why popularity is a strong baseline)")
    (out / "eda_summary.md").write_text("\n".join(s) + "\n")
    print("\n".join(s))

    # --- chart 1: basket size first vs later
    fig, ax = plt.subplots(figsize=(6, 3.2))
    clip = 40
    ax.hist(later.clip(upper=clip), bins=range(1, clip + 2), density=True, alpha=0.6, color=GREY, label="Later orders")
    ax.hist(first.clip(upper=clip), bins=range(1, clip + 2), density=True, histtype="step", lw=2, color=BLUE,
            label="First order")
    ax.set(xlabel=f"Basket size (items, capped at {clip})", ylabel="Share of orders",
           title="Basket size: first order vs later orders")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(out / "basket_size.png")
    plt.close(fig)

    # --- chart 2: department mix first vs all
    d_first = b[b.order_number == 1]["department"].value_counts(normalize=True)
    d_all = b["department"].value_counts(normalize=True)
    top = d_all.head(12).index[::-1]
    fig, ax = plt.subplots(figsize=(6, 4))
    y = range(len(top))
    ax.barh([i + 0.2 for i in y], d_all[top], height=0.4, color=GREY, label="All orders")
    ax.barh([i - 0.2 for i in y], d_first.reindex(top).fillna(0), height=0.4, color=BLUE, label="First orders")
    ax.set_yticks(list(y), top)
    ax.set(xlabel="Share of items", title="Department mix (top 12)")
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(out / "department_mix.png")
    plt.close(fig)

    # --- chart 3: reorder rate by order number
    rr = b[b.order_number > 1].groupby(b.order_number.clip(upper=30))["reordered"].mean()
    fig, ax = plt.subplots(figsize=(6, 3.2))
    ax.plot(rr.index, rr.values, color=ORANGE, lw=2)
    ax.set(xlabel="Order number (capped at 30)", ylabel="Share of items reordered",
           title="Repeat share grows as users shop more", ylim=(0, 1))
    fig.tight_layout()
    fig.savefig(out / "reorder_by_order_number.png")
    plt.close(fig)
    print(f"Charts written to {out}")


if __name__ == "__main__":
    main()
