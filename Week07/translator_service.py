"""Translation and percentage-based word-blending service using py-googletrans."""

from __future__ import annotations

import hashlib
import re
import time
from typing import Callable, Optional

from googletrans import LANGUAGES, Translator

# Match URLs, @mentions/#hashtags, Unicode word tokens (with internal apostrophe/hyphen),
# whitespace runs, or single punctuation/symbol characters.
TOKEN_PATTERN = re.compile(
    r"https?://\S+|www\.\S+|[@#][\w-]+|[^\W\d_]+(?:['’-][^\W\d_]+)*|\s+|.",
    re.UNICODE,
)

# Common short function words in English/Vietnamese/Spanish/French that are lower-priority
# when building vocabulary immersion at low percentages (optional gentle weighting).
COMMON_STOPWORDS = {
    "a", "an", "the", "is", "am", "are", "was", "were", "be", "to", "of", "in",
    "on", "at", "for", "and", "or", "but", "if", "it", "i", "you", "we", "they",
    "he", "she", "this", "that", "la", "el", "de", "y", "en", "le", "et", "un",
    "une", "và", "là", "của", "có", "ở", "cho", "với", "tôi", "bạn",
}

CacheGetter = Callable[[str, str, str], Optional[tuple[str, str]]]
CacheSetter = Callable[[str, str, str, str, str], None]


def get_supported_languages() -> dict[str, str]:
    """Return sorted mapping of language code -> display name from googletrans."""
    return dict(sorted(LANGUAGES.items(), key=lambda item: item[1].lower()))


def normalize_lang_code(code: Optional[str]) -> str:
    """Normalize language code strings safely."""
    if not code:
        return "auto"
    lowered = code.strip().lower()
    if lowered in LANGUAGES or lowered == "auto":
        return lowered
    # Handle common aliases like zh -> zh-cn
    if lowered == "zh" and "zh-cn" in LANGUAGES:
        return "zh-cn"
    return lowered


def is_word_token(token: str) -> bool:
    """Return True if token is an eligible word for translation (not URL/mention/punct/space)."""
    if not token or token.isspace():
        return False
    if token.startswith(("http://", "https://", "www.", "@", "#")):
        return False
    return any(ch.isalpha() for ch in token)


def tokenize_text(text: str) -> list[dict]:
    """Split text into tokens while preserving exact whitespace and punctuation."""
    tokens: list[dict] = []
    for match in TOKEN_PATTERN.finditer(text or ""):
        raw = match.group(0)
        tokens.append(
            {
                "text": raw,
                "is_translatable": is_word_token(raw),
            }
        )
    return tokens


def _deterministic_score(seed_key: str, index: int, word: str) -> float:
    """Return a deterministic score in [0, 1) for stable progressive word selection."""
    digest = hashlib.sha256(f"{seed_key}:{index}:{word.lower()}".encode("utf-8")).hexdigest()
    base_val = int(digest[:8], 16) / 0xFFFFFFFF  # [0.0, 1.0]
    # Slightly prefer meaningful content words at lower percentages
    is_stop = word.lower() in COMMON_STOPWORDS or len(word) <= 2
    penalty = 0.25 if is_stop else 0.0
    return min(0.999999, base_val * 0.75 + penalty)


def assign_word_ranks(tokens: list[dict], seed_key: str) -> tuple[list[dict], int]:
    """Attach deterministic rank (0..N-1) to each translatable token."""
    scored: list[tuple[float, int]] = []
    for idx, tok in enumerate(tokens):
        if tok["is_translatable"]:
            scored.append((_deterministic_score(seed_key, idx, tok["text"]), idx))

    scored.sort(key=lambda item: (item[0], item[1]))
    rank_by_index = {idx: rank for rank, (_, idx) in enumerate(scored)}
    total = len(scored)

    enriched: list[dict] = []
    for idx, tok in enumerate(tokens):
        item = dict(tok)
        item["rank"] = rank_by_index.get(idx)
        enriched.append(item)
    return enriched, total


def match_capitalization(original: str, translated: str) -> str:
    """Preserve basic title-case capitalization when blending a translated word inline."""
    if not original or not translated:
        return translated
    if original[0].isupper() and translated[0].islower():
        return translated[0].upper() + translated[1:]
    return translated


