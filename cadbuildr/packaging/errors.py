"""Named errors: every packaging failure says what is wrong and how to fix it."""

from __future__ import annotations

from cadbuildr.flatpack.errors import FlatpackError


class PackagingError(FlatpackError):
    """Base of every packaging error (a ``FlatpackError``, so flatpack's
    nesting and export code paths report it the same way)."""


class UnknownBoard(PackagingError):
    """A board, flute, grade or sheet-size key that is not in the table."""


class DimensionError(PackagingError):
    """Internal dimensions (or a derived panel / flap) that cannot make the style."""


class DielineError(PackagingError):
    """A dieline that is not one connected blank (unknown panel, a fold between
    panels that do not share the crease, a second root)."""


class InsertError(PackagingError):
    """An insert that cannot be cut (cut-outs off the pad, slots that cut a strip in two)."""
