#!/usr/bin/env python3
"""fix-run68: same-class follow-ups to the run67 user report, plus the
simulator panel smoke test the user asked for (2026-11-29 ~10:06 EST).

RUN67 LEFT THESE BEHIND (audit of master @391ebbe):
  (1) searchMusicList page still autoFocuses its search Input
      (src/pages/searchMusicList/index.tsx:50) — the EXACT same
      mechanism as the search-page flash run67 fixed (keyboard pops
      during the slide_from_right transition, page jumps once).
      Run67 fixed searchPage/components/navBar.tsx but this second
      search page was missed.
  (2) Panel text inputs autoFocus while the panel is still sliding up
      (250ms translateY) with KeyboardAvoidingView behavior="height":
      the keyboard rising mid-slide resizes the panel mid-animation,
      same jump class as the search flash. Two panels:
        - CreateMusicSheet (createMusicSheet.tsx:52, RNGH TextInput
          autoFocus)
        - SimpleInput (simpleInput.tsx:33 default autoFocus=true, :59)
          — used by 6 call sites (importMusicSheet, pluginItem x2,
          pluginList, backupSetting, basicSetting), all affected.
      Other panel TextInputs (associateLrc, searchLrc, colorPicker,
      setUserVariables, editMusicSheetInfo) do NOT autoFocus — no change.
  (3) The simulator smoke test only renders the home page, so panel
      crashes and panel clipping escape it (#66's panelBase crash and
      #67's clip-through both shipped past it). Fix: a smoke-only deep
      link that opens the playlist panel in the simulator, plus the
      workflow step that opens it and screenshots it (ios-build.yml,
      edited locally — NOT by this script, it must be uploaded via the
      web UI like other workflow files).

BUG 3 MECHANISM — why a deep link, not a tap:
  `xcrun simctl` has no tap/click command, and AppleScript clicking
  in the Simulator window needs Accessibility permission the GitHub
  runner does not reliably have. The app already handles deep links
  (Linking listener in bootstrap.ts extraMakeup), so a smoke-only
  URL is the deterministic route. It MUST use the registered scheme
  com.anonymous.musicfree (Info.plist CFBundleURLSchemes) — the
  `musicfree://` scheme is NOT registered, so iOS never routes
  `musicfree://...` to the app; the existing `musicfree://install/`
  branch in handleLinkingUrl can therefore never fire from a real
  deep link (pre-existing latent issue, noted, not changed here).

AUDITED AND CLEAN (no change):
  - preflight 6 checks: ALL PASS on 391ebbe (301 TS files, 53 modules,
    no duplicate imports, no missing JSX imports, Swift params <= 8,
    no bad ObjC selectors).
  - SafeAreaView bottom edges: none left on iOS (only verticalSafeAreaView
    iOS->[], home/mine top, searchPage left/right).
  - GlassView: userInteractionEnabled=NO on the native view and its
    effectView (LiquidGlassView.m) — the absoluteFill glass layer can
    never swallow touches. All <GlassView> usages import it (preflight
    JSX check).
  - MusicBar memo(() => true): only blocks parent re-renders; the
    internal panelInfoStore.useValue() / useCurrentMusic() subscriptions
    still re-render, so the run67 hide-bars fix works.
  - BottomTabBar: all hooks run before the `if (panelInfoState.name)
    return null` early return.
  - PlayList panel renders fine with an empty queue (FlashList with
    empty data, initialScrollIndex undefined) — safe to open in the
    simulator with no music loaded.
  - ListItem glass prop: `colors` is in scope (useColors in the same
    component); glass defaults false.
"""
import sys
from pathlib import Path


def _read(path):
    raw = Path(path).read_bytes()
    crlf = b"\r\n" in raw
    return raw.decode("utf-8").replace("\r\n", "\n"), crlf


def _write(path, text, crlf):
    out = text.replace("\n", "\r\n") if crlf else text
    Path(path).write_bytes(out.encode("utf-8"))


