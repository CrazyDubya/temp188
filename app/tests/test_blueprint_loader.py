"""Optional blueprint loading: skip absent local modules, never hide real errors."""
import ast
import os
import sys
import textwrap
from pathlib import Path

import pytest
from flask import Flask

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))
from blueprint_loader import BlueprintSpec, load_optional  # noqa: E402


@pytest.fixture
def fixture_package(tmp_path, monkeypatch):
    pkg = tmp_path / "bpfixture"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("")
    (pkg / "present.py").write_text(textwrap.dedent("""
        from flask import Blueprint
        present_bp = Blueprint('present', __name__)

        @present_bp.route('/ping')
        def ping():
            return 'pong'
    """))
    (pkg / "needs_local.py").write_text("from .not_committed import thing\n")
    (pkg / "needs_library.py").write_text("import definitely_not_installed_lib_123\n")
    (pkg / "buggy.py").write_text("raise RuntimeError('real bug')\n")
    monkeypatch.syspath_prepend(str(tmp_path))
    yield "bpfixture"
    for name in list(sys.modules):
        if name == "bpfixture" or name.startswith("bpfixture."):
            del sys.modules[name]


def test_registers_present_and_skips_missing_local(fixture_package):
    app = Flask(__name__)
    report = load_optional(app, [
        BlueprintSpec("present", "present_bp", "/p"),
        BlueprintSpec("absent", "absent_bp", "/a"),
        BlueprintSpec("needs_local", "x_bp"),
    ], package=fixture_package)
    assert report.registered == ["present"]
    assert report.skipped == {"absent": "bpfixture.absent",
                              "needs_local": "bpfixture.not_committed"}
    assert app.test_client().get("/p/ping").data == b"pong"
    assert app.test_client().get("/a/").status_code == 404


def test_missing_third_party_library_still_raises(fixture_package):
    with pytest.raises(ModuleNotFoundError) as info:
        load_optional(Flask(__name__), [BlueprintSpec("needs_library", "bp")], package=fixture_package)
    assert info.value.name == "definitely_not_installed_lib_123"


def test_errors_inside_present_modules_still_raise(fixture_package):
    with pytest.raises(RuntimeError, match="real bug"):
        load_optional(Flask(__name__), [BlueprintSpec("buggy", "bp")], package=fixture_package)


def test_app_unified_hard_imports_only_committed_blueprints():
    """Every unconditional `from blueprints.X import` must name a file in the repo."""
    tree = ast.parse((APP_DIR / "app_unified.py").read_text())
    hard = [node.module.split(".", 1)[1] for node in tree.body
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("blueprints.")]
    assert hard, "expected core blueprint imports"
    missing = [m for m in hard if not (APP_DIR / "blueprints" / f"{m}.py").exists()]
    assert missing == []
