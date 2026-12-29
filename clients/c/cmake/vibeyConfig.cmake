# find_package(vibey): link vibey::vibey, the shared library where there is one. vibey::static
# is the static library, where there is one.
set(_vibey_root "${CMAKE_CURRENT_LIST_DIR}")
while(NOT EXISTS "${_vibey_root}/include/vibey/vibey.h")
  get_filename_component(_vibey_parent "${_vibey_root}" DIRECTORY)
  if(_vibey_parent STREQUAL _vibey_root)
    message(FATAL_ERROR "vibey: no include/vibey/vibey.h above ${CMAKE_CURRENT_LIST_DIR}")
  endif()
  set(_vibey_root "${_vibey_parent}")
endwhile()

if(APPLE)
  set(_vibey_shared "${_vibey_root}/lib/libvibey.@MAJOR@.dylib")
  set(_vibey_system "-framework Security" "-framework CoreFoundation" iconv)
else()
  set(_vibey_shared "${_vibey_root}/lib/libvibey.so.@MAJOR@")
  set(_vibey_system pthread dl m)
endif()

if(EXISTS "${_vibey_root}/lib/libvibey.a" AND NOT TARGET vibey::static)
  add_library(vibey::static STATIC IMPORTED)
  set_target_properties(vibey::static PROPERTIES
    IMPORTED_LOCATION "${_vibey_root}/lib/libvibey.a"
    INTERFACE_INCLUDE_DIRECTORIES "${_vibey_root}/include"
    INTERFACE_LINK_LIBRARIES "${_vibey_system}")
endif()
if(NOT TARGET vibey::vibey)
  if(EXISTS "${_vibey_shared}")
    add_library(vibey::vibey SHARED IMPORTED)
    set_target_properties(vibey::vibey PROPERTIES
      IMPORTED_LOCATION "${_vibey_shared}"
      INTERFACE_INCLUDE_DIRECTORIES "${_vibey_root}/include")
  else()
    add_library(vibey::vibey INTERFACE IMPORTED)
    set_target_properties(vibey::vibey PROPERTIES INTERFACE_LINK_LIBRARIES vibey::static)
  endif()
endif()
