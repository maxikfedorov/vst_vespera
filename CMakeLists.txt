cmake_minimum_required(VERSION 3.22)

project(Vespera VERSION 1.1.0 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_POSITION_INDEPENDENT_CODE ON)

if(MSVC)
    # Native Windows MSVC builds use the static CRT (/MT) so the plugin and
    # standalone have no vcruntime/msvcp/UCRT DLL dependencies.
    set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
    add_compile_definitions(_USE_MATH_DEFINES __restrict__=__restrict)
endif()

if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
    set(CMAKE_BUILD_TYPE Release CACHE STRING "Build type" FORCE)
endif()

# Platform compile policy:
# - Linux GCC/Clang + MinGW-w64: strict SSE2 baseline, no AVX/AVX2/native.
# - MSVC x64: /O2 /fp:precise (x64 always SSE2, no /arch:AVX*).
# - macOS Universal (arm64;x86_64): portable -O3, no x86-only flags.
if(MSVC)
    set(VESPERA_ARCH_FLAGS /O2 /fp:precise /EHsc /bigobj)
elseif(APPLE)
    set(VESPERA_ARCH_FLAGS -O3 -fno-math-errno -ffp-contract=fast)
else()
    set(VESPERA_ARCH_FLAGS -O3 -fno-math-errno -ffp-contract=fast -mfpmath=sse -msse2)
endif()
add_compile_options(${VESPERA_ARCH_FLAGS})

if(CMAKE_CROSSCOMPILING)
    include_directories(BEFORE "${CMAKE_CURRENT_SOURCE_DIR}/cmake/mingw_win_shim")
endif()

