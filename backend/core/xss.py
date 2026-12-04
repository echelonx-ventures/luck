"""XSS sanitization utilities for text inputs.

Provides safe HTML sanitization using bleach with configurable policies
for different input contexts (plain text, rich text, etc.).
"""
from __future__ import annotations

import bleach
from bleach.css_sanitizer import CSSSanitizer
from typing import Optional

# Default allowed tags for rich text (e.g., chat messages, descriptions)
RICH_TEXT_TAGS = [
    "p", "br", "strong", "em", "u", "s", "blockquote",
    "ul", "ol", "li", "h1", "h2", "h3", "h4", "h5", "h6",
    "a", "code", "pre", "span", "div",
]

# Default allowed attributes for rich text
RICH_TEXT_ATTRIBUTES = {
    "a": ["href", "title", "target", "rel"],
    "span": ["class"],
    "div": ["class"],
    "code": ["class"],
    "pre": ["class"],
    "*": ["class", "id"],  # Global attributes
}

# Default allowed CSS properties (for style attribute if needed)
ALLOWED_CSS_PROPERTIES = [
    "color", "background-color", "font-weight", "font-style",
    "text-decoration", "text-align", "margin", "padding",
]

# Strict policy - no HTML allowed, only plain text
STRICT_POLICY = {
    "tags": [],
    "attributes": {},
    "strip": True,
}

# Rich text policy - allows basic formatting
RICH_TEXT_POLICY = {
    "tags": RICH_TEXT_TAGS,
    "attributes": RICH_TEXT_ATTRIBUTES,
    "css_sanitizer": CSSSanitizer(allowed_css_properties=ALLOWED_CSS_PROPERTIES),
    "strip": True,
}

# Link-only policy - only allows <a> tags
LINK_POLICY = {
    "tags": ["a"],
    "attributes": {"a": ["href", "title", "target", "rel"]},
    "strip": True,
}


def sanitize_html(
    text: str,
    policy: str = "strict",
    custom_tags: Optional[list[str]] = None,
    custom_attributes: Optional[dict[str, list[str]]] = None,
) -> str:
    """Sanitize HTML input based on specified policy.

    Args:
        text: Input text to sanitize
        policy: One of "strict", "rich_text", "link_only", or "custom"
        custom_tags: Custom allowed tags (when policy="custom")
        custom_attributes: Custom allowed attributes (when policy="custom")

    Returns:
        Sanitized text safe for rendering
    """
    if not text:
        return ""

    if policy == "strict":
        return bleach.clean(text, **STRICT_POLICY)
    elif policy == "rich_text":
        return bleach.clean(text, **RICH_TEXT_POLICY)
    elif policy == "link_only":
        return bleach.clean(text, **LINK_POLICY)
    elif policy == "custom":
        tags = custom_tags or []
        attributes = custom_attributes or {}
        return bleach.clean(text, tags=tags, attributes=attributes, strip=True)
    else:
        # Default to strict
        return bleach.clean(text, **STRICT_POLICY)


def sanitize_plain_text(text: str) -> str:
    """Sanitize input as plain text (no HTML allowed).

    Strips all HTML tags and returns plain text.
    """
    return sanitize_html(text, policy="strict")


def sanitize_rich_text(text: str) -> str:
    """Sanitize input as rich text (basic formatting allowed)."""
    return sanitize_html(text, policy="rich_text")


def sanitize_link_only(text: str) -> str:
    """Sanitize input allowing only links."""
    return sanitize_html(text, policy="link_only")


# Pydantic validators for common use cases
def make_xss_validator(policy: str = "strict"):
    """Create a Pydantic field validator for XSS sanitization.

    Usage:
        from pydantic import field_validator

        class MyModel(BaseModel):
            description: str

            _sanitize_description = field_validator("description", mode="before")(make_xss_validator("rich_text"))
    """
    def validator(cls, v: str) -> str:
        return sanitize_html(v, policy=policy)
    return validator


# Common field sanitizers
sanitize_field_strict = make_xss_validator("strict")
sanitize_field_rich = make_xss_validator("rich_text")
sanitize_field_link = make_xss_validator("link_only")