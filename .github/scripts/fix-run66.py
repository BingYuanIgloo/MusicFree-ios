#!/usr/bin/env python3
"""fix-run66: panelBase <View> used but never imported (crash) + preflight gap.

USER REPORT (2026-11-29 ~06:02 EST, build #65, phone test):
  (1) Tapping a music list pops the crash screen:
      ReferenceError: Property 'View' doesn't exist
      at _default (main.jsbundle:187089:53) at renderWithHooks
  (2) Importing the plus3 backup restores only 10/29 plugins
      ("10 成功，19 失败"), on proxy AND direct.

BUG 1 — ROOT CAUSE (mine, from run62):
  src/components/panels/base/panelBase.tsx uses <View> twice for the
  draggable grabber handle added in run62 (lines 204-205):
      <View style={style.handle}>
          <View ... />
      </View>
  but the react-native import (lines 5-13) lists Platform,
  BackHandler, DeviceEventEmitter, KeyboardAvoidingView,
  NativeEventSubscription, Pressable, StyleSheet, Dimensions —
  NO View. Every bottom panel (music-item options, comments, ...)
  renders through panelBase, so tapping any song/list item crashes
  with "Property 'View' doesn't exist". The home page itself renders
  fine, which is why the simulator smoke test (home page only) never
  caught it.
  Fix: add View to the react-native import.

AUDIT (same-type, 2026-11-29): scanned every src/**/*.tsx for a
capitalized JSX tag used but not imported/defined (multi-line and
`import Default, { Named }` imports handled; TS generics like
Array<T> / useState<T> / <T extends ...> excluded by the char
before '<'; props-destructuring aliases like `left: Left` counted
as local). ONLY real miss in the whole tree: this View in
panelBase. Everything else was a false positive:
  - musicQuality/playRate/simpleSelect <Fragment>: Fragment IS
    imported (`import React, { Fragment } from "react"`).
  - backupSetting <ListItemHeader>: IS imported (line 1).
  - musicItem <Left>: a prop, destructured as `left: Left`.
  - useDialog.ts / plugin.d.ts <T>: TS generics, not JSX.
Related tooling gap (fixed locally, not in the repo): preflight's
TS transpile (transpileModule) does NOT do semantic checking, so a
missing import is invisible to it — that is why this reached the
build. Added a missing-import JSX check to
~/workspace/musicfree-work/preflight.py (6th check) so the gate
catches this class locally from now on.

BUG 2 — ROOT CAUSE (NOT an app bug):
  Checked all 29 plugin URLs in the plus3 backup from the VM:
  reachable 10/29, unreachable 19/29 — EXACTLY the user's
  "10 成功，19 失败". The 18 hebijunge.github.io URLs all 404:
  the author dropped version numbers from the filenames
  (kugou-source.plugin.v1.9.24.js -> kugou-source.plugin.js).
  The 19th, 柠檬酸钠 (music.nairocy.com), is dead — its site
  drops the connection and Wayback has no snapshot; the author's
  gitee repo has no such file, and no mirror exists.
  The app restores correctly (it counts 10 ok + 19 fail and keeps
  going); the URLs themselves are dead. Fix is in the BACKUP FILE,
  not the app: a corrected backup (28 plugins — 18 hebijunge URLs
  switched to the unversioned names, all verified HTTP 200;
  柠檬酸钠 dropped, its source is gone) is delivered separately
  as MusicFreeBackup_iOS_v0.6.2_18_chain2_plus3_fixed.json.
  No app change needed for bug 2.
"""
import sys
from pathlib import Path

PANEL = Path("src/components/panels/base/panelBase.tsx")
OLD_IMPORT = """import {
    Platform,
    BackHandler,
    DeviceEventEmitter,
    KeyboardAvoidingView,
    NativeEventSubscription,
    Pressable,
    StyleSheet,
    Dimensions,
} from "react-native";"""
NEW_IMPORT = """import {
    Platform,
    BackHandler,
    DeviceEventEmitter,
    KeyboardAvoidingView,
    NativeEventSubscription,
    Pressable,
    StyleSheet,
    Dimensions,
    View,
} from "react-native";"""


def fix_panelbase():
    raw = PANEL.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if OLD_IMPORT not in text:
        print("panelBase import block not found as expected; aborting")
        sys.exit(1)
    if text.count("    View,\n") > 0:
        print("View already in the import list; aborting")
        sys.exit(1)
    text = text.replace(OLD_IMPORT, NEW_IMPORT, 1)
    # sanity: both <View> usages now have their import
    if "<View" not in text or "View," not in text:
        print("sanity check failed after edit; aborting")
        sys.exit(1)
    out = text.replace("\n", "\r\n") if crlf else text
    PANEL.write_bytes(out.encode("utf-8"))
    print("fix-run66 applied: added View to panelBase.tsx react-native import")


if __name__ == "__main__":
    fix_panelbase()
