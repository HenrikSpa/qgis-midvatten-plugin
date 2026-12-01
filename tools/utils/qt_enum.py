"""Convert Qt enum values to plain ints on both PyQt5 and PyQt6."""

from typing import Any


def enum_to_int(value: Any) -> int:
    """Return the integer value of a Qt enum member (or of a plain int).

    PyQt5 enum members are ints already. PyQt6 members are Python
    enum.Enum/Flag members, which int() rejects, and carry the int in .value.
    """
    return int(getattr(value, "value", value))
