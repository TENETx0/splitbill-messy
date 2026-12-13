import re

RUPEE_AMOUNT = re.compile(r"^(?:0|[1-9][0-9]*)\.[0-9]{2}$")


def parse_rupees(value):
    if not isinstance(value, str) or RUPEE_AMOUNT.fullmatch(value) is None:
        raise ValueError("amount")
    rupees, cents = value.split(".")
    amount_cents = int(rupees) * 100 + int(cents)
    if amount_cents <= 0:
        raise ValueError("amount")
    return amount_cents


def to_float(value):
    """Compatibility helper; strict string parsing is preferred."""
    return parse_rupees(value) / 100


def round_rupees(value):
    return parse_rupees(value) / 100


def as_money(value):
    if isinstance(value, str):
        cents = parse_rupees(value)
    else:
        cents = int(round(value * 100))
    return f"{cents // 100}.{cents % 100:02d}"
