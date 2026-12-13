from zoneinfo import ZoneInfo

import pytest

from tandem_mcp.dates import Invalid, timestamp

MADRID = ZoneInfo("Europe/Madrid")


@pytest.mark.parametrize(
    "value,reason",
    [
        ("2026-03-29T02:30", "inexistente"),
        ("2026-10-25T02:30", "ambigua"),
        ("2026-02-30T00:00", "fecha"),
    ],
)
def test_local(value, reason):
    with pytest.raises(Invalid, match=reason):
        timestamp(value, MADRID)


def test_offsets():
    assert timestamp("2026-10-25T02:30+02:00") != timestamp("2026-10-25T02:30+01:00")
    assert timestamp("11/12/2026 20:00", MADRID) == timestamp("2026-12-11T19:00Z")
    with pytest.raises(Invalid, match="zona"):
        timestamp("2026-12-11T19:00")
