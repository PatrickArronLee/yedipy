"""Only display well-formed X12 identifiers. Missing separators can join them to values."""

import re


def display_segment_id(identifier: str) -> str | None:
    return identifier if re.fullmatch(r"[A-Z][A-Z0-9]{1,2}", identifier) else None


def display_transaction_id(identifier: str | None) -> str | None:
    return identifier if identifier and re.fullmatch(r"[0-9]{3}", identifier) else None
