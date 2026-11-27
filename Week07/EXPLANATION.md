# Lab 07 Explanation — PolyglotForum

## 1. Website Overview
**PolyglotForum** is a full-stack community forum designed for **contextual language learning**. Instead of forcing learners to switch back and forth between a foreign article and a separate dictionary, PolyglotForum integrates **Google Translate (`py-googletrans`)** directly into forum threads and introduces an **Adjustable Word Immersion Slider (`0%–100%`)**.

Learners choose a target language (from the 107 languages in `googletrans.LANGUAGES`) and gradually raise the translation percentage from `0%` (original text) through `25%`, `50%`, `75%` (inline word-level immersion) up to `100%` (full natural sentence translation).

---

## 2. Core Functionality
1. **Forum Discussions & Categories**:
   - Browse seeded multilingual posts across topics (*Language Exchange*, *Travel & Culture*, *Tech & Coding*, *Daily Life*, *General*), search by keyword, create new threads, and post replies.
2. **Automatic Language Detection**:
   - Every new post and comment calls `TranslatorService.detect_language()`, which wraps `translator.detect()` to label content with its detected source language (`src_lang`).
   - Live detection preview also runs in the post and reply composers via `POST /api/detect`.
3. **Adjustable Word Immersion (`0%–100%`)**:
   - **0%**: Displays the unmodified original post/comment.
   - **1%–99% (Immersion Mode)**: Keeps the original sentence structure while translating `P%` of eligible words into the target language.
     - Tokenization (`tokenize_text`) preserves punctuation, whitespace, URLs, and `@mentions` / `#hashtags`.
     - `assign_word_ranks` assigns each translatable word a deterministic SHA-256 rank (with gentle priority for content words over short stopwords), so sliding from `25%` to `50%` keeps already-translated words intact and adds new ones smoothly.
     - Translated words are highlighted inline: hovering shows the original word, and clicking saves the word pair + context sentence to **My Vocabulary Bank**.
   - **100% (Full Translation Mode)**: Switches to `translator.translate(full_text)` for natural full-sentence grammar.
4. **Vocabulary Bank & Flashcards**:
   - Saved words persist in SQLite (`vocab_items` table) per authenticated user or guest session, with a built-in flip-card **Flashcard Practice** view.
5. **User Accounts & Preferences**:
   - Lightweight registration/login (`pbkdf2_hmac` password hashing + session tokens) saves each learner's preferred target language and default immersion percentage.

---

## 3. How `py-googletrans` Is Integrated
The translation layer lives in `translator_service.py` (`TranslatorService`) and connects to FastAPI routes in `app.py`:

- **Client Setup**: Instantiates `googletrans.Translator(service_urls=["translate.google.com", "translate.google.co.uk", "translate.google.co.jp"])` with retry handling (`_with_retry`) and checks `src_lang == dest_lang` to skip redundant translations.
- **Language Catalog**: `get_supported_languages()` exposes all 107 languages from `googletrans.LANGUAGES` to the UI dropdown via `GET /api/languages`.
- **Language Detection**: `POST /api/posts`, `POST /api/posts/{id}/comments`, and `POST /api/detect` call `translator.detect()`.
- **Efficient Batching & SQLite Caching**:
  - `translate_words_batch()` looks up previously translated words in SQLite (`translation_cache` table) first.
  - Uncached words are grouped into newline-delimited batches of up to 25 words for a single `translator.translate()` call (with automatic single-word fallback if a batch line count mismatches).
  - Once `/api/translate/post/{id}` returns the token map and `full_translation`, dragging the immersion slider between `0%` and `100%` updates the UI instantaneously on the client without extra API calls.

---

## 4. Verification
- **Automated Tests (`pytest`)**: `test_translator_service.py` (4 unit tests covering tokenization, monotonic percentage rendering, batching/cache hits, and same-language skipping) and `test_app.py` (end-to-end HTTP integration test against a live Uvicorn + SQLite instance) — **5/5 passing**.
- **Live API Smoke Test**: Verified live `googletrans==4.0.0rc1` translation on seeded posts (`30%` inline immersion and `100%` full translation).
