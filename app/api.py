"""FastAPI backend for the demo app.

Run (from the repo root, after building the bundle):

    python -m uvicorn app.api:create_app --factory --reload
    # then open http://127.0.0.1:8000

The API is stateless: the browser keeps the onboarding answers and the cart
and sends them with every /api/recommend call. That keeps the server simple
and every request reproducible (same input -> same recommendations).
Interactive API docs: http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query as Q
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .artifacts import DEFAULT_BUNDLE_PATH, load_bundle
from .service import MAX_K, RecommenderService, ValidationError

STATIC_DIR = Path(__file__).resolve().parent / "static"


class Onboarding(BaseModel):
    departments: list[int] = Field(default_factory=list, description="department ids, most preferred first")
    aisles: list[int] = Field(default_factory=list, description="aisle ids, most preferred first")


class RecommendRequest(BaseModel):
    onboarding: Onboarding = Field(default_factory=Onboarding)
    cart: list[int] = Field(default_factory=list, description="product ids in the order they were added")
    k: int = Field(10, ge=1, le=MAX_K)
    model: str = "hybrid"


def create_app(service: RecommenderService | None = None, bundle_path: str | Path | None = None) -> FastAPI:
    """Pass `service` in tests; otherwise the bundle is loaded from disk
    (env var GROCERY_BUNDLE, else app_data/model_bundle.pkl)."""
    if service is None:
        path = bundle_path or os.environ.get("GROCERY_BUNDLE", DEFAULT_BUNDLE_PATH)
        service = RecommenderService(load_bundle(path))

    app = FastAPI(title="Forager API",
                  description="Backend for Forager, the FYP2 stage-aware hybrid recommender for first-session grocery shoppers.")
    app.state.service = service

    @app.middleware("http")
    async def no_stale_pages(request, call_next):
        # The page and its JS/CSS must be re-checked on every load, otherwise the browser can
        # keep showing an old version of the UI after the files change.
        response = await call_next(request)
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache"
        return response

    @app.get("/api/health")
    def health():
        return {"status": "ok", "bundle": service.bundle.meta}

    @app.get("/api/meta")
    def meta():
        return service.meta()

    @app.get("/api/products/search")
    def search(q: str = "", department_id: int | None = None, aisle_id: int | None = None,
               limit: int = Q(20, ge=1, le=100)):
        return {"items": service.search(q, department_id, aisle_id, limit)}

    @app.get("/api/products/{product_id}")
    def product(product_id: int):
        try:
            return service.product(product_id)
        except KeyError:
            raise HTTPException(404, f"product {product_id} not found")

    @app.post("/api/recommend")
    def recommend(req: RecommendRequest):
        try:
            return service.recommend(req.onboarding.model_dump(), req.cart, req.k, req.model)
        except ValidationError as e:
            raise HTTPException(422, str(e))

    @app.get("/", include_in_schema=False)
    def index():
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app
