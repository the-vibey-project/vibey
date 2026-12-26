# Made with ❤️ by [Vibey](https://the-vibey-project.github.io/vibey/), Developed by [Adam Matthew Steinberger](https://vibewithadam.matthewsteinberger.com/) ([@adammatthewsteinberger](https://github.com/adammatthewsteinberger/)).
# The PyInstaller recipe for the single-file vibey (ADR-0019 step 2; sub-doctrine 2.b).
#
# Run it through build.sh, which installs the release wheel first, so the frozen program holds
# what `pip install vibey-engine` would. tests/meta/test_single_file_build.py holds it to
# pyproject.toml.

import os

from PyInstaller.utils.hooks import collect_data_files, collect_submodules, copy_metadata

# The packages the wheel ships ([tool.hatch.build.targets.wheel]) and its distribution name.
PACKAGES = ("vibey",)
DISTRIBUTION = "vibey-engine"

# Every submodule, because the dispatcher resolves console scripts by string, where static
# analysis sees no import. Data files carry the migrations, the plugins and the release assets.
hiddenimports = [name for package in PACKAGES for name in collect_submodules(package)]
datas = [entry for package in PACKAGES for entry in collect_data_files(package)]
datas += copy_metadata(DISTRIBUTION, recursive=True)

a = Analysis(  # noqa: F821 -- PyInstaller injects Analysis, PYZ, EXE and SPECPATH
    [os.path.join(SPECPATH, "entry.py")],  # noqa: F821
    hiddenimports=hiddenimports,
    datas=datas,
    excludes=["tkinter"],
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="vibey",
    console=True,
    strip=False,
    upx=False,
)
