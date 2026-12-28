"""Runtime plugin discovery via the ``lich.plugins`` entry-points group.

A plugin exposes an object with ``register(app, container)``:

    # plugin pyproject.toml
    [project.entry-points."lich.plugins"]
    my_plugin = "my_plugin:plugin"
"""
import logging
from importlib.metadata import entry_points
from typing import List, Protocol

from fastapi import FastAPI

from lich_core.container import Container

logger = logging.getLogger("lich_core.plugins")

GROUP = "lich.plugins"


def load_plugins(app: FastAPI, container: Container) -> List[str]:
    """Load every installed lich plugin. Returns names of successfully registered plugins.

    A broken plugin is logged and skipped — one bad install must not brick the app.
    """
    loaded: List[str] = []
    for ep in entry_points(group=GROUP):
        try:
            plugin = ep.load()
            register = getattr(plugin, "register", None)
            if register is None:
                logger.warning("lich plugin %r has no register(app, container); skipped", ep.name)
                continue
            register(app, container)
            loaded.append(ep.name)
        except Exception:
            logger.exception("lich plugin %r failed to load; skipped", ep.name)
    return loaded


class LichPlugin(Protocol):
    """Runtime plugin contract."""

    def register(self, app: FastAPI, container: Container) -> None: ...
