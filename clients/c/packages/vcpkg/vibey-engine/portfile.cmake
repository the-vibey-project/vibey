# The compiled release archive: building from source would need a Rust toolchain.
set(VCPKG_BUILD_TYPE release)
set(VCPKG_POLICY_MISMATCHED_NUMBER_OF_BINARIES enabled)

if(VCPKG_TARGET_IS_OSX)
  set(OS macos)
else()
  set(OS linux)
endif()
if(VCPKG_TARGET_ARCHITECTURE STREQUAL "arm64")
  set(ARCH arm64)
else()
  set(ARCH x86_64)
endif()
@VCPKG_SHA512@
if(NOT DEFINED SHA512_${OS}_${ARCH})
  message(FATAL_ERROR "vibey-engine @VERSION@ has no archive for ${OS} on ${ARCH}")
endif()

vcpkg_download_distfile(ARCHIVE
  URLS "@BASE_URL@/vibey-c-@VERSION@-${OS}-${ARCH}.tar.gz"
  FILENAME "vibey-c-@VERSION@-${OS}-${ARCH}.tar.gz"
  SHA512 "${SHA512_${OS}_${ARCH}}")
vcpkg_extract_source_archive(SOURCE_PATH ARCHIVE "${ARCHIVE}")

file(INSTALL "${SOURCE_PATH}/include" DESTINATION "${CURRENT_PACKAGES_DIR}")
if(VCPKG_LIBRARY_LINKAGE STREQUAL "static")
  file(INSTALL "${SOURCE_PATH}/lib/libvibey.a" DESTINATION "${CURRENT_PACKAGES_DIR}/lib")
else()
  file(GLOB SHARED "${SOURCE_PATH}/lib/libvibey*.dylib" "${SOURCE_PATH}/lib/libvibey.so*")
  file(INSTALL ${SHARED} DESTINATION "${CURRENT_PACKAGES_DIR}/lib")
endif()
file(INSTALL "${SOURCE_PATH}/lib/pkgconfig/vibey.pc" DESTINATION "${CURRENT_PACKAGES_DIR}/lib/pkgconfig")
file(GLOB CONFIG "${SOURCE_PATH}/lib/cmake/vibey/*.cmake")
file(INSTALL ${CONFIG} DESTINATION "${CURRENT_PACKAGES_DIR}/share/vibey")
vcpkg_fixup_pkgconfig()
vcpkg_install_copyright(FILE_LIST "${SOURCE_PATH}/LICENSE")
