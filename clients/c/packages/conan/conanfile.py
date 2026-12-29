"""The compiled release archive: building from source would need a Rust toolchain."""

import os

from conan import ConanFile
from conan.errors import ConanInvalidConfiguration
from conan.tools.files import copy, get


class VibeyEngineConan(ConanFile):
    name = "vibey-engine"
    version = "@VERSION@"
    description = "The C and C++ interface of vibey-engine, a client of vibey's local hub."
    homepage = "https://github.com/the-vibey-project/vibey"
    url = homepage
    license = "MIT"
    package_type = "library"
    settings = "os", "arch"
    options = {"shared": [True, False]}
    default_options = {"shared": True}

    def _source(self):
        system = {"Macos": "macos", "Linux": "linux"}.get(str(self.settings.os))
        arch = {"armv8": "arm64", "x86_64": "x86_64"}.get(str(self.settings.arch))
        return self.conan_data["sources"][self.version].get(f"{system}-{arch}")

    def validate(self):
        if self._source() is None:
            raise ConanInvalidConfiguration(
                f"no archive for {self.settings.os} on {self.settings.arch}"
            )

    def build(self):
        get(self, **self._source(), strip_root=True)

    def package(self):
        copy(self, "LICENSE", self.build_folder, os.path.join(self.package_folder, "licenses"))
        copy(self, "include/*", self.build_folder, self.package_folder)
        patterns = ("libvibey*.dylib", "libvibey.so*") if self.options.shared else ("libvibey.a",)
        for pattern in patterns:
            copy(
                self,
                pattern,
                os.path.join(self.build_folder, "lib"),
                os.path.join(self.package_folder, "lib"),
            )

    def package_info(self):
        self.cpp_info.set_property("cmake_file_name", "vibey")
        self.cpp_info.set_property("cmake_target_name", "vibey::vibey")
        self.cpp_info.set_property("pkg_config_name", "vibey")
        self.cpp_info.libs = ["vibey"]
        if not self.options.shared:
            if self.settings.os == "Macos":
                self.cpp_info.frameworks = ["Security", "CoreFoundation"]
                self.cpp_info.system_libs = ["iconv"]
            else:
                self.cpp_info.system_libs = ["pthread", "dl", "m"]
