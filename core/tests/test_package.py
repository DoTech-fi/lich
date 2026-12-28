"""Package metadata smoke tests."""


def test_version_importable():
    import lich_core

    assert lich_core.__version__ == "0.1.0"


def test_public_api_surface():
    import lich_core

    # Filled in by later tasks; the names must exist by end of Phase 0.
    for name in ("__version__",):
        assert hasattr(lich_core, name)
