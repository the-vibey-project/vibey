# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The C and C++ client's archive and recipes: what is in them, and that they agree."""

from __future__ import annotations

import hashlib
import tarfile
from pathlib import Path

import pytest

from scripts.c_client_package import CClientPackage

REPO = Path(__file__).resolve().parents[2]
SOURCE = REPO / "clients/c"


def _libraries(tmp_path: Path) -> Path:
    folder = tmp_path / "release"
    folder.mkdir()
    for name in ("libvibey.a", "libvibey.so", "libvibey.dylib"):
        (folder / name).write_bytes(name.encode())
    return folder


@pytest.mark.parametrize(
    ("system", "machine", "target", "shared"),
    [
        ("linux", "aarch64", "linux-arm64", "libvibey.so.1"),
        ("macos", "x86_64", "macos-x86_64", "libvibey.1.dylib"),
    ],
)
def test_an_archive_holds_what_a_c_program_needs(
    tmp_path: Path, system: str, machine: str, target: str, shared: str
) -> None:
    package = CClientPackage(SOURCE)
    path = package.archive(_libraries(tmp_path), system, machine, tmp_path / "out")
    root = f"vibey-c-{package.version}-{target}"
    assert path.name == f"{root}.tar.gz"
    with tarfile.open(path) as tar:
        names = {name.removeprefix(f"{root}/") for name in tar.getnames()}
        links = {m.name.removeprefix(f"{root}/"): m.linkname for m in tar if m.issym()}
        config = tar.extractfile(f"{root}/lib/pkgconfig/vibey.pc")
        assert config is not None
        assert f"Version: {package.version}" in config.read().decode()
    assert {
        "LICENSE",
        "README.md",
        "include/vibey/vibey.h",
        "include/vibey/vibey.hpp",
        "lib/libvibey.a",
        f"lib/{shared}",
        "lib/cmake/vibey/vibeyConfig.cmake",
        "lib/cmake/vibey/vibeyConfigVersion.cmake",
    } <= names
    assert list(links.values()) == [shared]


def test_a_platform_with_no_client_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="no C client for windows"):
        CClientPackage(SOURCE).archive(tmp_path, "windows", "x86_64", tmp_path)


def test_the_recipes_name_every_archive_by_its_own_checksum(tmp_path: Path) -> None:
    package = CClientPackage(SOURCE)
    libraries, archives = _libraries(tmp_path), tmp_path / "archives"
    built = [package.archive(libraries, s, "arm64", archives) for s in ("linux", "macos")]
    package.recipes(archives, "https://example.test/files", tmp_path / "recipes")
    port = (tmp_path / "recipes/vcpkg/vibey-engine/portfile.cmake").read_text(encoding="utf-8")
    conan = (tmp_path / "recipes/conan/conandata.yml").read_text(encoding="utf-8")
    for path in built:
        data = path.read_bytes()
        assert hashlib.sha512(data).hexdigest() in port
        assert hashlib.sha256(data).hexdigest() in conan
        assert f"https://example.test/files/{path.name}" in conan
    assert "SHA512_linux_arm64" in port


def test_recipes_without_archives_are_refused(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="no vibey-c-"):
        CClientPackage(SOURCE).recipes(tmp_path, "https://example.test", tmp_path / "out")


def test_a_template_nothing_fills_is_refused(tmp_path: Path) -> None:
    template = tmp_path / "x"
    template.write_text("@UNKNOWN@", encoding="utf-8")
    with pytest.raises(SystemExit, match="nothing fills @UNKNOWN@"):
        CClientPackage(SOURCE)._fill(template, {})


def test_the_c_client_carries_the_rust_clients_version() -> None:
    assert CClientPackage(SOURCE).version == CClientPackage(REPO / "clients/rust").version
