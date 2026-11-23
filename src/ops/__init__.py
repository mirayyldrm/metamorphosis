"""Pure image operations, one module per topic. Importing a module registers its operations."""

_loaded = False


def load_all() -> None:
    """Import every ops module once so all operations are in the registry."""
    global _loaded
    if _loaded:
        return
    # Import order = order in the operations tree.
    from ops import basics, affine, intensity, filters, histogram, morphology, caravaggio, noise, escher, mondrian, matisse, botticelli  # noqa: F401, I001

    _loaded = True
