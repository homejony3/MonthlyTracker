from dataclasses import dataclass


@dataclass
class Category:
    """A classification label for a transaction."""

    id: int | None
    name: str  # 1-30 characters, letters/numbers/spaces/hyphens
    is_default: bool  # True for pre-seeded categories
