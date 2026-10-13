"""AnyList tasks as a dataset for the pages.

AnyList has no public API; the unofficial ``anylist`` npm package is driven by
``anylist_items.js``, which writes the unchecked item names of one list as JSON
to a file, because the library also prints its own progress to stdout.
"""
import json
import logging
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, Mapping

from epd_server.source import DataSource, Fetcher

log = logging.getLogger("server")

SCRIPT = Path(__file__).with_name("anylist_items.js")
TIMEOUT_SECONDS = 60


def run_node(args: list[str], env: Mapping[str, str]) -> None:
    """Run the helper under node; it raises if node exits non-zero."""
    subprocess.run(
        ["node", *args], env={**os.environ, **env}, capture_output=True,
        text=True, check=True, timeout=TIMEOUT_SECONDS,
    )


class AnyListSource(DataSource):
    """Provides ``todo_items``: the unchecked item names of one AnyList list.

    A list that cannot be read is logged and drawn as empty, so an AnyList
    problem never stops the weather pages from rendering.
    """

    def __init__(
        self,
        email: str,
        password: str,
        list_name: str,
        runner: Callable[[list[str], Mapping[str, str]], None] = run_node,
    ):
        self.list_name = list_name
        self._env = {"ANYLIST_EMAIL": email, "ANYLIST_PASSWORD": password}
        self._runner = runner

    def datasets(self) -> Mapping[str, Fetcher]:
        return {"todo_items": self.fetch}

    def fetch(self) -> list[str]:
        try:
            with tempfile.TemporaryDirectory() as directory:
                result = Path(directory, "items.json")
                self._runner([str(SCRIPT), self.list_name, str(result)], self._env)
                items = json.loads(result.read_text())
        except subprocess.CalledProcessError as exc:
            log.warning("AnyList list %r unavailable: %s", self.list_name,
                        (exc.stderr or "").strip() or exc)
            return []
        except Exception as exc:
            log.warning("AnyList list %r unavailable: %s", self.list_name, exc)
            return []
        if not isinstance(items, list):
            log.warning("AnyList list %r: unexpected helper output", self.list_name)
            return []
        return [str(item) for item in items]
