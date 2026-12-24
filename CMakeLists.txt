# Builds LibreDWG's dwg2dxf program and puts it into the Python package.
cmake_minimum_required(VERSION 3.19...3.31)
project(dwg2dxf_engine LANGUAGES C)

include(ExternalProject)

set(LIBREDWG_VERSION 0.15)
set(LIBREDWG_URL
    "https://github.com/LibreDWG/libredwg/archive/refs/tags/${LIBREDWG_VERSION}.tar.gz"
    CACHE STRING "LibreDWG source archive, a URL or a local file")
set(LIBREDWG_SHA256
    b12779ba77c4fd39603257f3913a84a39f66997fac4e8b057e457b50f429aa50)

if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

get_property(multi_config GLOBAL PROPERTY GENERATOR_IS_MULTI_CONFIG)
if(multi_config)
  set(engine_subdir "Release/")
endif()
set(engine_name "dwg2dxf${CMAKE_EXECUTABLE_SUFFIX}")
set(engine_dir "${CMAKE_CURRENT_BINARY_DIR}/engine")

set(engine_args
    -DCMAKE_BUILD_TYPE=Release
    -DCMAKE_POLICY_VERSION_MINIMUM=3.5
    -DBUILD_SHARED_LIBS=OFF
    -DBUILD_TESTING=OFF
    -DLIBREDWG_DISABLE_JSON=ON
    -DDISABLE_WERROR=ON
    -DENABLE_LTO=OFF
    # Link the C runtime in, so Windows needs no Visual C++ Redistributable.
    -DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded)
foreach(name CMAKE_C_COMPILER CMAKE_TOOLCHAIN_FILE CMAKE_OSX_DEPLOYMENT_TARGET
             CMAKE_OSX_ARCHITECTURES)
  if(DEFINED ${name} AND NOT "${${name}}" STREQUAL "")
    string(REPLACE ";" "$<SEMICOLON>" value "${${name}}")
    list(APPEND engine_args "-D${name}=${value}")
  endif()
endforeach()

set(engine_c_flags "${CMAKE_C_FLAGS}")
if(APPLE)
  # LibreDWG sets _POSIX_C_SOURCE, which hides memmem() in the macOS headers.
  string(APPEND engine_c_flags " -D_DARWIN_C_SOURCE")
endif()
list(APPEND engine_args "-DCMAKE_C_FLAGS=${engine_c_flags}")

if(CMAKE_STRIP AND NOT MSVC)
  set(strip_command COMMAND "${CMAKE_STRIP}" "${engine_dir}/${engine_name}")
endif()

# LibreDWG looks for .version relative to the folder it is configured in.
ExternalProject_Add(
  libredwg
  URL "${LIBREDWG_URL}"
  URL_HASH "SHA256=${LIBREDWG_SHA256}"
  DOWNLOAD_NAME "libredwg-${LIBREDWG_VERSION}.tar.gz"
  BUILD_IN_SOURCE TRUE
  PATCH_COMMAND "${CMAKE_COMMAND}" -E copy
                "${CMAKE_CURRENT_BINARY_DIR}/libredwg.version" .version
  CMAKE_ARGS ${engine_args}
  BUILD_COMMAND "${CMAKE_COMMAND}" --build . --config Release --target dwg2dxf --parallel
  INSTALL_COMMAND "${CMAKE_COMMAND}" -E make_directory "${engine_dir}"
  COMMAND "${CMAKE_COMMAND}" -E copy "<BINARY_DIR>/${engine_subdir}${engine_name}"
          "${engine_dir}/${engine_name}"
  ${strip_command})
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/libredwg.version" "${LIBREDWG_VERSION}\n")

install(PROGRAMS "${engine_dir}/${engine_name}" DESTINATION dwg2dxf/_engine)
