"""Internationalization (i18n) module for report generation.

Provides translation loading and lookup for multi-language PDF reports.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from functools import lru_cache


# Supported languages
SUPPORTED_LANGUAGES = ["en", "hi"]
DEFAULT_LANGUAGE = "en"


class TranslationLoader:
    """Loads and caches translation files."""

    def __init__(self, translations_dir: Path | None = None):
        if translations_dir is None:
            translations_dir = Path(__file__).parent / "translations"
        self.translations_dir = translations_dir
        self._cache: dict[str, dict] = {}

    def load(self, language: str) -> dict[str, Any]:
        """Load translation file for a language."""
        if language not in SUPPORTED_LANGUAGES:
            language = DEFAULT_LANGUAGE

        if language in self._cache:
            return self._cache[language]

        file_path = self.translations_dir / f"{language}.json"
        if not file_path.exists():
            # Fallback to default
            file_path = self.translations_dir / f"{DEFAULT_LANGUAGE}.json"

        with open(file_path, "r", encoding="utf-8") as f:
            translations = json.load(f)

        self._cache[language] = translations
        return translations

    def get(self, language: str, key: str, default: str = "") -> str:
        """Get a translation by dot-notation key (e.g., 'cover.title')."""
        translations = self.load(language)
        keys = key.split(".")
        value = translations
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default
            if value is None:
                return default
        return value if isinstance(value, str) else default

    def get_list(self, language: str, key: str, default: list | None = None) -> list:
        """Get a translation list by dot-notation key."""
        translations = self.load(language)
        keys = key.split(".")
        value = translations
        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
            else:
                return default or []
            if value is None:
                return default or []
        return value if isinstance(value, list) else (default or [])


# Global loader instance
_loader = TranslationLoader()


def get_loader() -> TranslationLoader:
    """Get the global translation loader."""
    return _loader


def t(language: str, key: str, default: str = "") -> str:
    """Shorthand for getting a translation."""
    return _loader.get(language, key, default)


def t_list(language: str, key: str, default: list | None = None) -> list:
    """Shorthand for getting a translation list."""
    return _loader.get_list(language, key, default)


def set_language(language: str) -> str:
    """Validate and return a supported language code."""
    return language if language in SUPPORTED_LANGUAGES else DEFAULT_LANGUAGE