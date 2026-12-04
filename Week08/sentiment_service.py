"""Sentiment analysis and CSV parsing service using local Hugging Face models."""

from __future__ import annotations

import csv
import io
import os
from typing import Any, Callable, Optional

from dotenv import load_dotenv

load_dotenv()

DEFAULT_MODEL = os.getenv(
    "HF_SENTIMENT_MODEL",
    "distilbert/distilbert-base-uncased-finetuned-sst-2-english",
)

PREFERRED_COMMENT_COLUMNS = (
    "comment",
    "comments",
    "text",
    "review",
    "reviews",
    "content",
    "message",
    "feedback",
    "body",
)


def normalize_sentiment_label(raw_label: str) -> str:
    """Map model-specific sentiment labels to POSITIVE or NEGATIVE."""
    upper = raw_label.strip().upper()
    if "NEG" in upper or upper in {"LABEL_0", "0", "1 STAR", "2 STARS"}:
        return "NEGATIVE"
    if "POS" in upper or upper in {"LABEL_1", "1", "4 STARS", "5 STARS"}:
        return "POSITIVE"
    return "POSITIVE"


def _decode_csv_bytes(file_bytes: bytes) -> str:
    """Decode uploaded CSV bytes with UTF-8 BOM support and Latin-1 fallback."""
    if not file_bytes:
        raise ValueError("Uploaded CSV file is empty.")
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return file_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("Could not decode CSV file. Please save it as UTF-8.")


def _looks_like_header(cell: str) -> bool:
    """Heuristic for single-column CSVs to distinguish a header name from a comment."""
    cleaned = cell.strip()
    if not cleaned:
        return False
    lower = cleaned.lower()
    if lower in PREFERRED_COMMENT_COLUMNS:
        return True
    # Short identifier-like string without sentence punctuation
    return len(cleaned) <= 24 and " " not in cleaned and not any(p in cleaned for p in ".!?,")


def _pick_default_column(columns: list[str]) -> str:
    """Choose the most likely comment column from available headers."""
    lowered = {col.strip().lower(): col for col in columns}
    for candidate in PREFERRED_COMMENT_COLUMNS:
        if candidate in lowered:
            return lowered[candidate]
    return columns[0]


def parse_csv_rows(file_bytes: bytes) -> tuple[list[str], list[dict[str, str]], str]:
    """Parse CSV bytes into (columns, row_dicts, default_column)."""
    text = _decode_csv_bytes(file_bytes)
    reader = csv.reader(io.StringIO(text))
    raw_rows = [row for row in reader if any(cell.strip() for cell in row)]

    if not raw_rows:
        raise ValueError("CSV file contains no data.")

    first_row = raw_rows[0]
    if len(first_row) == 1 and not _looks_like_header(first_row[0]):
        columns = ["comment"]
        data_rows = raw_rows
    else:
        columns = [
            cell.strip() or f"column_{idx + 1}"
            for idx, cell in enumerate(first_row)
        ]
        data_rows = raw_rows[1:]

    if not data_rows:
        raise ValueError("CSV file has headers but no comment rows.")

    row_dicts: list[dict[str, str]] = []
    for row in data_rows:
        record = {
            col: (row[idx].strip() if idx < len(row) else "")
            for idx, col in enumerate(columns)
        }
        row_dicts.append(record)

    return columns, row_dicts, _pick_default_column(columns)


def extract_csv_comments(
    file_bytes: bytes, column_name: Optional[str] = None
) -> tuple[list[str], list[str], str]:
    """Extract non-empty comments from a CSV file for the selected or auto-detected column."""
    columns, row_dicts, default_col = parse_csv_rows(file_bytes)
    selected_col = column_name.strip() if column_name and column_name.strip() else default_col

    if selected_col not in columns:
        raise ValueError(
            f"Column '{selected_col}' not found. Available columns: {', '.join(columns)}"
        )

    comments = [row[selected_col] for row in row_dicts if row.get(selected_col, "").strip()]
    if not comments:
        raise ValueError(f"No non-empty comments found in column '{selected_col}'.")

    return comments, columns, selected_col


def build_results_csv(results: list[dict[str, Any]]) -> str:
    """Serialize classified comment results into a UTF-8 CSV string."""
    output = io.StringIO()
    fieldnames = ["row_number", "comment", "sentiment", "confidence"]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for item in results:
        writer.writerow(
            {
                "row_number": item["row_number"],
                "comment": item["comment"],
                "sentiment": item["sentiment"],
                "confidence": item["confidence"],
            }
        )
    return output.getvalue()


class SentimentService:
    """Lazy-loaded local Hugging Face sentiment classifier."""

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        classifier: Optional[Callable[[list[str]], list[dict[str, Any]]]] = None,
    ) -> None:
        self.model_name = model_name
        self._classifier = classifier

    def _get_classifier(self) -> Callable[[list[str]], list[dict[str, Any]]]:
        if self._classifier is None:
            from transformers import pipeline

            self._classifier = pipeline(
                "sentiment-analysis",
                model=self.model_name,
                truncation=True,
                max_length=512,
            )
        return self._classifier

    def classify_comment(self, text: str) -> dict[str, Any]:
        """Classify a single comment as POSITIVE or NEGATIVE."""
        clean_text = text.strip()
        if not clean_text:
            raise ValueError("Comment cannot be empty.")

        prediction = self._get_classifier()([clean_text])[0]
        raw_label = str(prediction.get("label", "POSITIVE"))
        score = float(prediction.get("score", 0.0))
        return {
            "comment": clean_text,
            "sentiment": normalize_sentiment_label(raw_label),
            "raw_label": raw_label,
            "confidence": round(score, 4),
        }

    def classify_batch(self, texts: list[str]) -> list[dict[str, Any]]:
        """Classify a list of comments and return numbered results."""
        clean_texts = [t.strip() for t in texts if t and t.strip()]
        if not clean_texts:
            raise ValueError("No valid comments provided for classification.")

        classifier = self._get_classifier()
        predictions = classifier(clean_texts)

        results: list[dict[str, Any]] = []
        for idx, (comment, pred) in enumerate(zip(clean_texts, predictions), start=1):
            raw_label = str(pred.get("label", "POSITIVE"))
            score = float(pred.get("score", 0.0))
            results.append(
                {
                    "row_number": idx,
                    "comment": comment,
                    "sentiment": normalize_sentiment_label(raw_label),
                    "raw_label": raw_label,
                    "confidence": round(score, 4),
                }
            )
        return results
