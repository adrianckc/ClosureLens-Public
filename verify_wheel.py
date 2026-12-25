"""Check the local distribution, then exercise only its installed interface."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tomllib
from email.parser import BytesParser
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
MODULES = {"__init__.py", "__main__.py", "core.py", "quality.py", "reader.py"}
NOTICES = {"LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"}


def check_contents(path):
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    info = f"closurelens_review-{project['version']}.dist-info"
    sources = {f"closurelens_review/{n}": ROOT / "closurelens_review" / n for n in MODULES}
    sources.update({f"{info}/licenses/{n}": ROOT / n for n in NOTICES})
    metadata = {"METADATA", "WHEEL", "entry_points.txt", "top_level.txt", "RECORD"}
    with ZipFile(path) as package:
        expected = set(sources) | {f"{info}/{name}" for name in metadata}
        if sorted(package.namelist()) != sorted(expected):
            raise ValueError("Unexpected, missing or repeated wheel member")
        for entry, original in sources.items():
            if package.read(entry).replace(b"\r\n", b"\n") != original.read_bytes().replace(b"\r\n", b"\n"):
                raise ValueError(f"Wheel differs from checkout at {entry}")
        header = BytesParser().parsebytes(package.read(f"{info}/METADATA"))
        if (
            header["Name"] != "closurelens-review"
            or header["Version"] != project["version"]
            or header["License-Expression"] != "PolyForm-Noncommercial-1.0.0"
            or set(header.get_all("License-File", [])) != NOTICES
            or header.get_all("Requires-Dist") != ["pydantic==2.12.5"]
        ):
            raise ValueError("Review the distribution license or runtime boundary")
    return project["version"]


def exercise(wheel, folder, wheelhouse):
    version = check_contents(wheel)
    env = {k: v for k, v in os.environ.items() if k not in {"PYTHONPATH", "PYTHONHOME", "SOC_LOCAL_MODEL"}}
    env["PYTHONNOUSERSITE"] = "1"

    def run(*args, capture=False):
        return subprocess.run(
            args, cwd=folder, env=env, check=True, stdout=subprocess.PIPE if capture else None
        ).stdout

    run(sys.executable, "-I", "-m", "venv", "env")
    scripts = folder / "env" / ("Scripts" if os.name == "nt" else "bin")
    python = scripts / ("python.exe" if os.name == "nt" else "python")
    cli = scripts / ("closurelens-review.exe" if os.name == "nt" else "closurelens-review")
    offline = ["--no-index", "--find-links", str(wheelhouse.resolve())] if wheelhouse else []
    run(
        python,
        "-I",
        "-m",
        "pip",
        "--disable-pip-version-check",
        "install",
        "--only-binary=:all:",
        *offline,
        wheel,
    )
    run(python, "-I", "-m", "pip", "check")
    absent = [
        "engine",
        "app",
        "workflow",
        "adapters",
        "formats",
        "httpx",
        "httpx2",
        "fastapi",
        "uvicorn",
        "yaml",
        "playwright",
    ]
    check = (
        "import importlib.util as u, closurelens_review as c; "
        f"extra=[n for n in {absent!r} if u.find_spec(n)]; "
        f"raise SystemExit(0 if not extra and c.__version__=={version!r} else 'Wrong version or dependencies')"
    )
    run(python, "-I", "-c", check)
    case = "01 Late evidence.json"
    for path in (ROOT / "examples" / case, ROOT / "test_standalone.py"):
        shutil.copyfile(path, folder / path.name)
    run(python, "-I", "test_standalone.py", "-v")
    result = json.loads(run(python, "-I", "-m", "closurelens_review", case, capture=True))
    if result != json.loads(run(cli, case, capture=True)):
        raise ValueError("Console and module interfaces disagree")
    if (
        result["metrics"] != dict(Claims=2, Supported=1, Changed=1, Blockers=2)
        or result["review"]["state"] != "pending"
    ):
        raise ValueError("Late evidence control failed")
    print(f"Verified {wheel.name}, license, runtime isolation, both CLIs and LAB-001.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--wheelhouse", type=Path, help="Use local dependency wheels without an index")
    args = parser.parse_args()
    wheels = list(args.directory.glob("*.whl"))
    if len(wheels) != 1:
        parser.error("Use a clean output directory containing exactly one local wheel")
    with TemporaryDirectory(prefix="closurelens-check-") as temp:
        exercise(wheels[0].resolve(), Path(temp), args.wheelhouse)


if __name__ == "__main__":
    main()
