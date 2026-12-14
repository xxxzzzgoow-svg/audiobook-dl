from audiobookdl import __version__


def test_version_is_at_least_current_release():
    """Releases through 0.7.7 still reported 0.7.3 (#147)."""
    parts = tuple(int(piece) for piece in __version__.split("."))
    assert parts >= (0, 7, 7)
