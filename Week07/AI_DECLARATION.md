# AI Usage Declaration - Lab 07

## 1. Student Information
- **Full Name:** Hoang Thien Nhan
- **Student ID:** 25125031
- **Course:** CSC10014 - Computational Thinking
- **Lab Assignment:** Lab 07 - Google Translate API / Firebase API

---

## 2. Summary of AI Usage
- **AI Tool Used:** Google Antigravity AI Coding Assistant.
- **Role of AI:** Assisted with planning the system architecture, designing the deterministic percentage-based word immersion algorithm, implementing the FastAPI + SQLite + Vanilla JS application, diagnosing `googletrans` endpoint compatibility, and drafting tests and documentation.
- **Student Direction & Oversight:** The student proposed the core product concept (a multilingual forum with an adjustable word-translation percentage slider for language learning), selected the target folder and repository workflow (`ComputationalThinking-Private/Week07`), reviewed and approved the implementation plan before coding, and verified the resulting application and deliverables.

---

## 3. Detailed AI Assistance Log
1. **Requirements Review & Implementation Planning**:
   - Summarized `Lab07-Google Translate API-Firebase API.pdf` and `2025 CT - API Translate.docx.md`.
   - Produced an approved implementation plan covering stack selection (FastAPI + SQLite + `py-googletrans`), data schema, and the hybrid `0%` / `1–99%` / `100%` translation design.
2. **Translation Engine (`translator_service.py`, `test_translator_service.py`)**:
   - Implemented tokenization preserving URLs/mentions/punctuation, deterministic SHA-256 word ranking, newline-batched word translation, retry logic, and unit tests.
   - Diagnosed `googletrans==3.1.0a0` TKK/echo issues and `googletrans==4.0.0rc1` `translate.googleapis.com` failures during live testing, switching to `translate.google.*` service URLs and newline batching with single-word fallback.
3. **Database & API (`db.py`, `seed_data.py`, `app.py`, `test_app.py`)**:
   - Built SQLite persistence (`users`, `sessions`, `posts`, `comments`, `translation_cache`, `vocab_items`), multilingual seed posts, FastAPI endpoints, and end-to-end HTTP integration tests.
   - Fixed Windows SQLite file-handle locking by closing connections inside a `@contextmanager`.
4. **Frontend UI (`templates/index.html`, `static/styles.css`, `static/app.js`)**:
   - Built the forum feed, thread detail view, live immersion percentage slider, hover tooltips, quick sandbox, user auth modal, and Vocabulary Bank with flashcard practice.
5. **Documentation & Git History**:
   - Prepared `README.md`, `EXPLANATION.md`, `AI_DECLARATION.md`, and incremental Git commits in `ComputationalThinking-Private`.
