"""HTTP API that serves one model."""

import os
from pathlib import Path
from typing import Annotated

import joblib
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, FiniteFloat

from mlapp.model import N_FEATURES


class PredictRequest(BaseModel):
    features: Annotated[list[FiniteFloat], Field(min_length=N_FEATURES, max_length=N_FEATURES)]


def create_app(model_path: Path, image_tag: str, model_version: str) -> FastAPI:
    # Loading here, not on first request, keeps a pod without a model from becoming ready.
    model = joblib.load(model_path)
    app = FastAPI(title="ml-app")

    @app.exception_handler(RequestValidationError)
    def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        # The default handler echoes the input, which crashes on NaN: it is not valid JSON.
        detail = [{key: item[key] for key in ("type", "loc", "msg")} for item in error.errors()]
        return JSONResponse({"detail": detail}, status_code=422)

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/version")
    def version() -> dict[str, str]:
        return {"image_tag": image_tag, "model_version": model_version}

    @app.post("/predict")
    def predict(request: PredictRequest) -> dict[str, float | int]:
        row = [request.features]
        return {
            "prediction": int(model.predict(row)[0]),
            "probability": float(model.predict_proba(row)[0, 1]),
        }

    return app


def from_env() -> FastAPI:
    """Entry point for `uvicorn --factory mlapp.app:from_env`."""
    env = os.environ
    return create_app(Path(env["MODEL_PATH"]), env["IMAGE_TAG"], env["MODEL_VERSION"])
