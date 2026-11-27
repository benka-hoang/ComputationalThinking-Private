"""FastAPI application for Polyglot Forum with py-googletrans immersion translation."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from db import DEFAULT_DB_PATH, ForumDatabase
from seed_data import seed_if_empty
from translator_service import TranslatorService, get_supported_languages, normalize_lang_code

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

POPULAR_LANGUAGES = ["en", "vi", "es", "fr", "ja", "ko", "zh-cn", "de"]
CATEGORIES = ["General", "Language Exchange", "Travel & Culture", "Tech & Coding", "Daily Life"]


class AuthRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=40)
    password: str = Field(..., min_length=4, max_length=100)
    target_lang: str = "vi"
    default_percent: int = Field(30, ge=0, le=100)


class PreferencesRequest(BaseModel):
    target_lang: Optional[str] = None
    default_percent: Optional[int] = Field(None, ge=0, le=100)


class CreatePostRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=180)
    body: str = Field(..., min_length=2, max_length=5000)
    category: str = "General"
    author_name: Optional[str] = None


class CreateCommentRequest(BaseModel):
    body: str = Field(..., min_length=1, max_length=3000)
    author_name: Optional[str] = None


class DetectRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)


class TranslateTextRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000)
    dest_lang: str = "vi"
    src_lang: str = "auto"
    percent: int = Field(30, ge=0, le=100)
    seed_key: str = "preview"


class TranslatePostRequest(BaseModel):
    dest_lang: str = "vi"
    percent: int = Field(30, ge=0, le=100)
    include_comments: bool = True


class SaveVocabRequest(BaseModel):
    original_word: str = Field(..., min_length=1, max_length=120)
    translated_word: str = Field(..., min_length=1, max_length=120)
    src_lang: str = Field(..., min_length=2, max_length=15)
    dest_lang: str = Field(..., min_length=2, max_length=15)
    pronunciation: str = ""
    context_sentence: str = ""


def _extract_token(authorization: Optional[str]) -> Optional[str]:
    if not authorization:
        return None
    parts = authorization.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return authorization.strip()


def _resolve_vocab_owner(
    db: ForumDatabase,
    authorization: Optional[str],
    x_guest_id: Optional[str],
) -> str:
    user = db.get_user_by_token(_extract_token(authorization))
    if user:
        return f"user:{user['id']}"
    guest = (x_guest_id or "default").strip()[:64] or "default"
    return f"guest:{guest}"


def create_app(
    db_path: str | Path = DEFAULT_DB_PATH,
    translator_service: Optional[TranslatorService] = None,
    seed: bool = True,
) -> FastAPI:
    """Create and configure the FastAPI app with injected DB and translator service."""
    db = ForumDatabase(db_path)
    if seed:
        seed_if_empty(db)

    translator = translator_service or TranslatorService(
        cache_get=db.get_cached_translation,
        cache_set=db.set_cached_translation,
    )

    app = FastAPI(title="Polyglot Forum", version="1.0.0")
    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def serve_index():
        index_file = TEMPLATES_DIR / "index.html"
        if not index_file.exists():
            return {"message": "Polyglot Forum API is running. Frontend template pending."}
        return FileResponse(str(index_file))

    @app.get("/api/health")
    def health():
        return {"status": "ok", "posts": db.count_posts()}

    @app.get("/api/languages")
    def list_languages():
        langs = get_supported_languages()
        return {
            "languages": [{"code": code, "name": name.title()} for code, name in langs.items()],
            "popular": POPULAR_LANGUAGES,
            "categories": CATEGORIES,
        }

    # ---- Auth & User Preferences ----

    @app.post("/api/auth/register")
    def register(payload: AuthRequest):
        try:
            result = db.register_user(
                username=payload.username,
                password=payload.password,
                target_lang=normalize_lang_code(payload.target_lang),
                default_percent=payload.default_percent,
            )
            return result
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/auth/login")
    def login(payload: AuthRequest):
        result = db.authenticate_user(payload.username, payload.password)
        if not result:
            raise HTTPException(status_code=401, detail="Invalid username or password.")
        return result

    @app.post("/api/auth/logout")
    def logout(authorization: Optional[str] = Header(None)):
        token = _extract_token(authorization)
        if token:
            db.logout_token(token)
        return {"ok": True}

    @app.get("/api/auth/me")
    def me(authorization: Optional[str] = Header(None)):
        user = db.get_user_by_token(_extract_token(authorization))
        return {"user": user}

    @app.patch("/api/auth/preferences")
    def update_preferences(
        payload: PreferencesRequest,
        authorization: Optional[str] = Header(None),
    ):
        user = db.get_user_by_token(_extract_token(authorization))
        if not user:
            raise HTTPException(status_code=401, detail="Authentication required.")
        updated = db.update_user_preferences(
            user_id=user["id"],
            target_lang=normalize_lang_code(payload.target_lang) if payload.target_lang else None,
            default_percent=payload.default_percent,
        )
        return {"user": updated}

    # ---- Forum Posts & Comments ----

    @app.get("/api/posts")
    def get_posts(
        category: Optional[str] = Query(None),
        search: Optional[str] = Query(None),
    ):
        langs = get_supported_languages()
        posts = db.list_posts(category=category, search=search)
        for p in posts:
            p["src_lang_name"] = langs.get(p["src_lang"], p["src_lang"]).title()
        return {"posts": posts}

    @app.post("/api/posts", status_code=201)
    def create_post(
        payload: CreatePostRequest,
        authorization: Optional[str] = Header(None),
    ):
        user = db.get_user_by_token(_extract_token(authorization))
        author = user["username"] if user else (payload.author_name or "Guest Learner")
        detected = translator.detect_language(f"{payload.title}\n{payload.body}")
        post = db.create_post(
            author_name=author,
            category=payload.category if payload.category in CATEGORIES else "General",
            title=payload.title,
            body=payload.body,
            src_lang=detected["lang"],
            detect_confidence=detected.get("confidence"),
            user_id=user["id"] if user else None,
        )
        post["src_lang_name"] = detected["name"].title()
        return {"post": post}

    @app.get("/api/posts/{post_id}")
    def get_post(post_id: int):
        post = db.get_post(post_id)
        if not post:
            raise HTTPException(status_code=404, detail="Post not found.")
        langs = get_supported_languages()
        post["src_lang_name"] = langs.get(post["src_lang"], post["src_lang"]).title()
        for c in post["comments"]:
            c["src_lang_name"] = langs.get(c["src_lang"], c["src_lang"]).title()
        return {"post": post}

    @app.post("/api/posts/{post_id}/comments", status_code=201)
    def create_comment(
        post_id: int,
        payload: CreateCommentRequest,
        authorization: Optional[str] = Header(None),
    ):
        user = db.get_user_by_token(_extract_token(authorization))
        author = user["username"] if user else (payload.author_name or "Guest Learner")
        detected = translator.detect_language(payload.body)
        try:
            comment = db.create_comment(
                post_id=post_id,
                author_name=author,
                body=payload.body,
                src_lang=detected["lang"],
                detect_confidence=detected.get("confidence"),
                user_id=user["id"] if user else None,
            )
        except LookupError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        comment["src_lang_name"] = detected["name"].title()
        return {"comment": comment}

    # ---- Translation & Immersion Endpoints ----

    @app.post("/api/detect")
    def detect(payload: DetectRequest):
        result = translator.detect_language(payload.text)
        result["name"] = result["name"].title()
        return result

    @app.post("/api/translate/text")
    def translate_text_endpoint(payload: TranslateTextRequest):
        try:
            return translator.build_immersion_payload(
                text=payload.text,
                dest_lang=payload.dest_lang,
                src_lang=payload.src_lang,
                seed_key=payload.seed_key,
                percent=payload.percent,
            )
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Translation failed: {exc}") from exc

    @app.post("/api/translate/post/{post_id}")
    def translate_post_endpoint(post_id: int, payload: TranslatePostRequest):
        post = db.get_post(post_id)
        if not post:
            raise HTTPException(status_code=404, detail="Post not found.")
        try:
            title_data = translator.build_immersion_payload(
                text=post["title"],
                dest_lang=payload.dest_lang,
                src_lang=post["src_lang"],
                seed_key=f"post-title-{post_id}",
                percent=payload.percent,
            )
            body_data = translator.build_immersion_payload(
                text=post["body"],
                dest_lang=payload.dest_lang,
                src_lang=post["src_lang"],
                seed_key=f"post-body-{post_id}",
                percent=payload.percent,
            )
            comments_data: dict[str, dict] = {}
            if payload.include_comments:
                for comment in post["comments"]:
                    comments_data[str(comment["id"])] = translator.build_immersion_payload(
                        text=comment["body"],
                        dest_lang=payload.dest_lang,
                        src_lang=comment["src_lang"],
                        seed_key=f"comment-{comment['id']}",
                        percent=payload.percent,
                    )
            return {
                "post_id": post_id,
                "dest_lang": normalize_lang_code(payload.dest_lang),
                "percent": payload.percent,
                "title": title_data,
                "body": body_data,
                "comments": comments_data,
            }
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"Translation failed: {exc}") from exc

    # ---- Vocabulary Bank ----

    @app.get("/api/vocab")
    def get_vocab(
        authorization: Optional[str] = Header(None),
        x_guest_id: Optional[str] = Header(None),
    ):
        owner = _resolve_vocab_owner(db, authorization, x_guest_id)
        return {"items": db.list_vocab(owner)}

    @app.post("/api/vocab", status_code=201)
    def save_vocab(
        payload: SaveVocabRequest,
        authorization: Optional[str] = Header(None),
        x_guest_id: Optional[str] = Header(None),
    ):
        owner = _resolve_vocab_owner(db, authorization, x_guest_id)
        item = db.save_vocab(
            user_key=owner,
            original_word=payload.original_word,
            translated_word=payload.translated_word,
            src_lang=normalize_lang_code(payload.src_lang),
            dest_lang=normalize_lang_code(payload.dest_lang),
            pronunciation=payload.pronunciation,
            context_sentence=payload.context_sentence,
        )
        return {"item": item}

    @app.delete("/api/vocab/{item_id}")
    def delete_vocab(
        item_id: int,
        authorization: Optional[str] = Header(None),
        x_guest_id: Optional[str] = Header(None),
    ):
        owner = _resolve_vocab_owner(db, authorization, x_guest_id)
        deleted = db.delete_vocab(owner, item_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Vocabulary item not found.")
        return {"ok": True}

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)