def render_tokens_at_percent(
    tokens: list[dict],
    total_translatable: int,
    percent: int,
    full_translation: str = "",
) -> tuple[str, int]:
    """Render mixed-language text (1-99%), original (0%), or full translation (100%)."""
    clamped = max(0, min(100, int(percent)))
    if clamped == 100 and full_translation:
        return full_translation, total_translatable
    if clamped == 0 or total_translatable == 0:
        return "".join(tok["text"] for tok in tokens), 0

    cutoff = round(total_translatable * clamped / 100.0)
    if clamped > 0 and cutoff == 0:
        cutoff = 1

    parts: list[str] = []
    translated_count = 0
    for tok in tokens:
        rank = tok.get("rank")
        translated = tok.get("translated")
        if (
            tok.get("is_translatable")
            and rank is not None
            and rank < cutoff
            and translated
            and translated.lower() != tok["text"].lower()
        ):
            parts.append(translated)
            translated_count += 1
        else:
            parts.append(tok["text"])
    return "".join(parts), translated_count


class TranslatorService:
    """Wrapper over googletrans.Translator with caching, retries, and percentage blending."""

    def __init__(
        self,
        translator: Optional[Translator] = None,
        cache_get: Optional[CacheGetter] = None,
        cache_set: Optional[CacheSetter] = None,
        max_retries: int = 2,
    ) -> None:
        self._translator = translator or Translator(
            service_urls=["translate.google.com", "translate.google.co.uk", "translate.google.co.jp"]
        )
        self._cache_get = cache_get
        self._cache_set = cache_set
        self._max_retries = max_retries

    def _with_retry(self, fn):
        last_exc: Optional[Exception] = None
        for attempt in range(self._max_retries + 1):
            try:
                return fn()
            except Exception as exc:  # pragma: no cover - network resilience
                last_exc = exc
                if attempt < self._max_retries:
                    time.sleep(0.25 * (attempt + 1))
        raise last_exc  # type: ignore[misc]

    def detect_language(self, text: str) -> dict:
        """Detect language of text using translator.detect()."""
        cleaned = (text or "").strip()
        if not cleaned:
            return {"lang": "en", "name": "english", "confidence": 1.0}
        try:
            detection = self._with_retry(lambda: self._translator.detect(cleaned[:1000]))
            lang = detection.lang
            if isinstance(lang, list):
                lang = lang[0] if lang else "en"
            lang = normalize_lang_code(str(lang))
            conf = detection.confidence
            if isinstance(conf, list):
                conf = conf[0] if conf else None
            return {
                "lang": lang,
                "name": LANGUAGES.get(lang, lang),
                "confidence": float(conf) if conf is not None else None,
            }
        except Exception as exc:
            return {
                "lang": "en",
                "name": "english",
                "confidence": None,
                "error": str(exc),
            }

    def translate_text(
        self,
        text: str,
        dest_lang: str,
        src_lang: str = "auto",
    ) -> dict:
        """Translate a full text string with cache lookup and retry."""
        dest = normalize_lang_code(dest_lang)
        src = normalize_lang_code(src_lang)
        if not text or not text.strip():
            return {
                "original": text,
                "translated": text,
                "src_lang": src if src != "auto" else "en",
                "dest_lang": dest,
                "pronunciation": "",
                "cached": True,
            }

        if src != "auto" and src == dest:
            return {
                "original": text,
                "translated": text,
                "src_lang": src,
                "dest_lang": dest,
                "pronunciation": "",
                "cached": True,
            }

        if self._cache_get and src != "auto":
            hit = self._cache_get(text, src, dest)
            if hit is not None:
                return {
                    "original": text,
                    "translated": hit[0],
                    "src_lang": src,
                    "dest_lang": dest,
                    "pronunciation": hit[1],
                    "cached": True,
                }

        result = self._with_retry(
            lambda: self._translator.translate(text, src=src, dest=dest)
        )
        detected_src = normalize_lang_code(getattr(result, "src", src))
        translated_text = result.text or text
        pronunciation = getattr(result, "pronunciation", None) or ""

        if self._cache_set:
            self._cache_set(text, detected_src, dest, translated_text, pronunciation)

        return {
            "original": text,
            "translated": translated_text,
            "src_lang": detected_src,
            "dest_lang": dest,
            "pronunciation": pronunciation,
            "cached": False,
        }

    def translate_words_batch(
        self,
        words: list[str],
        src_lang: str,
        dest_lang: str,
    ) -> dict[str, tuple[str, str]]:
        """Translate a deduplicated list of words efficiently using cache + newline batching."""
        src = normalize_lang_code(src_lang)
        dest = normalize_lang_code(dest_lang)
        mapping: dict[str, tuple[str, str]] = {}

        if not words or src == dest:
            return {w: (w, "") for w in words}

        uncached: list[str] = []
        for word in words:
            if self._cache_get:
                hit = self._cache_get(word, src, dest)
                if hit is not None:
                    mapping[word] = hit
                    continue
            uncached.append(word)

        # Batch in groups of 25 via newline separation (reliable in googletrans 4.0.0rc1)
        batch_size = 25
        for start in range(0, len(uncached), batch_size):
            chunk = uncached[start : start + batch_size]
            if len(chunk) == 1:
                w = chunk[0]
                res = self.translate_text(w, dest_lang=dest, src_lang=src)
                mapping[w] = (res["translated"], res["pronunciation"])
                continue

            joined = "\n".join(chunk)
            try:
                res = self._with_retry(
                    lambda j=joined: self._translator.translate(j, src=src, dest=dest)
                )
                lines = (res.text or "").splitlines()
                if len(lines) == len(chunk):
                    for w, tr in zip(chunk, lines):
                        cleaned_tr = tr.strip() or w
                        mapping[w] = (cleaned_tr, "")
                        if self._cache_set:
                            self._cache_set(w, src, dest, cleaned_tr, "")
                    continue
            except Exception:
                pass

            # Fallback to single-word translation if batch line count mismatched or errored
            for w in chunk:
                try:
                    res = self.translate_text(w, dest_lang=dest, src_lang=src)
                    mapping[w] = (res["translated"], res["pronunciation"])
                except Exception:
                    mapping[w] = (w, "")

        return mapping

    def build_immersion_payload(
        self,
        text: str,
        dest_lang: str,
        src_lang: str = "auto",
        seed_key: str = "0",
        percent: int = 30,
    ) -> dict:
        """Build full translation + token-level immersion data for a given text."""
        dest = normalize_lang_code(dest_lang)
        src = normalize_lang_code(src_lang)

        if src == "auto":
            detected = self.detect_language(text)
            src = detected["lang"]

        tokens, total_translatable = assign_word_ranks(tokenize_text(text), seed_key=seed_key)

        if src == dest:
            rendered, count = render_tokens_at_percent(
                tokens, total_translatable, percent, full_translation=text
            )
            return {
                "src_lang": src,
                "src_lang_name": LANGUAGES.get(src, src),
                "dest_lang": dest,
                "dest_lang_name": LANGUAGES.get(dest, dest),
                "same_language": True,
                "full_translation": text,
                "total_translatable": total_translatable,
                "tokens": tokens,
                "percent": max(0, min(100, int(percent))),
                "rendered_text": rendered,
                "translated_count": count,
            }

        full_res = self.translate_text(text, dest_lang=dest, src_lang=src)
        unique_lower_words = list(
            dict.fromkeys(
                tok["text"].lower() for tok in tokens if tok["is_translatable"]
            )
        )
        word_map = self.translate_words_batch(unique_lower_words, src_lang=src, dest_lang=dest)

        enriched_tokens: list[dict] = []
        for tok in tokens:
            item = dict(tok)
            if item["is_translatable"]:
                tr_word, pron = word_map.get(item["text"].lower(), (item["text"], ""))
                item["translated"] = match_capitalization(item["text"], tr_word)
                item["pronunciation"] = pron
            else:
                item["translated"] = None
                item["pronunciation"] = ""
            enriched_tokens.append(item)

        rendered, count = render_tokens_at_percent(
            enriched_tokens,
            total_translatable,
            percent,
            full_translation=full_res["translated"],
        )

        return {
            "src_lang": src,
            "src_lang_name": LANGUAGES.get(src, src),
            "dest_lang": dest,
            "dest_lang_name": LANGUAGES.get(dest, dest),
            "same_language": False,
            "full_translation": full_res["translated"],
            "total_translatable": total_translatable,
            "tokens": enriched_tokens,
            "percent": max(0, min(100, int(percent))),
            "rendered_text": rendered,
            "translated_count": count,
        }
