"""Measure the demo's response time and memory on the real model bundle (NFR3, NFR4).

Sends realistic random requests through the full HTTP stack (FastAPI test
client: JSON parsing, validation, model, reasons, serialisation) and reports
percentiles. Runs in its own process so the memory figure is the serving
process alone.

    python scripts/measure_serving.py --bundle app_data/model_bundle.pkl --requests 400
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def peak_memory_mb():
    """Peak resident memory of THIS process in MB (None where it cannot be measured).

    Linux: VmHWM from /proc, which starts fresh at exec (getrusage's ru_maxrss can
    include the parent's memory when this script is launched from a big process).
    """
    try:
        for line in open("/proc/self/status"):
            if line.startswith("VmHWM:"):
                return round(int(line.split()[1]) / 1024)
    except OSError:
        pass
    try:
        import resource  # not available on Windows
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        # ru_maxrss is bytes on macOS but KB on Linux/BSD
        return round(rss / (1024 * 1024) if sys.platform == "darwin" else rss / 1024)
    except ImportError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", default=str(ROOT / "app_data" / "model_bundle.pkl"))
    ap.add_argument("--requests", type=int, default=400)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()

    from fastapi.testclient import TestClient
    from app.api import create_app

    t0 = time.perf_counter()
    app = create_app(bundle_path=a.bundle)
    startup_s = time.perf_counter() - t0
    client = TestClient(app)
    bundle = app.state.service.bundle

    rng = np.random.default_rng(a.seed)
    popular = bundle.catalog["product_id"].head(3000).to_numpy()
    depts = bundle.departments["department_id"].to_numpy()
    aisles = bundle.aisles["aisle_id"].to_numpy()
    models = ["hybrid", "cooccurrence", "onboarding", "popularity"]
    client.post("/api/recommend", json={})  # warm-up

    wall, server, by_model, by_cart = [], [], {m: [] for m in models}, {}
    for i in range(a.requests):
        model = models[i % len(models)]
        n_cart = int(rng.integers(0, 16))
        body = {"onboarding": {"departments": rng.choice(depts, rng.integers(0, 4), replace=False).tolist(),
                               "aisles": rng.choice(aisles, rng.integers(0, 6), replace=False).tolist()},
                "cart": rng.choice(popular, n_cart, replace=False).tolist(), "k": 10, "model": model}
        t = time.perf_counter()
        r = client.post("/api/recommend", json=body)
        dt = (time.perf_counter() - t) * 1000
        if r.status_code != 200 or len(r.json()["items"]) != 10:
            raise SystemExit(f"bad response: {r.status_code} {r.text[:300]}")
        wall.append(dt)
        server.append(r.json()["elapsed_ms"])
        by_model[model].append(dt)
        by_cart.setdefault("0" if n_cart == 0 else "1-5" if n_cart <= 5 else "6-15", []).append(dt)

    pct = lambda xs, p: round(float(np.percentile(xs, p)), 1)
    out = {
        "requests": len(wall),
        "startup_seconds": round(startup_s, 2),
        "end_to_end_ms": {"p50": pct(wall, 50), "p95": pct(wall, 95), "p99": pct(wall, 99), "max": round(max(wall), 1)},
        "server_ms": {"p50": pct(server, 50), "p95": pct(server, 95)},
        "p95_ms_by_model": {m: pct(v, 95) for m, v in by_model.items()},
        "p95_ms_by_cart_size": {k: pct(v, 95) for k, v in sorted(by_cart.items())},
        "peak_rss_mb": peak_memory_mb(),
    }
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