def _apply(path, edits):
    """edits: list of (old, new, count). All must be found."""
    text, crlf = _read(path)
    for old, new, count in edits:
        n = text.count(old)
        if n < count:
            print(f"FAIL {path}: expected >= {count}x, found {n}x:\n---\n{old}\n---")
            sys.exit(1)
        text = text.replace(old, new, count)
    _write(path, text, crlf)
    print(f"  ok {path} ({len(edits)} edits)")


# ---------------------------------------------------------------- bug 1
def fix_search_music_list_flash():
    # 歌单内搜索页：和搜索页同一毛病——Input autoFocus 让键盘在
    # slide_from_right 转场动画进行中弹出来，页面跳一下（闪屏）。
    # 照抄 run67 搜索页 NavBar 的修法：去掉 autoFocus，转场结束
    # （InteractionManager.runAfterInteractions，600ms 超时兜底）
    # 后再聚焦。base Input 在 run67 已改成 forwardRef，可接 ref。
    _apply("src/pages/searchMusicList/index.tsx", [
        (
            'import React, { useState } from "react";\nimport { StyleSheet } from "react-native";',
            'import React, { useCallback, useRef, useState } from "react";\nimport { InteractionManager, StyleSheet, TextInput } from "react-native";\nimport { useFocusEffect } from "@react-navigation/native";',
            1,
        ),
        (
            """    const colors = useColors();
    const { t } = useI18N();
""",
            """    const colors = useColors();
    const { t } = useI18N();

    const inputRef = useRef<TextInput>(null);
    const focusedRef = useRef(false);
    // 键盘不要在转场动画进行中弹出来：动画中弹键盘会让整个页面
    // 跳一下（闪屏）。和搜索页是同一类问题（run67 修了搜索页，
    // 这里漏了）。等转场结束再聚焦，键盘随后滑出，页面已定。
    useFocusEffect(
        useCallback(() => {
            focusedRef.current = false;
            const task = InteractionManager.runAfterInteractions(() => {
                if (!focusedRef.current) {
                    focusedRef.current = true;
                    inputRef.current?.focus();
                }
            });
            const timer = setTimeout(() => {
                if (!focusedRef.current) {
                    focusedRef.current = true;
                    inputRef.current?.focus();
                }
            }, 600);
            return () => {
                task.cancel();
                clearTimeout(timer);
            };
        }, []),
    );
""",
            1,
        ),
        (
            """                <Input
                    style={style.searchBar}
                    fontColor={colors.appBarText}
                    placeholder={t("searchMusicList.searchPlaceHolder")}
                    accessible
                    autoFocus
                    accessibilityLabel="搜索框\"""",
            """                <Input
                    ref={inputRef}
                    style={style.searchBar}
                    fontColor={colors.appBarText}
                    placeholder={t("searchMusicList.searchPlaceHolder")}
                    accessible
                    accessibilityLabel="搜索框\"""",
            1,
        ),
    ])


# ---------------------------------------------------------------- bug 2a
def fix_create_music_sheet_focus():
    # 新建歌单面板：RNGH TextInput autoFocus，面板 250ms 滑入动画
    # 还没走完键盘就升起来，KeyboardAvoidingView（behavior="height"）
    # 跟着改高度，面板跳一下。动画走完（350ms）再聚焦。
    _apply("src/components/panels/types/createMusicSheet.tsx", [
        (
            'import React, { useState } from "react";',
            'import React, { useEffect, useRef, useState } from "react";',
            1,
        ),
        (
            """    const [input, setInput] = useState("");
    const colors = useColors();
""",
            """    const [input, setInput] = useState("");
    const colors = useColors();

    const inputRef = useRef<TextInput>(null);
    // 面板滑入动画 250ms 进行中不要弹键盘：键盘升起会让
    // KeyboardAvoidingView（behavior="height"）改高度、面板跳一下，
    // 和搜索页转场中弹键盘闪屏是同一类问题。等动画走完再聚焦。
    useEffect(() => {
        const timer = setTimeout(() => {
            inputRef.current?.focus();
        }, 350);
        return () => clearTimeout(timer);
    }, []);
""",
            1,
        ),
        (
            """                    <TextInput
                        value={input}
                        onChangeText={_ => {
                            setInput(_);
                        }}
                        autoFocus
                        accessible""",
            """                    <TextInput
                        ref={inputRef}
                        value={input}
                        onChangeText={_ => {
                            setInput(_);
                        }}
                        accessible""",
            1,
        ),
    ])


