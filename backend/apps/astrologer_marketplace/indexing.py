"""Classical text indexing pipeline (M4).

Provides:
- Loading classical astrology texts from files/data sources
- Parsing structured texts (Parashara, Phaladeepika, Saravali, etc.)
- Chunking and embedding for RAG
- Incremental updates with content hashing
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from apps.astrologer_marketplace.models import ClassicalText
from apps.astrologer_marketplace.vector_store import (
    compute_content_hash,
    create_classical_text_embeddings,
    rebuild_all_classical_text_embeddings,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

# ---------------------------------------------------------------------------
# Data Structures
# ---------------------------------------------------------------------------

@dataclass
class TextSegment:
    """A segment of classical text."""
    source: str           # e.g., "parashara", "phaladeepika"
    book: str | None      # Book/section name
    chapter: str | None   # Chapter/adhikara
    verse: str | None     # Verse/sutra number
    title: str | None     # Descriptive title
    content: str          # Actual text content
    language: str = "sa"  # Language code
    tags: list[str] | None = None


# ---------------------------------------------------------------------------
# Built-in Classical Texts (Minimal Seed Data)
# ---------------------------------------------------------------------------

# These are representative samples - in production, load from full text files
CLASSICAL_TEXTS_SEED = [
    # Brihat Parashara Hora Shastra - Seeds
    TextSegment(
        source="brihat_parashara_hora_shastra",
        book="Book 1",
        chapter="Chapter 1",
        verse="1",
        title="Invocation and Purpose",
        content=(
            "Having paid obeisance to the lotus feet of the Supreme Lord, "
            "I shall now expound the science of Hora (astrology) as taught by "
            "the sages, for the welfare of all beings."
        ),
        language="sa",
        tags=["introduction", "purpose", "astrology"],
    ),
    TextSegment(
        source="brihat_parashara_hora_shastra",
        book="Book 1",
        chapter="Chapter 3",
        verse="1-5",
        title="Planetary Characters",
        content=(
            "The Sun is the king of planets, represents the soul, has bilious "
            "temperament, is strong during day, and represents the father. "
            "The Moon is the queen, represents the mind, has phlegmatic "
            "temperament, is strong during night, and represents the mother."
        ),
        language="sa",
        tags=["planets", "sun", "moon", "characteristics"],
    ),
    TextSegment(
        source="brihat_parashara_hora_shastra",
        book="Book 2",
        chapter="Chapter 10",
        verse="1-10",
        title="Vimshottari Dasha System",
        content=(
            "The Vimshottari Dasha system spans 120 years. "
            "The order of planetary periods is: Ketu (7), Venus (20), Sun (6), "
            "Moon (10), Mars (7), Rahu (18), Jupiter (16), Saturn (19), "
            "Mercury (17). The starting point is determined by the Moon's "
            "nakshatra at birth."
        ),
        language="sa",
        tags=["dasha", "vimshottari", "nakshatra", "periods"],
    ),
    TextSegment(
        source="brihat_parashara_hora_shastra",
        book="Book 2",
        chapter="Chapter 13",
        verse="1-15",
        title="Raja Yoga Formations",
        content=(
            "When the lords of Kendra (1, 4, 7, 10) and Trikona (1, 5, 9) "
            "associate by conjunction, mutual aspect, or exchange, Raja Yoga is "
            "formed. This bestows kingship, authority, and success. The most "
            "powerful is when the 9th and 10th lords conjoin in a Kendra or "
            "Trikona."
        ),
        language="sa",
        tags=["yoga", "raja_yoga", "kendra", "trikona", "lordship"],
    ),
    TextSegment(
        source="brihat_parashara_hora_shastra",
        book="Book 2",
        chapter="Chapter 14",
        verse="1-12",
        title="Dhana Yoga (Wealth Combinations)",
        content=(
            "When the 2nd lord (wealth) and 11th lord (gains) associate with "
            "the 1st, 5th, or 9th lords, Dhana Yoga forms. Also when the 9th "
            "lord is in the 2nd house with benefic aspect, or when Jupiter "
            "(significator of wealth) is strong in Kendra/Trikona."
        ),
        language="sa",
        tags=["yoga", "dhana_yoga", "wealth", "jupiter"],
    ),

    # Phaladeepika - Seeds
    TextSegment(
        source="phaladeepika",
        book="Chapter 1",
        chapter="Chapter 1",
        verse="1-3",
        title="Planetary Strengths",
        content=(
            "A planet is strong when in its own sign, exaltation, Moolatrikona, "
            "or friendly sign. It is weak in debilitation, enemy sign, or "
            "combust. The Sun is exalted in Aries, debilitated in Libra. "
            "The Moon is exalted in Taurus, debilitated in Scorpio."
        ),
        language="sa",
        tags=["planets", "strength", "exaltation", "debilitation", "moolatrikona"],
    ),
    TextSegment(
        source="phaladeepika",
        book="Chapter 6",
        chapter="Chapter 6",
        verse="1-8",
        title="Gaja Kesari Yoga",
        content=(
            "When Jupiter is in a Kendra (1, 4, 7, 10) from the Moon, "
            "Gaja Kesari Yoga is formed. The native becomes wealthy, "
            "intelligent, and respected like an elephant among men. This yoga "
            "is cancelled if Jupiter is debilitated, combust, or in enemy sign."
        ),
        language="sa",
        tags=["yoga", "gaja_kesari", "jupiter", "moon", "kendra"],
    ),
    TextSegment(
        source="phaladeepika",
        book="Chapter 6",
        chapter="Chapter 6",
        verse="9-12",
        title="Chandra Mangal Yoga",
        content=(
            "When Moon and Mars are together in the same house, or mutually "
            "aspect each other, Chandra Mangal Yoga forms. The native gains "
            "wealth through liquids, real estate, or maternal relatives. This "
            "yoga is strong when both planets are in own/exaltation signs."
        ),
        language="sa",
        tags=["yoga", "chandra_mangal", "moon", "mars", "wealth"],
    ),

    # Saravali - Seeds
    TextSegment(
        source="saravali",
        book="Chapter 12",
        chapter="Chapter 12",
        verse="1-6",
        title="House Significations",
        content=(
            "The 1st house represents body, appearance, character. "
            "The 2nd: wealth, speech, family. "
            "The 3rd: siblings, courage, communication. "
            "The 4th: mother, home, vehicles, happiness. "
            "The 5th: children, intelligence, creativity, past life merit. "
            "The 6th: enemies, debts, diseases. "
            "The 7th: spouse, partnerships, business. "
            "The 8th: longevity, transformation, inheritance. "
            "The 9th: father, guru, fortune, dharma. "
            "The 10th: career, reputation, authority. "
            "The 11th: gains, friends, aspirations. "
            "The 12th: losses, moksha, foreign lands."
        ),
        language="sa",
        tags=["houses", "bhava", "significations"],
    ),
    TextSegment(
        source="saravali",
        book="Chapter 18",
        chapter="Chapter 18",
        verse="1-10",
        title="Planetary Aspects (Drishti)",
        content=(
            "All planets aspect the 7th house (full aspect). "
            "Additionally: Mars aspects 4th and 8th; Jupiter aspects 5th and 9th; "
            "Saturn aspects 3rd and 10th; Rahu/Ketu aspect 5th and 9th "
            "(like Jupiter). The aspect strength is full at exact degree, "
            "half at halfway, quarter at quarter."
        ),
        language="sa",
        tags=["aspects", "drishti", "mars", "jupiter", "saturn", "rahu", "ketu"],
    ),

    # Jaimini Sutras - Seeds
    TextSegment(
        source="jaimini_sutras",
        book="Chapter 1",
        chapter="Chapter 1",
        verse="1.1.1-5",
        title="Karaka (Significator) System",
        content=(
            "In Jaimini system, planets become karakas based on degrees: "
            "Atmakaraka (highest degree), Amatyakaraka (2nd highest), "
            "Bhratrikaraka (3rd), Matrikaraka (4th), Putrakaraka (5th), "
            "Gnathikaraka (6th), Darakaraka (7th). The Atmakaraka represents "
            "the soul's desire and is the most important."
        ),
        language="sa",
        tags=["jaimini", "karaka", "atmakaraka", "significators"],
    ),
    TextSegment(
        source="jaimini_sutras",
        book="Chapter 1",
        chapter="Chapter 1",
        verse="1.2.1-4",
        title="Raja Yoga in Jaimini",
        content=(
            "When Atmakaraka and Amatyakaraka are in Kendra/Trikona to each "
            "other, or conjoin, or mutually aspect, Raja Yoga forms. Also "
            "when Atmakaraka is in a Kendra from Lagna and Amatyakaraka is in "
            "a Trikona from it. The strength depends on the signs and aspects "
            "involved."
        ),
        language="sa",
        tags=["jaimini", "raja_yoga", "atmakaraka", "amatyakara", "kendra", "trikona"],
    ),

    # Brihat Jataka - Seeds
    TextSegment(
        source="brihat_jataka",
        book="Chapter 1",
        chapter="Chapter 1",
        verse="1-4",
        title="Nakshatra Characteristics",
        content=(
            "The 27 nakshatras each have unique characteristics. "
            "Ashwini: swift healing, transportation. "
            "Bharani: bearing, creativity, death/rebirth. "
            "Krittika: cutting, purification, leadership. "
            "Rohini: growth, beauty, fertility. "
            "Mrigashira: searching, curiosity, gentleness. "
            "Ardra: storm, transformation, intensity. "
            "Punarvasu: renewal, return, wisdom. "
            "Pushya: nourishment, support, priesthood. "
            "Ashlesha: coiling, penetration, mysticism."
        ),
        language="sa",
        tags=["nakshatra", "characteristics", "ashwini", "rohini", "pushya"],
    ),

    # Naadi Astrology concepts
    TextSegment(
        source="naadi_astrology",
        book="General",
        chapter="Principles",
        verse="1-3",
        title="Naadi Leaf Reading Principles",
        content=(
            "Naadi astrology uses ancient palm leaf manuscripts containing "
            "predictions for individuals based on thumb impressions. "
            "The leaves are organized by planetary combinations and nakshatra "
            "positions. Each leaf contains specific life events: birth details, "
            "family, career, marriage, children, health, and spiritual path. "
            "The readings are remarkably specific to the individual."
        ),
        language="sa",
        tags=["naadi", "palm_leaf", "thumb_impression", "predictions"],
    ),
]


# ---------------------------------------------------------------------------
# Indexing Functions
# ---------------------------------------------------------------------------

async def seed_classical_texts(
    db: AsyncSession,
    tenant_id: int,
    overwrite: bool = False,
) -> int:
    """Seed the database with built-in classical texts.

    Returns number of texts inserted.
    """
    count = 0

    for segment in CLASSICAL_TEXTS_SEED:
        # Check if already exists
        existing_result = await db.execute(
            select(ClassicalText).where(
                ClassicalText.source == segment.source,
                ClassicalText.chapter == segment.chapter,
                ClassicalText.verse == segment.verse,
                ClassicalText.tenant_id == tenant_id,
            )
        )
        existing = existing_result.scalar_one_or_none()

        if existing and not overwrite:
            continue

        if existing:
            await db.delete(existing)
            await db.flush()

        text = ClassicalText(
            tenant_id=tenant_id,
            source=segment.source,
            book=segment.book,
            chapter=segment.chapter,
            verse=segment.verse,
            title=segment.title,
            content=segment.content,
            language=segment.language,
            tags=segment.tags or [],
            is_verified=True,  # Seed data is verified
        )
        db.add(text)
        count += 1

    await db.commit()
    return count


async def load_texts_from_json(
    db: AsyncSession,
    tenant_id: int,
    file_path: Path,
    overwrite: bool = False,
) -> int:
    """Load classical texts from a JSON file.

    Expected JSON structure:
    [
        {
            "source": "parashara",
            "book": "Book 1",
            "chapter": "Chapter 1",
            "verse": "1",
            "title": "Title",
            "content": "Text content...",
            "language": "sa",
            "tags": ["tag1", "tag2"]
        },
        ...
    ]

    Returns number of texts inserted.
    """
    with file_path.open(encoding="utf-8") as f:
        data = json.load(f)

    count = 0
    for item in data:
        segment = TextSegment(
            source=item["source"],
            book=item.get("book"),
            chapter=item.get("chapter"),
            verse=item.get("verse"),
            title=item.get("title"),
            content=item["content"],
            language=item.get("language", "sa"),
            tags=item.get("tags"),
        )

        existing_result = await db.execute(
            select(ClassicalText).where(
                ClassicalText.source == segment.source,
                ClassicalText.chapter == segment.chapter,
                ClassicalText.verse == segment.verse,
                ClassicalText.tenant_id == tenant_id,
            )
        )
        existing = existing_result.scalar_one_or_none()

        if existing and not overwrite:
            continue

        if existing:
            await db.delete(existing)
            await db.flush()

        text = ClassicalText(
            tenant_id=tenant_id,
            source=segment.source,
            book=segment.book,
            chapter=segment.chapter,
            verse=segment.verse,
            title=segment.title,
            content=segment.content,
            language=segment.language,
            tags=segment.tags or [],
            is_verified=item.get("is_verified", False),
        )
        db.add(text)
        count += 1

    await db.commit()
    return count


async def load_texts_from_directory(
    db: AsyncSession,
    tenant_id: int,
    directory: Path,
    overwrite: bool = False,
    file_pattern: str = "*.json",
) -> dict[str, int]:
    """Load all JSON text files from a directory.

    Returns dict with source -> count mapping.
    """
    results = {}

    for file_path in directory.glob(file_pattern):
        source_name = file_path.stem
        count = await load_texts_from_json(db, tenant_id, file_path, overwrite)
        results[source_name] = count

    return results


# ---------------------------------------------------------------------------
# Text Parsing Utilities
# ---------------------------------------------------------------------------

def parse_sanskrit_verse(text: str) -> list[TextSegment]:
    """Parse Sanskrit text with verse markers.

    Expects format like:
    || 1 || Sanskrit text ||
    || 2 || More text ||

    Returns list of TextSegment objects.
    """
    # Pattern to match verse markers like || 1 || or || 1-5 ||
    verse_pattern = r"\|\|\s*(\d+(?:-\d+)?)\s*\|\|\s*(.*?)(?=\|\|\s*\d+\s*\|\||$)"

    segments = []
    matches = re.findall(verse_pattern, text, re.DOTALL)

    for verse_num, content in matches:
        segments.append(TextSegment(
            source="parsed",
            chapter=None,
            verse=verse_num,
            title=None,
            content=content.strip(),
            language="sa",
        ))

    return segments


def parse_chapter_text(text: str, source: str) -> list[TextSegment]:
    """Parse text with chapter/verse structure.

    Expects format like:
    Chapter 1
    Verse 1. Content...
    Verse 2. Content...
    """
    segments = []

    # Split by chapter
    chapter_pattern = r"(?:Chapter|Adhyaya|Adhikara)\s+(\d+)"
    chapters = re.split(chapter_pattern, text)

    for i in range(1, len(chapters), 2):
        chapter_num = chapters[i]
        chapter_content = chapters[i + 1] if i + 1 < len(chapters) else ""

        # Split by verse
        verse_pattern = (
            r"(?:Verse|Sloka|Shloka)\s+(\d+(?:\.\d+)?)\.?\s*"
            r"(.*?)(?=(?:Verse|Sloka|Shloka)\s+\d+|$)"
        )
        verses = re.findall(verse_pattern, chapter_content, re.DOTALL)

        for verse_num, verse_content in verses:
            segments.append(TextSegment(
                source=source,
                chapter=f"Chapter {chapter_num}",
                verse=verse_num,
                title=None,
                content=verse_content.strip(),
                language="sa",
            ))

    return segments


# ---------------------------------------------------------------------------
# Incremental Indexing
# ---------------------------------------------------------------------------

async def index_new_texts(
    db: AsyncSession,
    tenant_id: int,
    texts: list[TextSegment],
    chunk_size: int = 512,
    chunk_overlap: int = 50,
) -> dict[str, int]:
    """Index new texts and create embeddings.

    Returns dict with 'texts' and 'chunks' counts.
    """
    text_count = 0
    chunk_count = 0

    for segment in texts:
        content_hash = compute_content_hash(segment.content)

        # Check if already indexed
        existing_result = await db.execute(
            select(ClassicalText).where(
                ClassicalText.source == segment.source,
                ClassicalText.chapter == segment.chapter,
                ClassicalText.verse == segment.verse,
                ClassicalText.tenant_id == tenant_id,
            )
        )
        existing = existing_result.scalar_one_or_none()

        if existing and existing.content_hash == content_hash:
            # Already indexed with same content
            continue

        if existing:
            # Update existing
            existing.content = segment.content
            existing.content_hash = content_hash
            existing.title = segment.title
            existing.book = segment.book
            existing.language = segment.language
            existing.tags = segment.tags or []
            existing.updated_at = db.func.now()
            await db.flush()
        else:
            # Create new
            text = ClassicalText(
                tenant_id=tenant_id,
                source=segment.source,
                book=segment.book,
                chapter=segment.chapter,
                verse=segment.verse,
                title=segment.title,
                content=segment.content,
                language=segment.language,
                tags=segment.tags or [],
                is_verified=False,
            )
            db.add(text)
            await db.flush()
            existing = text

        # Create embeddings
        embeddings = await create_classical_text_embeddings(
            db, existing.id, tenant_id, chunk_size, chunk_overlap, force=True
        )
        chunk_count += len(embeddings)
        text_count += 1

    await db.commit()
    return {"texts": text_count, "chunks": chunk_count}


async def full_reindex(
    db: AsyncSession,
    tenant_id: int,
    chunk_size: int = 512,
    chunk_overlap: int = 50,
) -> dict[str, int]:
    """Full reindex of all classical texts for a tenant.

    Returns dict with 'texts' and 'chunks' counts.
    """
    # Rebuild all embeddings
    chunks = await rebuild_all_classical_text_embeddings(
        db, tenant_id, chunk_size, chunk_overlap
    )

    # Count texts
    result = await db.execute(
        select(func.count()).select_from(ClassicalText).where(
            ClassicalText.tenant_id == tenant_id
        )
    )
    text_count = result.scalar_one()

    return {"texts": text_count, "chunks": chunks}


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

__all__ = [
    "CLASSICAL_TEXTS_SEED",
    "TextSegment",
    "full_reindex",
    "index_new_texts",
    "load_texts_from_directory",
    "load_texts_from_json",
    "parse_chapter_text",
    "parse_sanskrit_verse",
    "seed_classical_texts",
]
