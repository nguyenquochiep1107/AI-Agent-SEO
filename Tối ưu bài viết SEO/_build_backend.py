"""Dependency-free PEP 517/660 backend for the offline fixture environment.

It is intentionally small: this project is pure Python and only needs package
files, metadata and one console-script entry point. Runtime dependency
resolution remains pip's responsibility when a network/index is available.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import io
import zipfile
from pathlib import Path


NAME = "seo-content-optimization-agent"
DIST_NAME = "seo_content_optimization_agent"
VERSION = "0.1.0"
DIST_INFO = f"{DIST_NAME}-{VERSION}.dist-info"


def _metadata() -> str:
    return (
        "Metadata-Version: 2.1\n"
        f"Name: {NAME}\n"
        f"Version: {VERSION}\n"
        "Summary: Fixture-first, evidence-preserving SEO content research agent\n"
        "Requires-Python: >=3.11\n"
        "Requires-Dist: openpyxl>=3.1,<4\n"
        "Provides-Extra: dev\n"
        "Requires-Dist: pytest>=8,<9; extra == 'dev'\n"
        "Provides-Extra: gsc\n"
        "Requires-Dist: google-api-python-client>=2.100,<3; extra == 'gsc'\n"
        "Requires-Dist: google-auth-oauthlib>=1.2,<2; extra == 'gsc'\n"
        "\n"
    )


def _wheel_metadata() -> str:
    return "Wheel-Version: 1.0\nGenerator: seo-agent-local-backend\nRoot-Is-Purelib: true\nTag: py3-none-any\n"


def _entry_points() -> str:
    return "[console_scripts]\nseo-agent = seo_agent.cli:main\n"


def _write_metadata(directory: str | Path) -> str:
    target = Path(directory) / DIST_INFO
    target.mkdir(parents=True, exist_ok=True)
    (target / "METADATA").write_text(_metadata(), encoding="utf-8")
    (target / "WHEEL").write_text(_wheel_metadata(), encoding="utf-8")
    (target / "entry_points.txt").write_text(_entry_points(), encoding="utf-8")
    return DIST_INFO


def get_requires_for_build_wheel(config_settings=None):
    return []


def get_requires_for_build_editable(config_settings=None):
    return []


def prepare_metadata_for_build_wheel(metadata_directory, config_settings=None):
    return _write_metadata(metadata_directory)


def prepare_metadata_for_build_editable(metadata_directory, config_settings=None):
    return _write_metadata(metadata_directory)


def _digest(value: bytes) -> str:
    encoded = base64.urlsafe_b64encode(hashlib.sha256(value).digest()).decode("ascii").rstrip("=")
    return f"sha256={encoded}"


def _wheel_path(wheel_directory: str | Path) -> Path:
    path = Path(wheel_directory)
    path.mkdir(parents=True, exist_ok=True)
    return path / f"{DIST_NAME}-{VERSION}-py3-none-any.whl"


def _package_files(root: Path) -> dict[str, bytes]:
    package_root = root / "src" / "seo_agent"
    return {f"seo_agent/{file.relative_to(package_root).as_posix()}": file.read_bytes() for file in package_root.rglob("*.py")}


def _build_wheel(wheel_directory: str | Path, *, editable: bool) -> str:
    root = Path(__file__).resolve().parent
    files = _package_files(root)
    if editable:
        files = {f"{DIST_NAME}.pth": str(root / "src").encode("utf-8") + b"\n"}
    files.update({
        f"{DIST_INFO}/METADATA": _metadata().encode("utf-8"),
        f"{DIST_INFO}/WHEEL": _wheel_metadata().encode("utf-8"),
        f"{DIST_INFO}/entry_points.txt": _entry_points().encode("utf-8"),
    })
    record_buffer = io.StringIO(newline="")
    record_writer = csv.writer(record_buffer, lineterminator="\n")
    for name, value in files.items():
        record_writer.writerow([name, _digest(value), str(len(value))])
    record_writer.writerow([f"{DIST_INFO}/RECORD", "", ""])
    files[f"{DIST_INFO}/RECORD"] = record_buffer.getvalue().encode("utf-8")
    wheel = _wheel_path(wheel_directory)
    with zipfile.ZipFile(wheel, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, value in files.items():
            archive.writestr(name, value)
    return wheel.name


def build_wheel(wheel_directory, config_settings=None, metadata_directory=None):
    return _build_wheel(wheel_directory, editable=False)


def build_editable(wheel_directory, config_settings=None, metadata_directory=None):
    return _build_wheel(wheel_directory, editable=True)

