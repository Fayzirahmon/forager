"""Mutation check: do the tests actually catch bugs?

Each "mutant" below is a deliberate, realistic bug (data leakage, an off-by-one,
a wrong metric formula...). For every mutant the script copies the project to
a temporary folder, plants the bug, runs the fast test suite and records
whether at least one test failed ("killed"). A mutant that survives means the
tests would not have noticed that bug.

    python docs/testing/mutation_check.py            # writes test-results/mutation_check.csv

It never modifies the real source files.
"""
from __future__ import annotations

import csv
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

TRAIN_ONLY = 'train_b = ds.baskets[ds.baskets["user_id"].isin(set(split["train"]))]'
E2E = (["tests/test_scripts_e2e.py"], "slow")     # (tests to run, marker expression)
UI = (["tests/test_ui_browser.py"], "ui and not system")

# (id, file, original text, buggy text, what the bug means[, (tests, marker)])
MUTANTS = [
    ("M01", "src/grocery_rec/protocol.py", "other = b[~is_target]", "other = b",
     "Leakage: onboarding answers and repeat labels may read the target basket"),
    ("M02", "src/grocery_rec/protocol.py", "truth = set(basket[s:]) - set(basket[:s])", "truth = set(basket)",
     "Leakage: items already in the basket count as correct answers"),
    ("M03", "src/grocery_rec/protocol.py", "rep = truth & hist_items", "rep = truth - hist_items",
     "Repeat and explore labels swapped"),
    ("M04", "src/grocery_rec/protocol.py", '"test": np.sort(users[n_train + n_val:])', '"test": np.sort(users[n_train:])',
     "Validation users also end up in the test set"),
    ("M05", "src/grocery_rec/protocol.py", "if rng.random() < noise:", "if False:",
     "Onboarding noise silently ignored"),
    ("M06", "src/grocery_rec/protocol.py", "prefix=basket[:s],", "prefix=sorted(basket[:s]),",
     "Basket prefix no longer in add-to-cart order"),
    ("M07", "src/grocery_rec/metrics.py", "for i in range(min(len(truth), k)))", "for i in range(len(truth)))",
     "NDCG ideal ranking not cut at k"),
    ("M08", "src/grocery_rec/metrics.py", "return len(set(recs[:k]) & truth) / len(truth)",
     "return len(set(recs[:k]) & truth) / k", "Recall divides by k (that is precision)"),
    ("M09", "src/grocery_rec/evaluate.py", 'per_q[metric_cols] = per_q[metric_cols].astype(float)',
     'per_q[metric_cols] = per_q[metric_cols].astype(float).fillna(0.0)',
     "Undefined repeat/explore recall counted as 0 instead of skipped"),
    ("M10", "src/grocery_rec/data.py", 'orders = orders[orders["order_id"].isin(ops["order_id"].unique())]',
     "orders = orders", "Kaggle test orders without products are kept"),
    ("M11", "src/grocery_rec/baselines.py", "return [i for i in self.ranking_ if i not in exclude][:k]",
     "return self.ranking_[:k]", "Popularity recommends items already in the basket"),
    ("M12", "src/grocery_rec/baselines.py", "C[np.arange(len(cols)), cols] = 0", "pass",
     "Co-occurrence recommends an item because of itself"),
    ("M13", "src/grocery_rec/baselines.py", "keep = counts[counts >= self.min_count]", "keep = counts[counts >= 0]",
     "Minimum-count pruning ignored"),
    ("M14", "src/grocery_rec/hybrid.py",
     '            return {"onboarding": 1.0}\n        return {"onboarding": onboarding_after, "basket": basket, "content": content}',
     '            return {"basket": 1.0}\n        return {"onboarding": onboarding_after, "basket": basket, "content": content}',
     "Stage 0 uses the (empty) basket instead of onboarding"),
    ("M15", "src/grocery_rec/hybrid.py", "        if len(ranked) < k:\n            seen = exclude | set(ranked)\n            ranked += [p for p in self.fallback",
     "        if False:\n            seen = exclude | set(ranked)\n            ranked += [p for p in self.fallback",
     "Hybrid has no popularity fallback (short lists)"),
    ("M16", "src/grocery_rec/hybrid.py", "return {p: 1.0 / (i + 1) for i, (p, _) in enumerate(top)}",
     "return {p: 1.0 / (i + 2) for i, (p, _) in enumerate(top[::-1])}", "Rank fusion uses reversed ranks"),
    ("M17", "src/grocery_rec/onboarding.py", "w = self.dept_weight / (pos + 1)", "w = self.dept_weight",
     "Order of stated departments ignored"),
    ("M18", "src/grocery_rec/content.py", "sim[np.arange(len(cols)), cols] = 0", "pass",
     "Content similarity recommends an item because of itself"),
    ("M19", "app/service.py", "cart = list(dict.fromkeys(cart))", "cart = cart",
     "Duplicate cart items inflate the stage"),
    ("M20", "app/service.py", "if len(depts) > MAX_DEPARTMENTS:", "if len(depts) > MAX_DEPARTMENTS + 1:",
     "Off-by-one: a 4th department is accepted"),
    ("M21", "app/service.py", "if pid in basket_src:", "if False:",
     "'Often bought with ...' reasons never shown"),
    ("M22", "app/service.py", 'w = {"basket": 1.0} if stage > 0 else {"popularity": 1.0}', 'w = {"basket": 1.0}',
     "Wrong signal shown for co-occurrence at stage 0"),
    ("M23", "app/artifacts.py", 'train_b = ds.baskets[ds.baskets["user_id"].isin(train_users)]', "train_b = ds.baskets",
     "Leakage: demo model trained on all users, including test users"),
    ("M24", "app/service.py", 'self.schedule = WEIGHT_SCHEDULES[bundle.meta.get("schedule", "tuned_2way")]',
     'self.schedule = WEIGHT_SCHEDULES["default_2way"]', "Demo serves a different model from the evaluated one"),
    # the fixes of 6 Oct 2026 (D-01, D-03, D-05, D-06, D-07): the regression tests must catch their removal
    ("M33", "src/grocery_rec/baselines.py", "order = np.lexsort((vc.index.to_numpy(), -vc.to_numpy()))",
     "order = np.argsort(-vc.to_numpy(), kind='stable')", "Ties ordered by row order again (D-01)"),
    ("M34", "src/grocery_rec/baselines.py", "out[r] = sel[np.lexsort((sel, -row[sel]))]",
     "out[r] = sel[np.lexsort((-sel, -row[sel]))]", "Tied neighbours no longer in a fixed order (D-07)"),
    ("M35", "app/service.py", "if len(set(depts)) != len(depts) or len(set(aisles)) != len(aisles):", "if False:",
     "Duplicate onboarding answers accepted again (D-03)"),
    ("M36", "app/service.py", 'w = {k: v for k, v in w.items() if k == "popularity" or c[k].scores(query)}', "pass",
     "Weight bar credits signals that score nothing again (D-05)"),
    ("M37", "src/grocery_rec/protocol.py", "if d not in depts and d not in original]", "if d not in depts]",
     "Noise can bring back a true answer again (D-06)"),
    # web page: judged by the browser tests
    ("M30", "app/static/app.js", "else if (list.length < max) list.push(id);", "else if (true) list.push(id);",
     "Web page lets the shopper pick more than 3 departments / 5 aisles", UI),
    ("M31", "app/static/app.js", "cart: state.cart.map((c) => c.product_id), k: state.k",
     "cart: [], k: state.k", "Web page never sends the basket, so recommendations never update", UI),
    ("M32", "app/static/app.js", 'el("div", { class: "pname" }, p.product_name),\n    el("div", { class: "pmeta" }',
     'Object.assign(el("div", { class: "pname" }), { innerHTML: p.product_name }),\n    el("div", { class: "pmeta" }',
     "Product names inserted as HTML (script injection risk)", UI),
    # script-level leakage: judged by the end-to-end spy tests (slow, ~30 s each)
    ("M25", "scripts/run_baselines.py", TRAIN_ONLY, "train_b = ds.baskets",
     "Leakage: baselines trained on all users", E2E),
    ("M26", "scripts/run_hybrid.py", "build_queries(ds, split[a.eval_split]", 'build_queries(ds, split["train"]',
     "Main results scored on training users", E2E),
    ("M27", "scripts/run_significance.py", TRAIN_ONLY, "train_b = ds.baskets",
     "Leakage: significance test trains on all users", E2E),
    ("M28", "scripts/run_onboarding_sensitivity.py", TRAIN_ONLY, "train_b = ds.baskets",
     "Leakage: noise study trains on all users", E2E),
    ("M29", "scripts/tune_weights.py", 'build_queries(ds, split["val"]', 'build_queries(ds, split["test"]',
     "Weights tuned on test users", E2E),
]


