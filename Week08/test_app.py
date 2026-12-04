"""Unit and API tests for the Week 08 Comment Sentiment Classifier."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app import create_app
from sentiment_service import SentimentService, build_results_csv, extract_csv_comments


def fake_classifier(texts: list[str]) -> list[dict[str, object]]:
    """Deterministic keyword-based classifier for fast offline tests."""
    negative_words = ("bad", "terrible", "slow", "dirty", "broken", "poor", "awful")
    results = []
    for text in texts:
        lower = text.lower()
        if any(word in lower for word in negative_words):
            results.append({"label": "NEGATIVE", "score": 0.9625})
        else:
            results.append({"label": "POSITIVE", "score": 0.985})
    return results


def get_test_client() -> TestClient:
    service = SentimentService(model_name="mock/sentiment-model", classifier=fake_classifier)
    return TestClient(create_app(service=service))


def test_health_and_index() -> None:
    client = get_test_client()
    health_res = client.get("/api/health")
    assert health_res.status_code == 200
    assert health_res.json() == {"status": "ok", "model": "mock/sentiment-model"}

    home_res = client.get("/")
    assert home_res.status_code == 200
    assert "Comment Sentiment Classifier" in home_res.text


def test_single_comment_classification() -> None:
    client = get_test_client()

    pos_res = client.post("/api/classify", json={"text": "Amazing staff and clean room!"})
    assert pos_res.status_code == 200
    assert pos_res.json()["sentiment"] == "POSITIVE"
    assert pos_res.json()["confidence"] == 0.985

    neg_res = client.post("/api/classify", json={"text": "Terrible wifi and dirty floor."})
    assert neg_res.status_code == 200
    assert neg_res.json()["sentiment"] == "NEGATIVE"
    assert neg_res.json()["confidence"] == 0.9625


def test_single_comment_rejects_blank_text() -> None:
    client = get_test_client()
    res = client.post("/api/classify", json={"text": "   "})
    assert res.status_code == 400


def test_csv_columns_and_batch_classification() -> None:
    client = get_test_client()
    csv_bytes = (
        "\ufeffid,feedback\n"
        "1,Loved the fast check-in!\n"
        "2,Terrible food and slow service.\n"
        "3,   \n"
        "4,Wonderful stay overall.\n"
    ).encode("utf-8")

    col_res = client.post(
        "/api/csv-columns",
        files={"file": ("reviews.csv", csv_bytes, "text/csv")},
    )
    assert col_res.status_code == 200
    assert col_res.json() == {
        "columns": ["id", "feedback"],
        "default_column": "feedback",
        "row_count": 4,
    }

    batch_res = client.post(
        "/api/classify-csv",
        files={"file": ("reviews.csv", csv_bytes, "text/csv")},
        data={"column": "feedback"},
    )
    assert batch_res.status_code == 200
    body = batch_res.json()
    assert body["selected_column"] == "feedback"
    assert body["summary"] == {
        "total": 3,
        "positive_count": 2,
        "negative_count": 1,
        "positive_rate": 66.7,
    }
    assert [r["sentiment"] for r in body["results"]] == [
        "POSITIVE",
        "NEGATIVE",
        "POSITIVE",
    ]


def test_headerless_single_column_csv_and_export() -> None:
    csv_bytes = b"Great service!\nBad experience.\n"
    comments, columns, selected = extract_csv_comments(csv_bytes)
    assert columns == ["comment"]
    assert selected == "comment"
    assert comments == ["Great service!", "Bad experience."]

    exported = build_results_csv(
        [
            {"row_number": 1, "comment": "Great, fast!", "sentiment": "POSITIVE", "confidence": 0.99},
        ]
    )
    assert "row_number,comment,sentiment,confidence" in exported
    assert '"Great, fast!"' in exported


def test_invalid_file_extension_rejected() -> None:
    client = get_test_client()
    res = client.post(
        "/api/classify-csv",
        files={"file": ("notes.txt", b"hello", "text/plain")},
    )
    assert res.status_code == 400
