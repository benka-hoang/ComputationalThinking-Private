"""End-to-end HTTP integration tests for the FastAPI Polyglot Forum backend."""

from __future__ import annotations

import json
import os
import socket
import tempfile
import threading
import time
import urllib.error
import urllib.request

import pytest
import uvicorn

from app import create_app
from db import ForumDatabase
from test_translator_service import FakeTranslator
from translator_service import TranslatorService


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _request_json(base_url: str, method: str, path: str, body=None, headers=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req_headers = {"Content-Type": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(f"{base_url}{path}", data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


@pytest.fixture()
def api_server():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db = ForumDatabase(db_path)
    fake_service = TranslatorService(
        translator=FakeTranslator(),
        cache_get=db.get_cached_translation,
        cache_set=db.set_cached_translation,
    )
    app = create_app(db_path=db_path, translator_service=fake_service, seed=True)

    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    for _ in range(50):
        try:
            status, _ = _request_json(base_url, "GET", "/api/health")
            if status == 200:
                break
        except Exception:
            time.sleep(0.05)

    yield base_url

    server.should_exit = True
    thread.join(timeout=3)
    if os.path.exists(db_path):
        os.remove(db_path)


def test_forum_posts_comments_and_translation_flow(api_server):
    # 1. Seeded posts exist
    status, data = _request_json(api_server, "GET", "/api/posts")
    assert status == 200
    assert len(data["posts"]) == 4

    # 2. Register user & update preferences
    status, reg = _request_json(
        api_server,
        "POST",
        "/api/auth/register",
        {"username": "nhan", "password": "secret123", "target_lang": "vi", "default_percent": 35},
    )
    assert status == 200
    token = reg["token"]
    auth_header = {"Authorization": f"Bearer {token}"}

    # 3. Create new post (auto-detected language)
    status, created = _request_json(
        api_server,
        "POST",
        "/api/posts",
        {"title": "Hello world", "body": "Learning language on forum", "category": "Language Exchange"},
        headers=auth_header,
    )
    assert status == 201
    post_id = created["post"]["id"]
    assert created["post"]["author_name"] == "nhan"
    assert created["post"]["src_lang"] == "en"

    # 4. Add comment
    status, comment_res = _request_json(
        api_server,
        "POST",
        f"/api/posts/{post_id}/comments",
        {"body": "Great forum idea!"},
        headers=auth_header,
    )
    assert status == 201
    comment_id = str(comment_res["comment"]["id"])

    # 5. Translate post + comments at 50%
    status, tr_res = _request_json(
        api_server,
        "POST",
        f"/api/translate/post/{post_id}",
        {"dest_lang": "vi", "percent": 50, "include_comments": True},
    )
    assert status == 200
    assert tr_res["body"]["translated_count"] > 0
    assert comment_id in tr_res["comments"]

    # 6. Save and delete vocabulary item
    status, vocab_res = _request_json(
        api_server,
        "POST",
        "/api/vocab",
        {
            "original_word": "forum",
            "translated_word": "diễn đàn",
            "src_lang": "en",
            "dest_lang": "vi",
            "context_sentence": "Learning language on forum",
        },
        headers=auth_header,
    )
    assert status == 201
    item_id = vocab_res["item"]["id"]

    status, list_res = _request_json(api_server, "GET", "/api/vocab", headers=auth_header)
    assert status == 200
    assert len(list_res["items"]) == 1

    status, del_res = _request_json(api_server, "DELETE", f"/api/vocab/{item_id}", headers=auth_header)
    assert status == 200
    assert del_res["ok"] is True
