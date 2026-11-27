# PolyglotForum — Week 07 Assignment (`py-googletrans`)

A language-learning forum web application built with **FastAPI**, **SQLite**, and **`py-googletrans`** (`googletrans==4.0.0rc1`).  
Users can post and reply in any language, auto-detect post languages, translate full threads, and adjust a **Word Immersion Percentage Slider (`0%–100%`)** to blend translated words inline while reading real discussions.

## Features
- **Multilingual Forum**: Topic categories, search, user registration/login (with saved language & immersion preferences), guest browsing, and threaded replies.
- **Auto Language Detection**: Uses `translator.detect()` to tag posts and comments with their source language.
- **Adjustable Word Immersion (`0%–100%`)**:
  - `0%`: Original post text.
  - `1%–99%`: Deterministic progressive word-level translation inline using `py-googletrans` newline-batched translation and SQLite caching.
  - `100%`: Full natural sentence translation via `translator.translate()`.
- **Interactive Learning Tools**: Hover any highlighted word to see the original word, click to save it to **My Vocabulary Bank**, and review saved words in **Flashcard Practice** mode.

## Setup & Run

```powershell
cd Week07
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\uvicorn.exe app:app --reload --port 8000
```

Then open **http://127.0.0.1:8000** in your browser.

## Run Tests

```powershell
.\.venv\Scripts\pytest.exe -v
```
