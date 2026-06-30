def normalize_name(value: str) -> str:
    """Normalize a display name for stable comparisons."""

    return " ".join(value.strip().split()).title()
