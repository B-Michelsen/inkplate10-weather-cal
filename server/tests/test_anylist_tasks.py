"""AnyList tasks: the DataSource that turns a list's unchecked items into
``todo_items``. The Node helper is replaced by a fake runner; nothing here
touches the network."""
import json
import os
import logging
import shutil
import subprocess
from pathlib import Path

import pytest

from epd_server.source import DataSource

from todo.anylist import SCRIPT, AnyListSource


class FakeRunner:
    def __init__(self, stdout="[]", error=None):
        self.stdout = stdout
        self.error = error
        self.calls = []

    def __call__(self, args, env):
        self.calls.append((args, env))
        if self.error:
            raise self.error
        if self.stdout is not None:
            Path(args[-1]).write_text(self.stdout)


def source(runner, **kwargs):
    return AnyListSource("me@example.com", "secret", "Tasks", runner=runner, **kwargs)


def test_provides_todo_items():
    assert isinstance(source(FakeRunner()), DataSource)
    assert set(source(FakeRunner()).datasets()) == {"todo_items"}


def test_fetch_returns_the_item_names_in_list_order():
    runner = FakeRunner(json.dumps(["Buy milk", "Call dentist"]))
    assert source(runner).fetch() == ["Buy milk", "Call dentist"]


def test_list_name_is_passed_as_an_argument_and_credentials_in_the_environment():
    runner = FakeRunner()
    source(runner).fetch()
    ((args, env),) = runner.calls
    assert args[1] == "Tasks"
    assert "secret" not in " ".join(args)
    assert env["ANYLIST_EMAIL"] == "me@example.com"
    assert env["ANYLIST_PASSWORD"] == "secret"


def test_helper_failure_is_logged_and_gives_no_items(caplog):
    runner = FakeRunner(error=subprocess.CalledProcessError(1, "node"))
    with caplog.at_level(logging.WARNING, logger="server"):
        assert source(runner).fetch() == []
    assert "AnyList" in caplog.text


def test_unreadable_helper_output_gives_no_items(caplog):
    with caplog.at_level(logging.WARNING, logger="server"):
        assert source(FakeRunner("not json")).fetch() == []
    assert "AnyList" in caplog.text


def test_non_list_helper_output_gives_no_items():
    assert source(FakeRunner('{"a": 1}')).fetch() == []


def test_helper_that_writes_no_result_gives_no_items(caplog):
    with caplog.at_level(logging.WARNING, logger="server"):
        assert source(FakeRunner(stdout=None)).fetch() == []
    assert "AnyList" in caplog.text


def test_helper_failure_log_includes_its_stderr(caplog):
    error = subprocess.CalledProcessError(1, "node", stderr="Response code 401")
    with caplog.at_level(logging.WARNING, logger="server"):
        source(FakeRunner(error=error)).fetch()
    assert "Response code 401" in caplog.text


def test_helper_result_is_read_from_the_file_whatever_the_library_prints(tmp_path):
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    stub = tmp_path / "node_modules" / "anylist"
    stub.mkdir(parents=True)
    (stub / "index.js").write_text(
        "module.exports = class {\n"
        "  async login() { process.stdout.write('No saved clientId found\\n'); }\n"
        "  async getLists() {}\n"
        "  getListByName() { return { items: [{ name: 'milk', checked: false }] }; }\n"
        "  teardown() {}\n"
        "};\n"
    )
    script = tmp_path / "anylist_items.js"
    shutil.copy(SCRIPT, script)

    def run_stub(args, env):
        subprocess.run(["node", str(script), *args[1:]], env={**os.environ, **env},
                       check=True, capture_output=True, text=True)

    assert source(run_stub).fetch() == ["milk"]
