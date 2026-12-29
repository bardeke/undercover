"""No module reads a file when it's imported (code standard 17)."""

import importlib
import multiprocessing
import pkgutil
import sys
from pathlib import Path

import agent
import backend

ROOT = Path(__file__).resolve().parents[2]


def files_opened_on_import() -> list[str]:
    """Import every module of the agent and the backend, and list each file of the
    project, other than code, that an import opened.

    It runs in a fresh interpreter, where nothing has been imported yet.
    """
    names = [
        module.name
        for package in (agent, backend)
        for module in pkgutil.walk_packages(package.__path__, package.__name__ + ".")
        if ".tests" not in module.name
    ]
    importing = []
    opened = []

    def hook(event, args):
        if event != "open" or not isinstance(args[0], str):
            return
        path = (ROOT / args[0]).resolve()
        ours = path.is_relative_to(ROOT) and not path.is_relative_to(ROOT / ".venv")
        if ours and path.suffix not in {".py", ".pyc"}:
            opened.append(f"{importing[-1]}: {path.relative_to(ROOT).as_posix()}")

    sys.addaudithook(hook)
    for name in names:
        importing.append(name)
        importlib.import_module(name)
    return opened


def test_importing_a_module_reads_no_files():
    with multiprocessing.get_context("spawn").Pool(1) as fresh:
        assert fresh.apply(files_opened_on_import) == []
