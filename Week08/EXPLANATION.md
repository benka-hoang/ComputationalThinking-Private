# Lab 08 Explanation — Comment Sentiment Classifier

## 1. Website Overview
The **Comment Sentiment Classifier** is a simple, focused web application built with **FastAPI**, **Vanilla HTML/CSS/JavaScript**, and **Hugging Face `transformers`**. It classifies user comments into **POSITIVE** or **NEGATIVE** sentiment along with model confidence scores, supporting both **single-comment input** and **batch `.csv` file uploads**.

---

## 2. Core Functionality
1. **Single Comment Classification (`Single Comment` tab)**:
   - Users enter or paste an individual comment (or click a sample chip: *Positive*, *Negative*, *Mixed*) and submit it to `POST /api/classify`.
   - The UI displays a color-coded `POSITIVE` (green) or `NEGATIVE` (red) badge, a confidence percentage, and a visual confidence bar.
2. **Batch CSV Classification (`Upload CSV` tab)**:
   - Users can upload or drag-and-drop a `.csv` file (up to 5 MB), or download the included `sample_comments.csv` directly from the interface (`GET /api/sample-csv`).
   - Upon selecting a file, `POST /api/csv-columns` parses the CSV headers and row count, automatically selecting common comment columns (`comment`, `text`, `review`, `content`, `message`, `feedback`, `body`) while letting the user switch columns from a dropdown. Single-column CSVs without headers are also supported automatically.
   - Submitting runs `POST /api/classify-csv` to classify every non-empty comment and returns:
     - **Summary metrics**: `Total`, `Positive`, `Negative`, and `Positive Rate (%)`.
     - **Interactive results table**: Filterable by `All`, `Positive`, or `Negative`.
     - **CSV Export**: Client-side download (`classified_comments.csv`) with `row_number`, `comment`, `sentiment`, and `confidence`.

---

## 3. How Hugging Face Is Integrated
1. **Authentication Verification (`authentication_testing.py` & `.env`)**:
   - Following the Lab 08 setup steps, an `HF_TOKEN` was configured in `.env` (excluded from Git via `.gitignore`) and verified against Hugging Face (`HfApi.whoami()`).
   - Remote calls to `InferenceClient` (`router.huggingface.co`) currently return `402 Payment Required` on free accounts without prepaid credits, so the web application runs the exact Hugging Face Hub sentiment model locally via `transformers` (`huggingface_hub` + `transformers` + `torch`).
2. **Sentiment Engine (`sentiment_service.py`)**:
   - `SentimentService` lazy-loads `transformers.pipeline("sentiment-analysis", model="distilbert/distilbert-base-uncased-finetuned-sst-2-english", truncation=True, max_length=512)` on first request so server startup stays fast.
   - `classify_comment()` handles individual inputs and normalizes labels (`POSITIVE` / `NEGATIVE`) and confidence scores (rounded to 4 decimal places).
   - `classify_batch()` runs batch inference across extracted CSV comments cleanly.
   - `parse_csv_rows()` and `extract_csv_comments()` handle UTF-8 BOM / CP1252 / Latin-1 decoding, header detection, and blank-row filtering using Python's standard `csv` module.

---

## 4. Verification
- **Automated Tests (`pytest`)**: `test_app.py` tests `/api/health`, `/`, `/api/classify`, blank-input validation (`400`), `/api/csv-columns`, `/api/classify-csv`, headerless CSV extraction, CSV export formatting, and non-`.csv` upload rejection — **6/6 passing**.
- **Live Hugging Face Model Smoke Test**: Verified real inference using `distilbert/distilbert-base-uncased-finetuned-sst-2-english` on single text (`"Fast service!"` → `POSITIVE`, `0.9993`) and on `sample_comments.csv` (8 rows → `4 Positive`, `4 Negative`, `50.0%` positive rate).
