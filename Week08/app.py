"""FastAPI web application for classifying comments as Positive or Negative."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from sentiment_service import (
    SentimentService,
    extract_csv_comments,
    parse_csv_rows,
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"
SAMPLE_CSV_PATH = BASE_DIR / "sample_comments.csv"
MAX_CSV_BYTES = 5 * 1024 * 1024  # 5 MB safety limit


class ClassifyRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000)


def _validate_csv_upload(file: UploadFile, content: bytes) -> None:
    """Validate uploaded CSV filename and size."""
    filename = (file.filename or "").lower()
    if filename and not filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file.")
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")
    if len(content) > MAX_CSV_BYTES:
        raise HTTPException(
            status_code=400,
            detail="CSV file is too large (max 5 MB).",
        )


def _build_summary(results: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute aggregate Positive/Negative metrics from classified results."""
    total = len(results)
    positive_count = sum(1 for item in results if item["sentiment"] == "POSITIVE")
    negative_count = total - positive_count
    positive_rate = round((positive_count / total) * 100, 1) if total else 0.0
    return {
        "total": total,
        "positive_count": positive_count,
        "negative_count": negative_count,
        "positive_rate": positive_rate,
    }


def create_app(service: Optional[SentimentService] = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    sentiment_service = service or SentimentService()
    application = FastAPI(
        title="Comment Sentiment Classifier",
        description="Classify user comments as Positive or Negative individually or via CSV.",
        version="1.0.0",
    )

    if STATIC_DIR.exists():
        application.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @application.get("/")
    def index() -> FileResponse:
        return FileResponse(TEMPLATES_DIR / "index.html")

    @application.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "model": sentiment_service.model_name}

    @application.get("/api/sample-csv")
    def download_sample_csv() -> FileResponse:
        if not SAMPLE_CSV_PATH.exists():
            raise HTTPException(status_code=404, detail="Sample CSV not found.")
        return FileResponse(
            SAMPLE_CSV_PATH,
            media_type="text/csv",
            filename="sample_comments.csv",
        )

    @application.post("/api/classify")
    def classify_single(payload: ClassifyRequest) -> dict[str, Any]:
        try:
            result = sentiment_service.classify_comment(payload.text)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {"model": sentiment_service.model_name, **result}

    @application.post("/api/csv-columns")
    async def inspect_csv_columns(file: UploadFile = File(...)) -> dict[str, Any]:
        content = await file.read()
        _validate_csv_upload(file, content)
        try:
            columns, row_dicts, default_col = parse_csv_rows(content)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "columns": columns,
            "default_column": default_col,
            "row_count": len(row_dicts),
        }

    @application.post("/api/classify-csv")
    async def classify_csv(
        file: UploadFile = File(...),
        column: Optional[str] = Form(default=None),
    ) -> JSONResponse:
        content = await file.read()
        _validate_csv_upload(file, content)
        try:
            comments, columns, selected_column = extract_csv_comments(content, column)
            results = sentiment_service.classify_batch(comments)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        return JSONResponse(
            {
                "model": sentiment_service.model_name,
                "columns": columns,
                "selected_column": selected_column,
                "summary": _build_summary(results),
                "results": results,
            }
        )

    return application


app = create_app()