# ---------------------------------------------------------------------------
# External pinned dependencies (gitignored external/).
# ---------------------------------------------------------------------------
set(HIIR_DIR "${CMAKE_CURRENT_SOURCE_DIR}/external/hiir")
set(JUCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/external/JUCE")

if(NOT EXISTS "${HIIR_DIR}/Upsampler2xSse.h")
    message(FATAL_ERROR "HIIR v1.50 is missing at external/hiir")
endif()
if(EXISTS "${JUCE_DIR}/CMakeLists.txt")
    add_subdirectory("${JUCE_DIR}" EXCLUDE_FROM_ALL)
else()
    message(FATAL_ERROR "JUCE 7.0.12 is missing at external/JUCE")
endif()

# ---------------------------------------------------------------------------
# vespera_dsp - pure C++20, no JUCE / APVTS / file I/O.
# ---------------------------------------------------------------------------
add_library(vespera_dsp STATIC
    src/dsp/vespera_engine.cpp
)
target_include_directories(vespera_dsp
    PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/src/dsp" "${HIIR_DIR}" "${CMAKE_CURRENT_SOURCE_DIR}/external"
)
target_compile_features(vespera_dsp PUBLIC cxx_std_20)
target_compile_options(vespera_dsp PRIVATE ${VESPERA_ARCH_FLAGS})

add_library(vespera_wavio STATIC src/cli/wav_io.cpp)
target_include_directories(vespera_wavio PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/src/cli")
target_compile_features(vespera_wavio PUBLIC cxx_std_20)
target_compile_options(vespera_wavio PRIVATE ${VESPERA_ARCH_FLAGS})

# ---------------------------------------------------------------------------
# Embedded brand assets: all assets/*.ttf and assets/*.png.
# ---------------------------------------------------------------------------
file(GLOB VESPERA_ASSET_FILES CONFIGURE_DEPENDS
    "${CMAKE_CURRENT_SOURCE_DIR}/assets/*.ttf"
    "${CMAKE_CURRENT_SOURCE_DIR}/assets/*.png"
    "${CMAKE_CURRENT_SOURCE_DIR}/assets/*.jpg"
    "${CMAKE_CURRENT_SOURCE_DIR}/assets/*.json"
)
juce_add_binary_data(VesperaAssets SOURCES ${VESPERA_ASSET_FILES})

# ---------------------------------------------------------------------------
# VesperaPlugin - APVTS layout + processor/editor boundary + LookAndFeel.
# ---------------------------------------------------------------------------
add_library(VesperaPlugin STATIC
    src/processor/parameter_layout.cpp
    src/processor/midi_cc_router.cpp
    src/processor/plugin_processor.cpp
    src/processor/plugin_editor.cpp
    src/ui/vespera_look_and_feel.cpp
    src/ui/ui_layout.cpp
    src/ui/sprite_mip_cache.cpp
    src/ui/preset_manager.cpp
    src/ui/vespera_console_ui.cpp
    src/ui/advanced_drawer.cpp
)
target_include_directories(VesperaPlugin PUBLIC
    "${CMAKE_CURRENT_SOURCE_DIR}/src/processor"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/ui"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/dsp"
    "${HIIR_DIR}"
    "${CMAKE_CURRENT_SOURCE_DIR}/external"
)
target_link_libraries(VesperaPlugin
    PUBLIC vespera_dsp
           VesperaAssets
           juce::juce_audio_processors
           juce::juce_audio_utils
           juce::juce_gui_extra
)
target_compile_definitions(VesperaPlugin PUBLIC
    JUCE_WEB_BROWSER=0
    JUCE_USE_CURL=0
    JUCE_VST3_CAN_REPLACE_VST2=0
    JUCE_DISPLAY_SPLASH_SCREEN=0
    JUCE_REPORT_APP_USAGE=0
)
target_compile_options(VesperaPlugin PRIVATE ${VESPERA_ARCH_FLAGS})

# ---------------------------------------------------------------------------
# VST3 + Standalone plugin (NO JUCE_MODAL_LOOPS_PERMITTED).
# ---------------------------------------------------------------------------
# macOS builds AU + VST3 + Standalone (aumf / kAudioUnitType_MusicEffect via
# NEEDS_MIDI_INPUT TRUE; MIDI CC preserved). Linux/Windows build VST3 + Standalone.
if(APPLE)
    set(VESPERA_FORMATS AU VST3 Standalone)
else()
    set(VESPERA_FORMATS VST3 Standalone)
endif()
# Native MSVC (and Apple) generate moduleinfo.json; cross-MinGW without Wine
# cannot run moduleinfotool, so only the cross build disables the manifest.
if(MSVC OR APPLE)
    set(VESPERA_VST3_AUTO_MANIFEST TRUE)
else()
    set(VESPERA_VST3_AUTO_MANIFEST FALSE)
endif()
juce_add_plugin(Vespera
    COMPANY_NAME "FEDOROV"
    BUNDLE_ID "com.fedorov.vespera"
    IS_SYNTH FALSE
    NEEDS_MIDI_INPUT TRUE
    NEEDS_MIDI_OUTPUT FALSE
    EDITOR_WANTS_KEYBOARD_FOCUS FALSE
    COPY_PLUGIN_AFTER_BUILD FALSE
    PLUGIN_MANUFACTURER_CODE Fedr
    PLUGIN_CODE Vspa
    VST3_CATEGORIES "Fx"
    FORMATS ${VESPERA_FORMATS}
    VST3_AUTO_MANIFEST ${VESPERA_VST3_AUTO_MANIFEST}
)
target_sources(Vespera PRIVATE
    src/processor/parameter_layout.cpp
    src/processor/midi_cc_router.cpp
    src/processor/plugin_processor.cpp
    src/processor/plugin_editor.cpp
    src/ui/vespera_look_and_feel.cpp
    src/ui/ui_layout.cpp
    src/ui/sprite_mip_cache.cpp
    src/ui/preset_manager.cpp
    src/ui/vespera_console_ui.cpp
    src/ui/advanced_drawer.cpp
)
target_link_libraries(Vespera PRIVATE
    VesperaPlugin
    vespera_dsp
    juce::juce_audio_processors
    juce::juce_audio_utils
    juce::juce_gui_extra
)
target_compile_definitions(Vespera PUBLIC
    JUCE_WEB_BROWSER=0
    JUCE_USE_CURL=0
    JUCE_VST3_CAN_REPLACE_VST2=0
    JUCE_DISPLAY_SPLASH_SCREEN=0
    JUCE_REPORT_APP_USAGE=0
)
target_compile_options(Vespera PRIVATE ${VESPERA_ARCH_FLAGS})

if(WIN32)
    # Windows resource: replace JUCE's stale generated VERSIONINFO with
    # installer/vespera.rc (7-layer DIB icon + VERSIONINFO FEDOROV VESPERA),
    # both for native MSVC and MinGW-w64 cross builds.
    foreach(_vespera_target Vespera_VST3 Vespera_Standalone)
        if(TARGET ${_vespera_target})
            get_target_property(_vespera_libs ${_vespera_target} LINK_LIBRARIES)
            if(_vespera_libs)
                list(REMOVE_ITEM _vespera_libs Vespera_rc_lib)
                set_target_properties(${_vespera_target} PROPERTIES LINK_LIBRARIES "${_vespera_libs}")
            endif()
            target_sources(${_vespera_target} PRIVATE installer/vespera.rc)
            target_include_directories(${_vespera_target} PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/installer")
        endif()
    endforeach()
endif()

if(CMAKE_CROSSCOMPILING)
    # Strip only cross-MinGW binaries (native MSVC binaries are handled by linker).
    set(VESPERA_STRIP x86_64-w64-mingw32-strip)
    foreach(target Vespera_VST3 Vespera_Standalone)
        if(TARGET ${target})
            add_custom_command(TARGET ${target} POST_BUILD
                COMMAND ${VESPERA_STRIP} --strip-unneeded "$<TARGET_FILE:${target}>"
                COMMENT "strip ${target}")
        endif()
    endforeach()
endif()

# ---------------------------------------------------------------------------
# Native Linux CLIs.
# ---------------------------------------------------------------------------
if(NOT CMAKE_CROSSCOMPILING)
    add_executable(vespera_cli src/cli/vespera_cli.cpp)
    target_link_libraries(vespera_cli PRIVATE vespera_dsp vespera_wavio)
    target_compile_features(vespera_cli PRIVATE cxx_std_20)
    target_compile_options(vespera_cli PRIVATE ${VESPERA_ARCH_FLAGS})

    if(UNIX AND NOT APPLE)
        # Linux GUI/QA snapshot harness only (not built on macOS/Windows).
        add_executable(vespera_ui_snapshot src/cli/vespera_ui_snapshot.cpp)
        target_link_libraries(vespera_ui_snapshot PRIVATE
            VesperaPlugin
            juce::juce_audio_utils
            juce::juce_gui_extra
        )
        target_compile_options(vespera_ui_snapshot PRIVATE ${VESPERA_ARCH_FLAGS})
        target_compile_definitions(vespera_ui_snapshot PRIVATE
            JUCE_MODAL_LOOPS_PERMITTED=1
            JUCE_DISPLAY_SPLASH_SCREEN=0
            JUCE_REPORT_APP_USAGE=0
        )
    endif()
endif()
