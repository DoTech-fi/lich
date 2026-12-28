from unittest.mock import MagicMock, patch

from fastapi import FastAPI

from lich_core.container import Container
from lich_core.plugins import load_plugins


def _entry_point(plugin) -> MagicMock:
    ep = MagicMock()
    ep.name = "demo"
    ep.load.return_value = plugin
    return ep


def test_plugins_register_with_app_and_container():
    class Plugin:
        def __init__(self):
            self.seen = None

        def register(self, app, container):
            self.seen = (app, container)

    plugin = Plugin()
    app, container = FastAPI(), Container()
    with patch("lich_core.plugins.entry_points", return_value=[_entry_point(plugin)]):
        loaded = load_plugins(app, container)
    assert loaded == ["demo"]
    assert plugin.seen == (app, container)


def test_plugin_without_register_is_skipped_not_fatal():
    app, container = FastAPI(), Container()
    with patch("lich_core.plugins.entry_points", return_value=[_entry_point(object())]):
        assert load_plugins(app, container) == []


def test_no_plugins_installed():
    with patch("lich_core.plugins.entry_points", return_value=[]):
        assert load_plugins(FastAPI(), Container()) == []
