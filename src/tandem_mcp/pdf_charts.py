"""Recognise the event strip of Spanish Tandem charts. Never digitise doses."""

from PIL import Image


def runs(columns, gap=0):
    """Inclusive pixel runs, bridging small gaps left by grid lines."""
    last = first = None
    for x in columns:
        if last is None or x - last > gap + 1:
            if last is not None:
                yield first, last
            first = x
        last = x
    if first is not None:
        yield first, last


LEFT, RIGHT = 56, 2296
AXIS = range(LEFT, RIGHT)


def minutes(x):
    return min(1440, max(0, round((x - LEFT) * 1440 / (RIGHT - LEFT))))


def detect(image: Image.Image, alert_minutes=()):
    """Return local minute spans or points. None means unknown layout."""
    if image.width != 2432 or not 968 <= image.height <= 973:
        return None
    px = image.convert("RGB").load()

    def score(y):
        return sum(px[x, y] == (138, 138, 138) for x in AXIS)

    y = max(range(737, 747), key=score)
    if score(y) < 2000:
        return None
    found = []

    def add(kind, x, end=None):
        a = minutes(x)
        b = minutes(end) if end is not None else None
        if kind in ("sleep", "exercise"):
            a, b = round(a / 5) * 5, round(b / 5) * 5
        if a < 1440 and (b is None or b > a):
            found.append((kind, a, b))

    # White arrows on a large teal square below the event strip.
    blue = (
        x
        for x in AXIS
        if sum(px[x, j] == (0, 86, 126) for j in range(y + 5, y + 32)) > 12
    )
    for a, b in runs(blue, 2):
        if 31 <= b - a <= 41:
            add("profile_change", (a + b) / 2)

    # Red hatching in the upper part of the basal panel, above basal bars.
    def hatched(x):
        return (
            sum(
                r > 230 and r - g > 28 and abs(g - b) < 9
                for r, g, b in (px[x, j] for j in range(y + 14, y + 60))
            )
            >= 7
        )

    for a, b in runs((x for x in AXIS if hatched(x)), 1):
        if b - a >= 5:
            add("suspension", a, b + 1)

    # Icons have a vertical stem at the event time. Square and cartridge
    # glyphs have distinct widths of dark ink. Overlapping glyphs may be hidden.
    stems = [
        a
        for a, b in runs(
            (x for x in AXIS if sum(px[x, j][0] < 155 for j in range(y - 22, y)) > 18),
            5,
        )
        if b - a < 10
    ]
    shades = list(runs((x for x in AXIS if px[x, y - 2] == (226, 226, 226)), 10))

    def ink(x):
        return sum(px[x, j][0] < 120 for j in range(y - 46, y - 4))

    for x in [LEFT, *stems]:
        blocks = [
            (a - x, b - x)
            for a, b in runs(
                i for i in range(x + 12, min(RIGHT, x + 79)) if ink(i) >= 12
            )
        ]
        stop = any(18 <= a <= 26 and 10 <= b - a <= 18 for a, b in blocks)
        maintenance = any(
            27 <= a <= 33 and 12 <= b - a <= 17 or 53 <= a <= 61 and 5 <= b - a <= 17
            for a, b in blocks
        )
        if stop:
            add("manual_stop", x)
        if maintenance:
            add("maintenance", x)
        # Background shading continues past the icon. Require a recognisable
        # cloud (short letters) or running icon, not just a grey duration.
        span = next(
            (
                (a, b)
                for a, b in shades
                if x <= a <= x + 115
                and b - x >= 42
                and b - a >= 16
                and not any(x < s < a for s in stems)
            ),
            None,
        )
        if span is None:
            continue
        end = span[1] + 1
        if RIGHT - end <= 5:
            end = RIGHT
        runner = any(24 <= a <= 33 and 2 <= b - a <= 7 for a, b in blocks)
        if runner and not stop and not maintenance:
            add("exercise", x, end)
        elif any(
            sum(3 <= ink(i) <= 11 for i in range(k, k + 35)) >= 18
            and sum(px[i, y - 44][0] < 220 for i in range(k, k + 35)) < 6
            for k in (x + 12, x + 41, x + 70)
            if k + 35 <= RIGHT + 20
        ):
            add("sleep", x, end)
    # Assign printed times only when a matching exclamation mark is visible.
    for minute in alert_minutes:
        x = LEFT + round((RIGHT - LEFT) * minute / 1440)
        if any(
            all(px[i, y - j][0] < 120 for j in (*range(17, 30), 10, 11))
            and all(px[i, y - j][0] > 140 for j in (13, 14))
            for i in range(x + 22, min(x + 96, RIGHT))
        ):
            found.append(("alert", minute, None))
    return sorted(set(found), key=lambda row: (row[1], row[0]))
