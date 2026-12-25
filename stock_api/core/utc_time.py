"""Parse the UTC timestamps stored in MySQL DATETIME fields."""

from datetime import UTC, datetime


def parse_utc_datetime(value: object) -> datetime | None:
    try:
        parsed = value if isinstance(value, datetime) else datetime.fromisoformat(str(value).strip())
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        return parsed.astimezone(UTC).replace(tzinfo=None)
    return parsed
