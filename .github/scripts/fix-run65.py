#!/usr/bin/env python3
"""fix-run65: remove duplicate StyleSheet import in bottomTabBar.

Build #62 failed (run 46196534531, 11 min, Metro bundling):
  src/components/bottomTabBar/index.tsx:11:9: SyntaxError: Identifier
  'StyleSheet' has already been declared.
Cause: fix-run63, when adding the GlassView import, also added a
second `import { StyleSheet } from "react-native";` at line 11,
although line 4 already reads
  import { Pressable, StyleSheet, View } from "react-native";
Metro/Babel rejects the duplicate binding. The native LiquidGlass
code compiled fine in #62 (libLiquidGlass.a was created) — this was
purely the JS duplicate import.
Fix: delete the duplicate line 11.

Audit (same-type, 2026-11-28): scanned every src/**/*.ts(x) for an
identifier imported twice in one file (comments stripped). Only one
real duplicate exists: this StyleSheet in bottomTabBar. The only
other hit, topListItem.tsx ROUTE_PATH/useNavigate, is a FALSE
POSITIVE — the second occurrence is a commented-out import
(`// import {ROUTE_PATH, useNavigate} from '@/entry/router';`),
not a real import; the file is fine and is left untouched.
Related tooling gap (fixed locally, not in the repo): preflight's TS
transpile (transpileModule) does NOT catch duplicate imports, which
is why this reached the build. Added a duplicate-import check to
~/workspace/musicfree-work/preflight.py (5th check) so the gate
catches this class locally from now on.
"""
import sys
from pathlib import Path

PATH = Path("src/components/bottomTabBar/index.tsx")
DUP = 'import { StyleSheet } from "react-native";\n'


def main():
    raw = PATH.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text.count(DUP) != 1:
        print(f"expected exactly 1 duplicate line, found {text.count(DUP)}; aborting")
        sys.exit(1)
    # The FIRST StyleSheet import lives in line 4's combined import;
    # the duplicate is the standalone line (line 11). Remove it.
    text = text.replace(DUP, "", 1)
    if 'import { StyleSheet } from "react-native";' in text:
        print("duplicate line still present; aborting")
        sys.exit(1)
    out = text.replace("\n", "\r\n") if crlf else text
    PATH.write_bytes(out.encode("utf-8"))
    print("fix-run65 applied: removed duplicate StyleSheet import from bottomTabBar/index.tsx")


if __name__ == "__main__":
    main()
