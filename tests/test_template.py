"""The template itself stays a working starting point.

This file tests the template, not the module made from it: rename.sh deletes it.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from huri_core.core.manifest import load_manifest
from huri_core.testing import ModuleHarness

ROOT = Path(__file__).resolve().parents[1]

# What a copy of the template leaves behind: never part of a fresh clone.
_LOCAL = shutil.ignore_patterns(
    ".git", ".venv", "__pycache__", ".pytest_cache", "*.egg-info", "build", "dist"
)


@pytest.fixture
def template_on_path(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "events"))
    monkeypatch.syspath_prepend(str(ROOT))
    yield
    for name in [
        m
        for m in sys.modules
        if m == "example" or m.startswith(("example.", "example_events"))
    ]:
        del sys.modules[name]


def _copy(tmp_path):
    copy = tmp_path / "servo"
    shutil.copytree(ROOT, copy, ignore=_LOCAL)
    return copy


@pytest.fixture
def renamed(tmp_path):
    """A copy of the template renamed to "servo" (never rename this checkout)."""
    copy = _copy(tmp_path)
    # Stand-ins for a virtualenv and a git directory: rename.sh must not touch
    # them.
    for d in (".venv", ".git"):
        (copy / d).mkdir()
        (copy / d / "example.txt").write_text("example\n")
    subprocess.run(
        ["bash", str(copy / "rename.sh"), "servo"], check=True, capture_output=True
    )
    return copy


def test_the_example_module_works(template_on_path):
    from huri_events.speech import Transcript

    from example.module import Shouter
    from example_events import Shout

    out = ModuleHarness(Shouter).run(Transcript("hi", True))
    assert out == [Shout("HI!")]


def test_its_manifest_matches_the_module(template_on_path):
    from example.module import Shouter

    manifest = load_manifest(ROOT / "example" / "huri_module.toml")
    assert manifest.name == "example"
    assert (manifest.input.topic, manifest.output.topic) == (
        Shouter.input_type,
        Shouter.output_type,
    )
    for port, cls in (
        (manifest.input, Shouter.input_event),
        (manifest.output, Shouter.output_event),
    ):
        assert port.event == f"{cls.__module__}:{cls.__qualname__}"


def _huri_style_names(root, name):
    """Files naming the module like an official one (huri-module-<name>, ...)."""
    bad = [f"huri-module-{name}", f"huri_{name}", f"huri-events-{name}"]
    bad.append(f"huri_events_{name}")
    return [
        str(f.relative_to(root))
        for f in root.rglob("*")
        if f.is_file()
        and not {
            ".git",
            ".venv",
            "__pycache__",
            ".mypy_cache",
            ".pytest_cache",
            "build",
            "dist",
        }
        & set(f.parts)
        and not any(p.endswith(".egg-info") for p in f.parts)
        and f.name != "test_template.py"
        and any(b in f.read_text(errors="ignore") for b in bad)
    ]


def test_renaming_the_template(renamed):
    assert (renamed / "servo" / "module.py").is_file()
    assert (renamed / "events" / "servo_events" / "__init__.py").is_file()
    assert 'name = "servo"' in (renamed / "pyproject.toml").read_text()
    assert (
        'name = "servo-events"' in (renamed / "events" / "pyproject.toml").read_text()
    )
    pyproject = (renamed / "pyproject.toml").read_text()
    entry = pyproject.split('[project.entry-points."huri.modules"]')[1]
    assert 'servo = "servo.module:Shouter"' in entry.split("[tool")[0]
    assert _huri_style_names(renamed, "servo") == []


def test_creating_the_repository():
    readme = (ROOT / "README.md").read_text()
    start = readme.split("<!-- template:start -->")[1].split("<!-- template:end -->")[0]
    section = start.split("## Starting a module from this template")[1]
    assert "huri-module-<name>" not in section
    assert "after your module" in section
    assert "`huri-module`" in section and "huri hub search" in section


def test_the_template_itself_before_renaming():
    pyproject = (ROOT / "pyproject.toml").read_text()
    assert 'name = "example"' in pyproject
    assert 'example = "example.module:Shouter"' in pyproject
    assert 'name = "example-events"' in (ROOT / "events" / "pyproject.toml").read_text()
    assert _huri_style_names(ROOT, "example") == []


def test_rename_leaves_no_trace_of_the_example(renamed):
    assert (renamed / "servo" / "module.py").is_file()
    assert not (renamed / "tests" / "test_template.py").exists()
    # The module itself is renamed: its entry point and manifest.
    pyproject = (renamed / "pyproject.toml").read_text()
    assert 'servo = "servo.module:Shouter"' in pyproject
    assert 'name = "servo"' in (renamed / "servo" / "huri_module.toml").read_text()
    leftovers = subprocess.run(
        [
            "grep",
            "-rlI",
            "-i",
            "example",
            "--exclude=rename.sh",
            "--exclude=LICENSE",
            "--exclude-dir=.git",
            "--exclude-dir=.venv",
            str(renamed),
        ],
        capture_output=True,
        text=True,
    ).stdout.split()
    assert leftovers == []


def test_rename_removes_the_template_bootstrap(renamed):
    """The renamed README is the module's: no instructions to rename it."""
    assert not (renamed / "rename.sh").exists()
    readme = (renamed / "README.md").read_text()
    for gone in ("rename.sh", "Rename the", "template:start", "template:end"):
        assert gone not in readme, gone
    assert readme.startswith("# servo\n")
    assert "## Installing and testing it" in readme


