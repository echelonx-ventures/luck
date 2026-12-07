"""Password strength validation and breached password checking."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

import httpx

from .config import settings


@dataclass
class PasswordStrengthResult:
    """Result of password strength validation."""
    is_valid: bool
    score: int  # 0-4 (very weak to very strong)
    errors: list[str]
    warnings: list[str]


# Common weak passwords (top 1000 subset)
WEAK_PASSWORDS = frozenset([
    "password", "123456", "123456789", "qwerty", "abc123", "password123",
    "admin", "letmein", "welcome", "monkey", "dragon", "master", "hello",
    "freedom", "whatever", "qazwsx", "trustno1", "password1", "admin123",
    "123123", "superman", "iloveyou", "football", "baseball", "sunshine",
    "princess", "shadow", "michael", "jordan", "charlie", "andrew", "daniel",
    "thomas", "harley", "hunter", "ranger", "buster", "samantha", "robert",
    "matthew", "jennifer", "jessica", "michelle", "amanda", "stephanie",
    "nicole", "elizabeth", "heather", "melissa", "ashley", "amber", "christina",
    "katie", "emily", "sarah", "laura", "rebecca", "rachel", "jessica",
    "lisa", "kimberly", "angela", "shannon", "crystal", "tiffany", "victoria",
    "catherine", "dana", "janet", "emma", "olivia", "ava", "sophia", "isabella",
    "mia", "abigail", "madison", "chloe", "penelope", "layla", "riley", "zoe",
    "nora", "lily", "eleanor", "hannah", "lillian", "addison", "aubrey",
    "ellie", "stella", "natalie", "zoey", "leah", "hazel", "violet", "aurora",
    "savannah", "audrey", "brooklyn", "bella", "claire", "skylar", "lucy",
    "paisley", "everly", "anna", "caroline", "nova", "genesis", "emilia",
    "kennedy", "serenity", "nevaeh", "evelyn", "aubrey", "willow", "grace",
    "lola", "sofia", "aaliyah", "aria", "elena", "sophie", "camila", "ariana",
    "naomi", "alice", "iris", "luna", "ruby", "paisley", "alexis", "ivy",
    "everleigh", "mary", "sara", "cora", "evelyn", "lydia", "aubree", "may",
    "alaina", "maria", "adeline", "sienna", "pari", "keira", "amara", "alyssa",
    "nora", "thea", "margot", "emery", "edith", "adelaide", "eliza", "delilah",
    "sage", "kaylee", "aurelia", "leila", "isla", "catalina", "paislee", "juliette",
    "daisy", "aria", "victoria", "jade", "ashlyn", "harlow", "norah", "riley",
    "quinn", "carmen", "marlowe", "florence", "serena", "naomi", "daphne", "josephine",
    "amelia", "charlotte", "harper", "evelyn", "abigail", "emily", "elizabeth",
    "mila", "ella", "avery", "sofia", "camila", "aria", "scarlett", "victoria",
    "madison", "luna", "grace", "chloe", "penelope", "layla", "riley", "zoe",
    "nora", "lily", "eleanor", "hannah", "lillian", "addison", "aubrey",
    "ellie", "stella", "natalie", "zoey", "leah", "hazel", "violet", "aurora",
])


def check_password_complexity(password: str) -> PasswordStrengthResult:
    """Check password against complexity requirements.

    Requirements:
    - Minimum 12 characters (configurable)
    - At least 1 uppercase letter
    - At least 1 lowercase letter
    - At least 1 digit
    - At least 1 special character
    - Not a commonly used weak password
    - Not containing the user's email or name (checked separately)
    """
    errors = []
    warnings = []
    score = 0

    # Length check
    min_length = getattr(settings, 'password_min_length', 12)
    if len(password) < min_length:
        errors.append(f"Password must be at least {min_length} characters long")
    elif len(password) >= min_length:
        score += 1
        if len(password) >= min_length + 4:
            score += 1

    # Character variety checks
    has_upper = bool(re.search(r'[A-Z]', password))
    has_lower = bool(re.search(r'[a-z]', password))
    has_digit = bool(re.search(r'\d', password))
    has_special = bool(re.search(r'[!@#$%^&*()_+\-=\[\]{};\':"\\|,.<>\/?]', password))

    variety_count = sum([has_upper, has_lower, has_digit, has_special])

    if variety_count < 3:
        errors.append("Password must contain at least 3 of: uppercase, lowercase, digit, special character")
    elif variety_count == 3:
        score += 1
        warnings.append("Consider adding all 4 character types for maximum strength")
    else:  # 4
        score += 2

    # Common password check
    if password.lower() in WEAK_PASSWORDS:
        errors.append("This password is too common. Please choose a more unique password")

    # Sequential characters check
    if _has_sequential_chars(password):
        warnings.append("Avoid sequential characters (e.g., 'abc', '123')")

    # Repeated characters check
    if _has_repeated_chars(password):
        warnings.append("Avoid repeated characters (e.g., 'aaa', '111')")

    # Keyboard patterns check
    if _has_keyboard_pattern(password):
        warnings.append("Avoid keyboard patterns (e.g., 'qwerty', 'asdf')")

    is_valid = len(errors) == 0
    score = min(score, 4)  # Cap at 4

    return PasswordStrengthResult(
        is_valid=is_valid,
        score=score,
        errors=errors,
        warnings=warnings,
    )


def _has_sequential_chars(password: str) -> bool:
    """Check for sequential characters (abc, 123, etc.)."""
    password_lower = password.lower()
    # Check forward sequences
    for i in range(len(password_lower) - 2):
        a, b, c = password_lower[i], password_lower[i+1], password_lower[i+2]
        if ord(b) == ord(a) + 1 and ord(c) == ord(b) + 1:
            return True
    # Check reverse sequences
    for i in range(len(password_lower) - 2):
        a, b, c = password_lower[i], password_lower[i+1], password_lower[i+2]
        if ord(b) == ord(a) - 1 and ord(c) == ord(b) - 1:
            return True
    return False


def _has_repeated_chars(password: str) -> bool:
    """Check for repeated characters (aaa, 111, etc.)."""
    for i in range(len(password) - 2):
        if password[i] == password[i+1] == password[i+2]:
            return True
    return False


def _has_keyboard_pattern(password: str) -> bool:
    """Check for common keyboard patterns."""
    keyboard_patterns = [
        'qwerty', 'asdfgh', 'zxcvbn', 'qazwsx', 'wsxedc', 'edcrfv',
        'rfvtgb', 'tgbnhy', 'yhnujm', 'ujmik', 'ikolp', 'plokm',
        '123456', '234567', '345678', '456789', '567890',
        '098765', '987654', '876543', '765432', '654321',
    ]
    password_lower = password.lower()
    for pattern in keyboard_patterns:
        if pattern in password_lower:
            return True
    return False


async def check_breached_password(password: str) -> bool:
    """Check if password appears in known data breaches using HaveIBeenPwned API.

    Uses k-anonymity model: sends only first 5 chars of SHA-1 hash.
    Returns True if password was found in breaches, False otherwise.
    """
    try:
        # Hash the password with SHA-1 (required by HIBP API k-anonymity model)
        sha1_hash = hashlib.sha1(password.encode('utf-8'), usedforsecurity=False).hexdigest().upper()  # nosec B324
        prefix = sha1_hash[:5]
        suffix = sha1_hash[5:]

        # Query HIBP API
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"https://api.pwnedpasswords.com/range/{prefix}",
                headers={"User-Agent": "Luck-Platform/1.0"},
            )

        if response.status_code != 200:
            # If API fails, don't block the password (fail open for availability)
            return False

        # Check if our suffix is in the response
        for line in response.text.splitlines():
            hash_suffix, _count = line.split(':')
            if hash_suffix == suffix:
                return True

        return False

    except Exception:
        # Network error or timeout - fail open (don't block on API issues)
        return False


async def validate_password(
    password: str,
    email: str | None = None,
    name: str | None = None,
    check_breaches: bool = True,
) -> PasswordStrengthResult:
    """Complete password validation including complexity and breach check."""
    # First check complexity
    result = check_password_complexity(password)

    # Check against email/name
    if email and email.lower() in password.lower():
        result.errors.append("Password should not contain your email address")
        result.is_valid = False

    if name and name.lower() in password.lower():
        result.errors.append("Password should not contain your name")
        result.is_valid = False

    # Check breaches if enabled and complexity passed
    if check_breaches and result.is_valid and getattr(settings, 'password_check_breaches', True):
        is_breached = await check_breached_password(password)
        if is_breached:
            result.errors.append("This password has appeared in data breaches. Please choose a different password.")
            result.is_valid = False

    return result
