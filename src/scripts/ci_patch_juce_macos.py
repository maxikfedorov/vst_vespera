#!/usr/bin/env python3
"""Idempotently patch JUCE 7.0.12 for Xcode 26 / macOS 15+ SDK on macOS CI.

The SDK marks CGWindowListCreateImage unavailable (hard error in ObjC++), so the
legacy symbol is resolved at runtime via dlsym inside juce_Windowing_mac.mm.
This touches only the gitignored external/JUCE checkout and never changes DSP/UI.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TARGET = ROOT / "external/JUCE/modules/juce_gui_basics/native/juce_Windowing_mac.mm"
MARKER = "JUCE_VESPERA_DLSYM_SNAPSHOT"


def main() -> int:
    p = TARGET
    if not p.exists():
        raise SystemExit(f"Missing JUCE source: {p}")
    s = p.read_text(encoding="utf-8")
    if MARKER in s:
        print("JUCE macOS snapshot patch already applied")
        return 0
    if "#include <dlfcn.h>" not in s:
        marker = "#include <juce_graphics/juce_graphics.h>"
        if marker in s:
            s = s.replace(marker, marker + "\n#include <dlfcn.h>", 1)
        else:
            s = "#include <dlfcn.h>\n" + s
    old = """        CGImageRef screenShot = CGWindowListCreateImage (CGRectNull,
                                                         kCGWindowListOptionIncludingWindow,
                                                         (CGWindowID) [nsWindow windowNumber],
                                                         kCGWindowImageBoundsIgnoreFraming);"""
    new = """        // JUCE_VESPERA_DLSYM_SNAPSHOT: Xcode 26 / macOS 15+ SDK marks
        // CGWindowListCreateImage unavailable; resolve the legacy symbol at runtime.
        using CGWindowListCreateImageFn = CGImageRef (*)(CGRect, CGWindowListOption, CGWindowID, CGWindowImageOption);
        static CGWindowListCreateImageFn juceCreateImageFn = []
        {
            void* sym = nullptr;
            if (void* handle = dlopen("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics", RTLD_LAZY))
                sym = dlsym(handle, "CGWindowListCreateImage");
            return reinterpret_cast<CGWindowListCreateImageFn>(sym);
        }();
        CGImageRef screenShot = juceCreateImageFn != nullptr
            ? juceCreateImageFn (CGRectNull,
                                 kCGWindowListOptionIncludingWindow,
                                 (CGWindowID) [nsWindow windowNumber],
                                 kCGWindowImageBoundsIgnoreFraming)
            : nullptr;
        if (screenShot == nullptr)
            return Image();"""
    if old not in s:
        raise SystemExit("JUCE patch target not found")
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("Patched JUCE macOS window snapshot for Xcode 26 SDK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