@pytest.mark.parametrize(
    "name",
    [
        "huri",
        "huri_core",
        "huri_events",
        "json",
        "asyncio",
        "Servo",
        "1servo",
        "servo-arm",
        "events",
        "tests",
    ],
)
def test_rename_refuses_bad_names(tmp_path, name):
    copy = _copy(tmp_path)
    run = subprocess.run(
        ["bash", str(copy / "rename.sh"), name], capture_output=True, text=True
    )
    assert run.returncode == 2, run.stderr
    assert (copy / "example").is_dir() and (copy / "rename.sh").is_file()


def test_rename_warns_about_a_curated_module_name(tmp_path):
    copy = _copy(tmp_path)
    run = subprocess.run(
        ["bash", str(copy / "rename.sh"), "stt"], capture_output=True, text=True
    )
    assert run.returncode == 0, run.stderr
    assert "curated" in run.stderr
    assert (copy / "stt").is_dir()


@pytest.mark.parametrize(
    "args, message",
    [
        (["--variant", "gpu"], "unknown variant: gpu"),
        (["--variant=nvidea"], "unknown variant: nvidea"),
        (["--variant"], "usage"),
        (["cpu"], "unknown argument: cpu"),
    ],
)
def test_install_refuses_bad_arguments(args, message):
    """Before installing anything: a typo must not skip the hardware pins."""
    run = subprocess.run(
        ["bash", str(ROOT / "install.sh"), *args],
        capture_output=True,
        text=True,
        env={"PATH": "/usr/bin:/bin", "PIP": "false"},
    )
    assert run.returncode == 2
    assert message in run.stderr


def test_readme_links_only_existing_huri_repositories():
    """huri-core is the front door; the archived HuRI-landing is never linked."""
    readme = (ROOT / "README.md").read_text()
    module_part = re.sub(
        r"<!-- template:start -->.*?<!-- template:end -->", "", readme, flags=re.S
    )

    def repos(text):
        return set(re.findall(r"github\.com/Lucy-Robotics/([\w-]+)", text))

    assert repos(readme) == {"huri-core", "huri-modules", "huri-plugin-template"}
    assert repos(module_part) == {"huri-core", "huri-modules"}


def test_rename_leaves_license_ci_and_local_dirs_alone(renamed):
    for path in ("LICENSE", ".github/workflows/ci.yml"):
        assert (renamed / path).read_bytes() == (ROOT / path).read_bytes(), path
    for d in (".venv", ".git"):
        assert (renamed / d / "example.txt").read_text() == "example\n"


def test_a_module_made_from_the_template_has_no_atp_anomaly_form(renamed):
    assert not (renamed / ".github" / "ISSUE_TEMPLATE" / "atp_anomaly.yml").exists()


def test_the_renamed_module_is_consistent(renamed):
    """The renamed copy imports, runs, and still matches its manifest."""
    probe = """
from huri_core.core.manifest import load_manifest
from huri_core.testing import ModuleHarness
from huri_events.speech import Transcript
from servo.module import Shouter
from servo_events import Shout

assert ModuleHarness(Shouter).run(Transcript("hi", True)) == [Shout("HI!")]
m = load_manifest("servo/huri_module.toml")
assert (m.name, m.input.topic, m.output.topic) == (
    "servo", Shouter.input_type, Shouter.output_type
), m
assert Shouter.output_type == "servo.shout"
assert m.output.event == "servo_events:Shout"
"""
    subprocess.run(
        [sys.executable, "-c", probe],
        cwd=renamed,
        env={"PYTHONPATH": f"{renamed}:{renamed / 'events'}"},
        check=True,
    )


def test_a_model_library_imported_at_the_top_of_the_module_fails_the_template_tests(
    tmp_path,
):
    """tests/test_model_imports.py, on a copy whose module imports torch."""
    copy = _copy(tmp_path)
    module = copy / "example" / "module.py"
    module.write_text("import torch  # noqa: F401\n" + module.read_text())
    check = copy / "tests" / "test_model_imports.py"
    check.write_text(
        check.read_text().replace(
            "MODEL_LIBRARIES: list[str] = []", 'MODEL_LIBRARIES: list[str] = ["torch"]'
        )
    )
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(check)],
        cwd=copy,
        capture_output=True,
        text=True,
    )
    assert run.returncode == 1, run.stdout
    assert "imports one of ['torch']" in run.stdout


def test_a_library_that_checks_sys_modules_passes_the_template_tests(tmp_path):
    """scipy tests `"torch" in sys.modules`: a hidden library must stay out."""
    copy = _copy(tmp_path)
    module = copy / "example" / "module.py"
    module.write_text(
        "import sys\n\nassert 'torch' not in sys.modules\n" + module.read_text()
    )
    check = copy / "tests" / "test_model_imports.py"
    check.write_text(
        check.read_text().replace(
            "MODEL_LIBRARIES: list[str] = []", 'MODEL_LIBRARIES: list[str] = ["torch"]'
        )
    )
    run = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(check)],
        cwd=copy,
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0, run.stdout


@pytest.mark.parametrize("script", ["install.sh", "rename.sh"])
def test_scripts_parse(script):
    subprocess.run(["bash", "-n", str(ROOT / script)], check=True)
