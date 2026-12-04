# Comment Sentiment Classifier — Week 08 Assignment (Hugging Face)

A lightweight web application built with **FastAPI** and **Hugging Face `transformers`** (`distilbert/distilbert-base-uncased-finetuned-sst-2-english`) to classify user comments as **POSITIVE** or **NEGATIVE**, either one comment at a time or in bulk via `.csv` upload.

## Features
- **Single Comment Classification**: Type or paste any comment (or click quick sample buttons) to get an immediate `POSITIVE` / `NEGATIVE` prediction and confidence score.
- **Batch CSV Classification**: Upload or drag-and-drop a `.csv` file, auto-detect or pick the comment column, view summary statistics (`Total`, `Positive`, `Negative`, `Positive Rate`), filter results, and download the labeled `.csv`.
- **Local Hugging Face Execution**: Runs the Hugging Face model locally via `transformers.pipeline` so it works reliably for free without hitting Hugging Face Inference Provider `402 Payment Required` credit limits.

## Setup & Run

```powershell
cd Week08
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app:app --reload
```

Then open **http://127.0.0.1:8000** in your browser.

## Run Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
