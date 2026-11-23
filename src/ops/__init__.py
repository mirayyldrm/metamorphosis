"""Pure image operations, one module per topic. Importing a module registers its operations."""

_loaded = False


def load_all() -> None:
    """Import every ops module once so all operations are in the registry."""
    global _loaded
    if _loaded:
        return
    from ops import basics, intensity  # noqa: F401  (imports register operations)

    _loaded = True
