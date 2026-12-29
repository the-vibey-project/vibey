# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
"""The C and C++ client as a user downloads it: archives, and the vcpkg and Conan recipes.

    python scripts/c_client_package.py archive --libraries clients/c/target/release --out D
    python scripts/c_client_package.py recipes --archives D --base-url URL --out D2

An archive holds the headers, both libraries, and what CMake and pkg-config read. A recipe
names an archive by checksum, so the recipes are templates in `clients/c/packages/` until
the archives they name exist.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import platform
import re
import sys
import tarfile
import tomllib
from collections.abc import Sequence
from pathlib import Path

try:
    from scripts.interfaces.c_client_package_interface import CClientPackageInterface
except ModuleNotFoundError:  # Direct execution keeps the script directory on sys.path.
    from interfaces.c_client_package_interface import (  # type: ignore[import-not-found,no-redef]
        CClientPackageInterface,
    )


class CClientPackage(CClientPackageInterface):
    """Assembles the C and C++ client's release archives and fills in its recipes."""

    SYSTEM_LIBS = {
        "macos": "-framework Security -framework CoreFoundation -liconv",
        "linux": "-lpthread -ldl -lm",
    }
    ARCHES = {"arm64": "arm64", "aarch64": "arm64", "x86_64": "x86_64", "amd64": "x86_64"}
    LEFT_OVER = re.compile(r"@[A-Z][A-Z0-9_]*@")

    def __init__(self, source: Path) -> None:
        self._source = source
        manifest = tomllib.loads((source / "Cargo.toml").read_text(encoding="utf-8"))
        self.version = str(manifest["package"]["version"])
        self._major = self.version.split(".", 1)[0]

    def archive(self, libraries: Path, system: str, arch: str, out: Path) -> Path:
        if system not in self.SYSTEM_LIBS or arch not in self.ARCHES:
            raise SystemExit(f"no C client for {system} on {arch}")
        name = f"vibey-c-{self.version}-{system}-{self.ARCHES[arch]}"
        values = {"SYSTEM_LIBS": self.SYSTEM_LIBS[system]}
        if system == "macos":
            built, shipped = "libvibey.dylib", f"libvibey.{self._major}.dylib"
        else:
            built, shipped = "libvibey.so", f"libvibey.so.{self._major}"
        out.mkdir(parents=True, exist_ok=True)
        path = out / f"{name}.tar.gz"
        with tarfile.open(path, "w:gz") as tar:
            self._add(tar, f"{name}/LICENSE", (self._source / "LICENSE").read_bytes())
            self._add(tar, f"{name}/README.md", (self._source / "README.md").read_bytes())
            for header in sorted((self._source / "include/vibey").iterdir()):
                self._add(tar, f"{name}/include/vibey/{header.name}", header.read_bytes())
            self._add(tar, f"{name}/lib/{shipped}", (libraries / built).read_bytes(), 0o755)
            link = tarfile.TarInfo(f"{name}/lib/{built}")
            link.type, link.linkname = tarfile.SYMTYPE, shipped
            tar.addfile(link)
            self._add(tar, f"{name}/lib/libvibey.a", (libraries / "libvibey.a").read_bytes())
            for template, folder in (
                ("vibeyConfig.cmake", "cmake/vibey"),
                ("vibeyConfigVersion.cmake", "cmake/vibey"),
                ("vibey.pc", "pkgconfig"),
            ):
                text = self._fill(self._source / "cmake" / template, values)
                self._add(tar, f"{name}/lib/{folder}/{template}", text.encode())
        return path

    def recipes(self, archives: Path, base_url: str, out: Path) -> list[Path]:
        prefix = f"vibey-c-{self.version}-"
        found = sorted(archives.glob(f"{prefix}*.tar.gz"))
        if not found:
            raise SystemExit(f"no {prefix}*.tar.gz in {archives}")
        vcpkg, conan = [], []
        for path in found:
            data = path.read_bytes()
            target = path.name.removeprefix(prefix).removesuffix(".tar.gz")
            vcpkg.append(
                f'set(SHA512_{target.replace("-", "_", 1)} "{hashlib.sha512(data).hexdigest()}")'
            )
            conan.append(
                f'    {target}:\n      url: "{base_url}/{path.name}"\n'
                f'      sha256: "{hashlib.sha256(data).hexdigest()}"'
            )
        values = {
            "BASE_URL": base_url,
            "VCPKG_SHA512": "\n".join(vcpkg),
            "CONAN_SOURCES": "\n".join(conan),
        }
        written = []
        for folder in ("vcpkg", "conan"):
            root = self._source / "packages"
            for template in sorted(p for p in (root / folder).rglob("*") if p.is_file()):
                path = out / template.relative_to(root)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(self._fill(template, values), encoding="utf-8")
                written.append(path)
        return written

    def _fill(self, template: Path, values: dict[str, str]) -> str:
        text = template.read_text(encoding="utf-8")
        for key, value in {"VERSION": self.version, "MAJOR": self._major, **values}.items():
            text = text.replace(f"@{key}@", value)
        left = self.LEFT_OVER.search(text)
        if left:
            raise SystemExit(f"{template}: nothing fills {left.group()}")
        return text

    @staticmethod
    def _add(tar: tarfile.TarFile, name: str, data: bytes, mode: int = 0o644) -> None:
        # No time, owner or order from this machine: the same inputs give the same entries.
        entry = tarfile.TarInfo(name)
        entry.size, entry.mode = len(data), mode
        tar.addfile(entry, io.BytesIO(data))

    @classmethod
    def main(cls, argv: Sequence[str] | None = None) -> int:
        parser = argparse.ArgumentParser(description="The C and C++ client's archives and recipes.")
        commands = parser.add_subparsers(dest="command", required=True)
        archive = commands.add_parser("archive")
        archive.add_argument("--libraries", type=Path, required=True)
        archive.add_argument("--out", type=Path, required=True)
        recipes = commands.add_parser("recipes")
        recipes.add_argument("--archives", type=Path, required=True)
        recipes.add_argument("--base-url", required=True)
        recipes.add_argument("--out", type=Path, required=True)
        args = parser.parse_args(argv)
        package = cls(Path(__file__).resolve().parents[1] / "clients/c")
        if args.command == "archive":
            system = {"Darwin": "macos", "Linux": "linux"}.get(platform.system(), platform.system())
            print(package.archive(args.libraries, system, platform.machine(), args.out))
        else:
            for path in package.recipes(args.archives, args.base_url, args.out):
                print(path)
        return 0


if __name__ == "__main__":
    sys.exit(CClientPackage.main())
