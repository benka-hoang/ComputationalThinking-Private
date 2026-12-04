# AI Usage Declaration — Lab 08

## 1. Student Information
- **Full Name:** Hoang Thien Nhan
- **Student ID:** 25125031
- **Course:** CSC10014 - Computational Thinking
- **Lab Assignment:** Lab 08 - Hugging Face API

---

## 2. Summary of AI Usage
- **AI Tool Used:** Google Antigravity AI Coding Assistant.
- **Role of AI:** Assisted with troubleshooting the Week 08 Python virtual environment and Hugging Face `402 Payment Required` remote inference error, designing the local Hugging Face sentiment classifier architecture, implementing the FastAPI backend, simple frontend UI, automated tests, and preparing documentation.
- **Student Direction & Oversight:** The student set up the Week 08 folder, Hugging Face account/token, and `.venv`, selected sentiment analysis with local Hugging Face models (`transformers`), requested a simple web UI supporting both single-comment and `.csv` batch classification, reviewed and approved the implementation plan before coding, and tested the live web application.

---

## 3. Detailed AI Assistance Log
1. **Environment & Hugging Face Setup Troubleshooting**:
   - Identified why VS Code PowerShell activated Week 07's `.venv` in the parent workspace and guided creating an isolated `Week08/.venv`.
   - Diagnosed the `402 Payment Required` error from `router.huggingface.co` while verifying `HF_TOKEN` validity via `HfApi.whoami()`, and proposed running Hugging Face models locally via `transformers`.
2. **Implementation Planning**:
   - Reviewed `Lab08-Hugging Face API.pdf` and `CT - HuggingFace Inference API.docx.md`, then drafted an approved implementation plan covering backend endpoints, CSV column detection, and UI layout.
3. **Backend & Sentiment Engine (`sentiment_service.py`, `app.py`, `test_app.py`)**:
   - Implemented `SentimentService` using `distilbert/distilbert-base-uncased-finetuned-sst-2-english`, CSV parsing/export helpers, FastAPI routes, and 6 `pytest` unit/integration tests.
4. **Simple Web UI (`templates/index.html`, `static/styles.css`, `static/app.js`, `sample_comments.csv`)**:
   - Built the two-tab interface for single-comment classification and CSV upload/filtering/download along with a sample dataset.
5. **Verification & Documentation**:
   - Ran `pytest -v` (6/6 passing) and verified live model inference on single comments and `sample_comments.csv`, then prepared `README.md`, `EXPLANATION.md`/`.pdf`, `AI_DECLARATION.md`/`.pdf`, and the Git commit history log.