def run_mutant(mid, rel, old, new, src_root: Path, tests: list[str], marker: str) -> tuple[str, str]:
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "proj"
        shutil.copytree(src_root, work, ignore=shutil.ignore_patterns("data", "app_data", "results*", ".git",
                                                                        "test-results", "__pycache__", "*.tar.gz"))
        target = work / rel
        text = target.read_text()
        if text.count(old) != 1:
            return "ERROR", f"pattern found {text.count(old)} times"
        target.write_text(text.replace(old, new))
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider",
                            "-m", marker, *tests], cwd=work, capture_output=True, text=True)
        if r.returncode == 0:
            return "SURVIVED", ""
        failed = [l.split("::")[-1].split(" ")[0] for l in r.stdout.splitlines() if l.startswith("FAILED")]
        return "KILLED", (failed[0] if failed else r.stdout.strip().splitlines()[-1])[:120]


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--tests", nargs="*", default=["tests"],
                    help="test files to judge the mutants with (default: the whole tests/ folder)")
    ap.add_argument("--out", default=str(ROOT / "test-results" / "mutation_check.csv"))
    ap.add_argument("--only", nargs="*", help="run only these mutant ids and update their rows in --out")
    a = ap.parse_args()
    out = Path(a.out)
    out.parent.mkdir(exist_ok=True)
    rows = []
    for mid, rel, old, new, meaning, *judge in MUTANTS:
        if a.only and mid not in a.only:
            continue
        tests, marker = judge[0] if judge else (a.tests, "not slow and not system")
        if a.tests != ["tests"] and judge:          # comparison run: judge with the given files only
            tests, marker = a.tests, "not system"
        status, detail = run_mutant(mid, rel, old, new, ROOT, tests, marker)
        print(f"{mid} {status:9} {meaning}  [{detail}]", flush=True)
        rows.append({"id": mid, "file": rel, "bug": meaning, "result": status, "caught_by": detail})
    if a.only and out.exists():                      # merge into the existing table
        old = {r["id"]: r for r in csv.DictReader(open(out))}
        old.update({r["id"]: r for r in rows})
        rows = [old[m[0]] for m in MUTANTS if m[0] in old]
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    killed = sum(r["result"] == "KILLED" for r in rows)
    print(f"\n{killed}/{len(rows)} mutants killed -> {out}")


if __name__ == "__main__":
    main()
