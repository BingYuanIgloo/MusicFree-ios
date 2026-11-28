#!/usr/bin/env python3
"""fix-run60: #59 build failure — expo-clipboard is not installed.

#59 (run 46167705835, head 06c8ac5) FAILED at "Build unsigned IPA"
after 18m: Metro bundling error
  "Unable to resolve module expo-clipboard from
   src/components/panels/types/appDiagnostics.tsx:
   expo-clipboard could not be found within the project or in
   these directories: node_modules"

Root cause: fix-run58 added the diagnostics window
(appDiagnostics.tsx) and its copy button imported expo-clipboard,
but expo-clipboard is in NEITHER package.json NOR yarn.lock — it
was never installed. The error was latent in #57/#58, masked by
the native compile errors (FileSaver, Module.swift) failing first;
once those were fixed, the build reached Metro bundling and hit it.

Fix: use the clipboard library the project ALREADY has —
@react-native-clipboard/clipboard (^1.15.0 in package.json, in
yarn.lock, used the same way in 5 other files: downloadDialog,
associateLrc, musicItemLyricOptions, musicItemOptions,
pluginItem). No dependency change, no lockfile change, so
`yarn install --frozen-lockfile` in the workflow is unaffected.

Audit (same-type check, per the user's rule): scanned all 54 bare
module imports across src/ against package.json. Only TWO are
missing from package.json:
  - expo-clipboard -> REAL BUG, fixed here.
  - expo-modules-core -> NOT a bug: it IS in yarn.lock (2.1.2) as
    a transitive dependency of the other expo packages, so Metro
    resolves it fine — that's why every earlier build worked.
No other missing module. No other file imports expo-clipboard.
"""

import sys

REPLACEMENTS = [
    # ---- 1. appDiagnostics.tsx: swap the clipboard import ----
    (
        "src/components/panels/types/appDiagnostics.tsx",
        'import * as Clipboard from "expo-clipboard";',
        "// 复制用项目已有的 @react-native-clipboard/clipboard\n"
        "//（expo-clipboard 未安装，#59 构建失败于此）。\n"
        'import Clipboard from "@react-native-clipboard/clipboard";',
    ),
    # ---- 2. appDiagnostics.tsx: setStringAsync -> setString ----
    # (@react-native-clipboard/clipboard 的 API 是同步的 setString；
    #  copyLogs 保持 async 不变，调用处不受影响。)
    (
        "src/components/panels/types/appDiagnostics.tsx",
        "        await Clipboard.setStringAsync(text);",
        "        Clipboard.setString(text);",
    ),
]


def main() -> int:
    failures = []
    for path, old, new in REPLACEMENTS:
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
        except FileNotFoundError:
            failures.append(f"{path}: file not found")
            continue
        count = content.count(old)
        if count != 1:
            failures.append(f"{path}: expected 1 match, found {count}")
            continue
        content = content.replace(old, new)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"OK {path}")
    if failures:
        print("FAILURES:")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print("ALL OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
