"""Unit tests for translator_service tokenization, deterministic ranking, and caching."""

from types import SimpleNamespace

from translator_service import (
    TranslatorService,
    assign_word_ranks,
    render_tokens_at_percent,
    tokenize_text,
)


class FakeTranslator:
    """Deterministic fake matching googletrans.Translator interface for offline unit tests."""

    def __init__(self) -> None:
        self.translate_calls = 0
        self.detect_calls = 0
        self.dictionary = {
            "hello": "xin chào",
            "world": "thế giới",
            "learning": "học tập",
            "language": "ngôn ngữ",
            "forum": "diễn đàn",
            "Hello world! Learning language on https://example.com @nhan": (
                "Xin chào thế giới! Học ngôn ngữ trên https://example.com @nhan"
            ),
        }

    def detect(self, text: str):
        self.detect_calls += 1
        return SimpleNamespace(lang="en", confidence=0.98)

    def translate(self, text: str, src: str = "auto", dest: str = "vi"):
        self.translate_calls += 1
        if "\n" in text:
            lines = text.split("\n")
            translated_lines = [self.dictionary.get(line.lower(), f"tr_{line}") for line in lines]
            return SimpleNamespace(
                text="\n".join(translated_lines),
                src="en" if src == "auto" else src,
                dest=dest,
                origin=text,
                pronunciation=None,
            )
        translated = self.dictionary.get(text) or self.dictionary.get(text.lower(), f"tr_{text}")
        return SimpleNamespace(
            text=translated,
            src="en" if src == "auto" else src,
            dest=dest,
            origin=text,
            pronunciation=None,
        )


def test_tokenize_preserves_urls_mentions_and_punctuation():
    text = "Hello, world! Visit https://example.com with @nhan #week7."
    tokens = tokenize_text(text)
    assert "".join(t["text"] for t in tokens) == text

    translatable = [t["text"] for t in tokens if t["is_translatable"]]
    assert translatable == ["Hello", "world", "Visit", "with"]


def test_progressive_percentage_is_monotonic():
    text = "Learning a new language through community forum discussions makes vocabulary stick."
    tokens, total = assign_word_ranks(tokenize_text(text), seed_key="post-1")
    for tok in tokens:
        if tok["is_translatable"]:
            tok["translated"] = f"[{tok['text']}]"

    _, count_0 = render_tokens_at_percent(tokens, total, 0)
    text_25, count_25 = render_tokens_at_percent(tokens, total, 25)
    text_50, count_50 = render_tokens_at_percent(tokens, total, 50)
    text_100, count_100 = render_tokens_at_percent(tokens, total, 100, full_translation="FULL")

    assert count_0 == 0
    assert 0 < count_25 <= count_50 < total
    assert count_100 == total
    assert text_100 == "FULL"

    # Every word translated at 25% must remain translated at 50%
    translated_at_25 = {w for w in text_25.split() if w.startswith("[")}
    translated_at_50 = {w for w in text_50.split() if w.startswith("[")}
    assert translated_at_25.issubset(translated_at_50)


def test_immersion_payload_uses_cache_and_batching():
    store: dict[tuple[str, str, str], tuple[str, str]] = {}

    def cache_get(text: str, src: str, dest: str):
        return store.get((text, src, dest))

    def cache_set(text: str, src: str, dest: str, translated: str, pron: str):
        store[(text, src, dest)] = (translated, pron)

    fake = FakeTranslator()
    service = TranslatorService(translator=fake, cache_get=cache_get, cache_set=cache_set)

    text = "Hello world! Learning language on https://example.com @nhan"
    payload1 = service.build_immersion_payload(text, dest_lang="vi", seed_key="p1", percent=50)
    assert payload1["src_lang"] == "en"
    assert payload1["full_translation"].startswith("Xin chào thế giới!")
    assert "https://example.com" in payload1["rendered_text"]
    assert "@nhan" in payload1["rendered_text"]
    assert payload1["translated_count"] == 2  # 50% of 5 translatable words -> 2

    calls_after_first = fake.translate_calls
    assert calls_after_first == 2  # 1 full sentence + 1 newline batch for 5 unique words

    # Second call with explicit src_lang should hit cache with zero translate calls
    payload2 = service.build_immersion_payload(
        text, dest_lang="vi", src_lang="en", seed_key="p1", percent=75
    )
    assert fake.translate_calls == calls_after_first
    assert payload2["translated_count"] == 4  # 75% of 5 translatable words -> round(3.75) = 4


def test_same_language_skips_translation():
    fake = FakeTranslator()
    service = TranslatorService(translator=fake)
    payload = service.build_immersion_payload("Hello world", dest_lang="en", src_lang="en", percent=50)
    assert payload["same_language"] is True
    assert payload["rendered_text"] == "Hello world"
    assert fake.translate_calls == 0
