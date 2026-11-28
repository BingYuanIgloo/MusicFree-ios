#!/usr/bin/env python3
"""fix-run64: RCT_EXPORT_VIEW_PROPERTY takes 2 args (name, type), not 3.

Build #61 failed (run 46186024115, 7 min, step "Build unsigned IPA"):
  LiquidGlassView.m:87-90: error: too many arguments provided to
  function-like macro invocation + unknown type name
  'RCT_EXPORT_VIEW_PROPERTY'.
Cause: fix-run63 wrote
  RCT_EXPORT_VIEW_PROPERTY(glassTint, UIColor, LiquidGlassView)
but the macro is 2-arg: RCT_EXPORT_VIEW_PROPERTY(name, type)
(it expands to RCT_REMAP_VIEW_PROPERTY(name, name, type); the view
class is NOT an argument — the manager's -view returns the view).
Fix: drop the trailing ', LiquidGlassView' from all four calls.

Audit (same-type / related, 2026-11-28):
- These four are the ONLY RCT_EXPORT_VIEW_PROPERTY /
  RCT_REMAP_VIEW_PROPERTY / RCT_CUSTOM_VIEW_PROPERTY calls in the
  whole repo (grep ios/ src/) — no other instance of this bug.
- RCT_EXPORT_MODULE(FileSaver) and RCT_EXPORT_MODULE(LiquidGlassView)
  are both correct (module name matches the JS require).
- The UIGlassEffect code compiled with NO errors under Xcode 26.3 /
  iOS 26.2 SDK (build got past pod install and into the compile of
  this file; the only errors were these four macro lines).
- Xcode 26.3 selection and pod install both PASSED in #61.
"""
import sys
from pathlib import Path

PATH = Path("ios/LiquidGlass/LiquidGlassView.m")

OLD = [
    "RCT_EXPORT_VIEW_PROPERTY(glassTint, UIColor, LiquidGlassView)",
    "RCT_EXPORT_VIEW_PROPERTY(glassFallbackColor, UIColor, LiquidGlassView)",
    "RCT_EXPORT_VIEW_PROPERTY(glassCornerRadius, CGFloat, LiquidGlassView)",
    "RCT_EXPORT_VIEW_PROPERTY(glassInteractive, BOOL, LiquidGlassView)",
]
NEW = [
    "RCT_EXPORT_VIEW_PROPERTY(glassTint, UIColor)",
    "RCT_EXPORT_VIEW_PROPERTY(glassFallbackColor, UIColor)",
    "RCT_EXPORT_VIEW_PROPERTY(glassCornerRadius, CGFloat)",
    "RCT_EXPORT_VIEW_PROPERTY(glassInteractive, BOOL)",
]


def main():
    raw = PATH.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in zip(OLD, NEW):
        if old not in text:
            print(f"MISSING (not found, aborting): {old}")
            sys.exit(1)
        text = text.replace(old, new)
    # Verify: every RCT_EXPORT_VIEW_PROPERTY line now has exactly 1 comma.
    for line in text.split("\n"):
        if "RCT_EXPORT_VIEW_PROPERTY" in line and line.count(",") != 1:
            print(f"STILL WRONG: {line}")
            sys.exit(1)
    out = text.replace("\n", "\r\n") if crlf else text
    PATH.write_bytes(out.encode("utf-8"))
    print("fix-run64 applied: 4 RCT_EXPORT_VIEW_PROPERTY calls fixed (3-arg -> 2-arg)")


if __name__ == "__main__":
    main()