# ---------------------------------------------------------------- bug 2b
def fix_simple_input_focus():
    # 通用输入面板：autoFocus 默认 true，同样在面板滑入动画进行中
    # 弹键盘、面板跳一下。6 个调用点（导入歌单、插件项 x2、插件列表、
    # 备份设置、基础设置）全都走这里，一处修全修好。autoFocus=false
    # 的调用仍不聚焦（effect 开头就 return）。
    _apply("src/components/panels/types/simpleInput.tsx", [
        (
            'import React, { useState } from "react";',
            'import React, { useEffect, useRef, useState } from "react";',
            1,
        ),
        (
            """    const [input, setInput] = useState("");
    const colors = useColors();
""",
            """    const [input, setInput] = useState("");
    const colors = useColors();

    const inputRef = useRef<TextInput>(null);
    // autoFocus 不要在面板滑入动画（250ms）进行中弹键盘：键盘升起
    // + KeyboardAvoidingView（behavior="height"）改高度会让面板跳
    // 一下，和搜索页转场闪屏同一类问题。等动画走完再聚焦。
    useEffect(() => {
        if (!autoFocus) {
            return;
        }
        const timer = setTimeout(() => {
            inputRef.current?.focus();
        }, 350);
        return () => clearTimeout(timer);
    }, []);
""",
            1,
        ),
        (
            """                    <TextInput
                        value={input}
                        accessible
                        autoFocus={autoFocus}""",
            """                    <TextInput
                        ref={inputRef}
                        value={input}
                        accessible""",
            1,
        ),
    ])


# ---------------------------------------------------------------- bug 3
def fix_smoke_panel_deeplink():
    # 冒烟测试专用深链：模拟器里用 simctl openurl 直接打开播放列表
    # 面板，验证面板渲染/覆盖（#67 的穿模修的就是它）。真机上没有
    # 入口，只有显式打开这个 URL 才会触发；不要用作其它功能。
    # scheme 必须是已注册的 com.anonymous.musicfree。
    _apply("src/entry/bootstrap/bootstrap.ts", [
        (
            'import { getCurrentDialog, showDialog } from "@/components/dialogs/useDialog.ts";',
            'import { getCurrentDialog, showDialog } from "@/components/dialogs/useDialog.ts";\nimport { showPanel } from "@/components/panels/usePanel";',
            1,
        ),
        (
            """            } else if (url.endsWith(".js")) {""",
            """            } else if (url.startsWith("com.anonymous.musicfree://smoke/panel/")) {
                // 冒烟测试专用：模拟器里用 simctl openurl 直接打开指定
                // 面板，验证面板渲染/覆盖（#67 的穿模修的就是播放列表
                // 面板）。真机上没有入口，只有显式打开这个 URL 才会
                // 触发；不要用作其它功能。注意 scheme 必须是已注册的
                // com.anonymous.musicfree——musicfree:// 未在 Info.plist
                // 注册，iOS 不会把它路由给 App（现有的 musicfree://install/
                // 分支也因此从深链走不通）。
                const name = url.slice("com.anonymous.musicfree://smoke/panel/".length);
                if (name === "PlayList") {
                    showPanel("PlayList");
                    console.log("[smoke] opened panel PlayList");
                }
            } else if (url.endsWith(".js")) {""",
            1,
        ),
    ])


if __name__ == "__main__":
    fix_search_music_list_flash()
    fix_create_music_sheet_focus()
    fix_simple_input_focus()
    fix_smoke_panel_deeplink()
    print("fix-run68 applied: all edits done")
