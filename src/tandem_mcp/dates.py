import re
from datetime import UTC, datetime
from zoneinfo import ZoneInfo


class Invalid(ValueError):
    """Only fixed, non-identifying messages are safe for the CLI and MCP."""


def utc(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def timestamp(value: str, zone: ZoneInfo | None = None, *, query=False) -> str:
    if not query:
        value = re.sub(r"^(\d\d)[/.-](\d\d)[/.-](\d{4})", r"\3-\2-\1", value)
    if not re.fullmatch(
        r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(?::\d\d(?:\.\d{1,6})?)?(?:Z|[+-]\d\d:[0-5]\d)?",
        value,
    ):
        raise Invalid("Formato de fecha no admitido.")
    try:
        dt = datetime.fromisoformat(value)
        if dt.tzinfo:
            return utc(dt)
        if not zone:
            raise Invalid("Falta zona horaria o desfase explícito.")
        # Both folds map to the same UTC instant except at a clock transition.
        candidates = set()
        for fold in (0, 1):
            instant = dt.replace(tzinfo=zone, fold=fold).astimezone(UTC)
            if instant.astimezone(zone).replace(tzinfo=None) == dt:
                candidates.add(utc(instant))
        if not candidates:
            raise Invalid("Hora local inexistente.")
        if len(candidates) > 1:
            raise Invalid("Hora local ambigua. Se necesita el desfase.")
        return candidates.pop()
    except Invalid:
        raise
    except (ValueError, OverflowError):
        raise Invalid("Hora o fecha inválida.") from None
