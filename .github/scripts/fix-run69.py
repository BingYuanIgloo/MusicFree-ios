#!/usr/bin/env python3
"""fix-run69: audit batch after build #68 (head db4890e).

Three parallel audits of master @db4890e, every finding verified against
the code before being accepted. Do NOT commit/push/trigger a build from
here — this script only applies the edits; the parent uploads it via the
fix workflow (fix-run69.yml) like run68.

AGENT 1 — autoFocus / crash risks:
  (A1) Search pages re-pop the keyboard on EVERY return from a detail
      page: searchPage/components/navBar.tsx:36-56 and
      searchMusicList/index.tsx:41-61 both reset focusedRef to false on
      every useFocusEffect run. Focus only on first mount.
  (A2) Unguarded Color() on persisted theme values can throw in render:
      theme.ts:83-91 trusts stored theme.colors wholesale; colorPicker
      parses 5x in useState initializers; useColors.ts:46 and
      setCustomTheme/body.tsx:214 parse in render. Sanitize once at
      load in Theme.setup() (valid stored keys over dark defaults) and
      parse defensively in colorPicker. No theme defaults changed.
  (A3) result.assets?.[0].uri false safety (empty assets array ->
      .uri throws) in 6 sites: editSheetDetail:39, editMusicSheetInfo:41,
      setCustomTheme/body:31 (already have `if (!uri) return;` after),
      musicItemLyricOptions:125+150 (no ?. at all), backupSetting:99
      (readAsStringAsync(pickResult.assets[0].uri) — needs a real guard,
      not just ?., or readAsStringAsync(undefined) still throws and
      aborts the restore flow). Fix: ?.[0]?.uri + guards.
  (A4) sheetTags.tsx:63 maps plugin-provided tagGroupItem.data with no
      guard (type says required, runtime JSON unvalidated). -> ?? [].

AGENT 2 — Liquid Glass gaps + safe-area:
  (B1) Home shortcut cards (ActionButton) still solid while siblings
      (home search bar, Mine cards) are glassed.
  (B2) Five panels' ListItem rows missing the `glass` prop
      (musicItemOptions:304 already has it): addToMusicSheet:49,85;
      importMusicSheet:39; simpleSelect:47; musicItemLyricOptions:223;
      setUserVariables:55.
  (B3) Fab still solid (colors.backdrop, 108x108, radius 54).
  (B4) Hand-rolled primary Confirm in editMusicSheetInfo:138-148
      bypasses the glassed Button base (dimensions identical).
  (B5) timingClose pills flat translucent fills: timeItem #99999999
      radius 12, cancelButton #ff666699 radius 8.
  (B6) Plugin card solid while its buttons are glass:
      pluginItem:207 (backgroundColor colors.card, radius 8).
  (B7) Search page's search field flat: searchPage navBar:76-91
      (Input bg colors.pageBackground, radius 64, height 64).
      Panel inputs NOT included — only after B7 verifies.
  (C1) safeAreaInsets declared but never used in 8 panels (exactly 1
      occurrence each = the declaration): addToMusicSheet:26,
      importMusicSheet:22, musicItemLyricOptions:45, musicItemOptions:63,
      musicQuality:30, playRate:28, sheetTags:23, simpleSelect:30.
      Content ends flush at the screen bottom under the Home Indicator.
      -> contentContainerStyle={{ paddingBottom: safeAreaInsets.bottom }}
      on each list (4 FlatList, 4 ScrollView). The two options panels'
      ListFooterComponent (rpx(30)) is left alone.
  (C2) panelBase top-branch overshoot: panelBase.tsx:195 puts the
      bottom edge ~59pt below the screen; only timingClose:47 and
      setUserVariables:33 use positionMethod="top". TimingClose clips
      ~8-10pt of the cancel row when a countdown is running.
      -> subtract safeAreaInsets.bottom in the top branch.
  (C3) Bottom-anchored bars on VerticalSafeAreaView pages (edges=[] on
      iOS) have no bottom inset: musicListEditor bottom bar (wrapper
      height rpx(144), cells each bg colors.appBar — wrapper itself has
      NO background, so glassing the wrapper alone would be invisible)
      and fileSelector scan button (height rpx(120), bg colors.appBar).
      -> height + insets.bottom, paddingBottom insets.bottom,
      backgroundColor appBar + GlassView absoluteFill tint appBar.
      Model: BottomTabBar's paddingBottom: insets.bottom.

AGENT 3 — lyric display / Dynamic Island:
  (D1) HIGH — Repeated identical lyric lines freeze the detail-page
      highlight AND the island's next line: lyricManager.ts:150
      compares only `lrc` text; getPosition() correctly returns the new
      item with a different index for repeats. Headless path same bug:
      service/index.ts:133 compares only the line text. Fix: compare
      index too (foreground) / time (headless, new sentinel
      lastHeadlessLyricTime, reset at all 6 reset sites).
  (D2) HIGH — Translation toggle does nothing to the island (two
      compounding bugs): (a) lyricOperations.tsx:107-113 sets the flag
      + scrolls only; nothing subscribes, syncLiveActivity() reads it
      at lyricManager.ts:240 — add a syncLiveActivity() call after the
      set. (b) Headless ignores the toggle: service/index.ts:130,143
      call splitLyricLine with translation unconditionally — gate on
      PersistStatus "lyric.showTranslation".
  (D3) MEDIUM — lyricManager.setup() has no idempotency guard;
      TrackPlayerError retry path double-registers every lyric
      listener (setup() called from bootstrap.ts:203; initTrackPlayer
      is called at bootstrap.ts:104 AND again via dialog at
      BootstrapComponent.tsx:39; the player is a singleton so the
      listeners survive). -> setupDone guard.
  (D4) MEDIUM — Module.swift start race: existing activity ended
      fire-and-forget while Activity.request runs immediately after,
      so two Live Activities transiently exist; a rapid second start
      can see the not-yet-ended old activity as .first, end it again,
      and request a SECOND new-song activity, while the same-song
      branch only updates .first — the duplicate keeps stale content
      until its 2-min staleDate. Safe variant (NOT the async closure
      the audit first proposed — that breaks the TS contract:
      liveActivityLyrics.ts:157-167 uses startActivity's return value
      synchronously as a boolean; an async Function returns a Promise,
      always truthy, so failure would never be detected): after a
      successful Activity.request, AND in the same-song update branch,
      launch a Task that ends all activities except the one just
      created/updated — converges to one activity within ms, preserves
      the sync Bool contract, adds no param.
  (D5) LOW-MEDIUM — Headless sync never pushes during intro / empty
      lines, so a backgrounded title-only island can expire:
      service/index.ts:119-121 (pos < first line) and :136 (empty
      line) both skip the 45s heartbeat push that renews the native
      2-min staleDate; foreground syncLiveActivity() DOES push
      title-only/empty lines. Safe variant: when pos < first line OR
      line is empty, if heartbeatDue AND lastHeadlessLyricLine is
      non-empty (island may be alive), push a title-only heartbeat
      and update lastHeadlessPushTime only — leave the line sentinel
      untouched (it is the "ever pushed" sentinel). The
      `if (lastHeadlessLyricLine)` end-guards are NOT replaced with
      isLyricsLiveActivityActive().
  (D6) LOW-MEDIUM — Concurrent syncLiveActivity() calls can complete
      out of order: async, awaits getProgress() after reading
      currentLyricItem; callers fire it without awaiting. -> syncSeq
      guard: stale completions return before startLyricsLiveActivity.
  (D7) LOW — Detail page appends a bare "\\n" for lines with no
      translation: lyric/index.tsx:303-307, while lrcParser sets
      translation = "" for unmatched lines. -> also require
      item.translation truthy.
  (D8) LOW — Whitespace-only translation crashes the lyric merge and
      loses the whole lyric: lrcParser.ts:96-117 while loop has no
      length guard; translation truthy but parsing to zero items ->
      transLrcItems[0] undefined -> .time throws; constructor runs
      inside refreshLyric's try/catch so the song falls to
      setLyricAsNoLyricState(). -> only merge when
      transLrcItems.length > 0.
  (D9) Smoke deepening: add TimingClose as a second panel —
      bootstrap.ts smoke branch handles only "PlayList"; TimingClose
      takes no props, purely local (countdown state, no music
      item/network/plugin), lowest false-positive risk. ios-build.yml
      gets the mirrored step (edited locally, NOT by this script —
      it must be uploaded via the web UI like other workflow files).

AUDITED AND CLEAN (no change):
  - autoFocus appears only in simpleInput.tsx (already deferred in
    run68); .focus() only at the 5 known-fixed sites; no other panel
    TextInput auto-focuses; dialog inputs don't auto-focus.
  - require() only static images; no duplicate imports; index/[0]
    derefs elsewhere verified guarded.
  - Glass exclusions stand: IconButton globally, music-list rows,
    dialogs, lyric-page icons. Chip/TypeTag small pills DEFERRED
    (many small pills, noisy, least gain).
  - TS<->Swift ContentState match (startActivity 8 args match
    Module.swift order/names and Attributes.swift fields;
    updateActivity 7 args match); MMKV writer/reader match;
    endActivity coverage; multi-timestamp LRC parsing verified by
    executing the loop in Node; getPosition correct for repeats;
    updateLyricsLiveActivity dead code (zero callers — not filed).
  - Module.swift startActivity stays 8 params (expo-modules-core
    limit). No theme defaults, download/quality behavior, musicfree://
    scheme, lyric cleaning allowlist, or lyric layout spec changed.
    No loading screen added. Detail page stays theme-aware.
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


# ---------------------------------------------------------------- A1
def fix_search_refocus_on_return():
    # 搜索页、歌单内搜索页：useFocusEffect 每次回到本页都会重跑，之
    # 前每次都把 focusedRef 重置，导致从详情页返回时键盘又弹出来盖
    # 住搜索结果。只在首次挂载聚焦，之后由用户自己点输入框。
    for path in (
        "src/pages/searchPage/components/navBar.tsx",
        "src/pages/searchMusicList/index.tsx",
    ):
        _apply(path, [
            (
                "    const focusedRef = useRef(false);",
                "    const hasAutoFocusedRef = useRef(false);",
                1,
            ),
            (
                "            focusedRef.current = false;\n",
                "            if (hasAutoFocusedRef.current) {\n"
                "                return;\n"
                "            }\n",
                1,
            ),
            (
                "                if (!focusedRef.current) {\n"
                "                    focusedRef.current = true;",
                "                if (!hasAutoFocusedRef.current) {\n"
                "                    hasAutoFocusedRef.current = true;",
                2,
            ),
        ])
    # 注释同步说明“只首次聚焦”。
    _apply("src/pages/searchPage/components/navBar.tsx", [
        (
            "    // 键盘不要在转场动画进行中弹出来：动画中弹键盘会让整个页面\n"
            "    // 跳一下（闪屏）。等转场结束再聚焦，键盘随后滑出，页面已定。\n",
            "    // 键盘不要在转场动画进行中弹出来：动画中弹键盘会让整个页面\n"
            "    // 跳一下（闪屏）。等转场结束再聚焦，键盘随后滑出，页面已定。\n"
            "    // 只在首次挂载聚焦：useFocusEffect 每次回到本页都会重跑，\n"
            "    // 之前每次都把 focusedRef 重置，导致从详情页返回时键盘又\n"
            "    // 弹出来盖住搜索结果。只在第一次聚焦，之后由用户自己点。\n",
            1,
        ),
    ])
    _apply("src/pages/searchMusicList/index.tsx", [
        (
            "    // 键盘不要在转场动画进行中弹出来：动画中弹键盘会让整个页面\n"
            "    // 跳一下（闪屏）。和搜索页是同一类问题（run67 修了搜索页，\n"
            "    // 这里漏了）。等转场结束再聚焦，键盘随后滑出，页面已定。\n",
            "    // 键盘不要在转场动画进行中弹出来：动画中弹键盘会让整个页面\n"
            "    // 跳一下（闪屏）。和搜索页是同一类问题（run67 修了搜索页，\n"
            "    // 这里漏了）。等转场结束再聚焦，键盘随后滑出，页面已定。\n"
            "    // 只在首次挂载聚焦：useFocusEffect 每次回到本页都会重跑，\n"
            "    // 之前每次都把 focusedRef 重置，导致从详情页返回时键盘又\n"
            "    // 弹出来盖住搜索结果。只在第一次聚焦，之后由用户自己点。\n",
            1,
        ),
    ])


# ---------------------------------------------------------------- A2
def fix_theme_color_sanitize():
    # 自定义主题的颜色来自 MMKV（用户上次存的），可能是旧版本存下
    # 的不完整对象：直接整个塞给主题，render 里 Color(颜色) 读到
    # undefined 就 throw，整个页面白屏。先按深色默认值补齐，只保
    # 留能解析成颜色的键，坏值丢弃。主题默认值本身不动。
    _apply("src/core/theme.ts", [
        (
            "    } else {\n"
            "        themeStore.setValue({\n"
            "            id: currentTheme,\n"
            "            dark: true,\n"
            "            // @ts-ignore\n"
            "            colors:\n"
            "                (Config.getConfig(\"theme.colors\") as CustomizedColors) ??\n"
            "                darkTheme.colors,\n"
            "        });\n"
            "    }\n",
            "    } else {\n"
            "        // 自定义主题的颜色来自 MMKV（用户上次存的），可能是旧\n"
            "        // 版本存下的不完整对象：直接整个塞给主题，render 里\n"
            "        // Color(颜色) 读到 undefined 就 throw，整个页面白屏。\n"
            "        // 先按深色默认值补齐，只保留能解析成颜色的键。\n"
            "        const storedColors = Config.getConfig(\n"
            "            \"theme.colors\",\n"
            "        ) as CustomizedColors | null;\n"
            "        const safeColors: CustomizedColors = { ...darkTheme.colors };\n"
            "        if (storedColors) {\n"
            "            (Object.keys(darkTheme.colors) as Array<keyof CustomizedColors>).forEach(\n"
            "                key => {\n"
            "                    const value = storedColors[key];\n"
            "                    if (typeof value === \"string\") {\n"
            "                        try {\n"
            "                            Color(value);\n"
            "                            (safeColors as Record<string, string>)[key] = value;\n"
            "                        } catch {\n"
            "                            // 坏值丢弃，留默认值。\n"
            "                        }\n"
            "                    }\n"
            "                },\n"
            "            );\n"
            "        }\n"
            "        themeStore.setValue({\n"
            "            id: currentTheme,\n"
            "            dark: true,\n"
            "            // @ts-ignore\n"
            "            colors: safeColors,\n"
            "        });\n"
            "    }\n",
            1,
        ),
    ])
    # colorPicker：defaultColor 来自面板参数/持久化数据，坏值不能在
    # useState 初始化里直接 throw（整个面板白屏）。解析失败回默认色。
    _apply("src/components/panels/types/colorPicker.tsx", [
        (
            "const areaSize = rpx(420);\n",
            "const areaSize = rpx(420);\n"
            "\n"
            "/** 解析失败就回默认色：defaultColor 来自面板参数/持久化数据，\n"
            " * 坏值不能在 useState 初始化里直接 throw（整个面板白屏）。 */\n"
            "function safeColor(value: string | undefined, fallback: string): Color {\n"
            "    try {\n"
            "        return Color(value ?? fallback);\n"
            "    } catch {\n"
            "        return Color(fallback);\n"
            "    }\n"
            "}\n",
            1,
        ),
        (
            '    const [currentHue, setCurrentHue] = useState(Color(defaultColor).hue());',
            '    const [currentHue, setCurrentHue] = useState(safeColor(defaultColor, "#66ccff").hue());',
            1,
        ),
        (
            '    const [currentSaturation, setCurrentSaturation] = useState(\n'
            '        Color(defaultColor).saturationl(),\n'
            '    );',
            '    const [currentSaturation, setCurrentSaturation] = useState(\n'
            '        safeColor(defaultColor, "#66ccff").saturationl(),\n'
            '    );',
            1,
        ),
        (
            '    const [currentLightness, setCurrentLightness] = useState(\n'
            '        Color(defaultColor).lightness(),\n'
            '    );',
            '    const [currentLightness, setCurrentLightness] = useState(\n'
            '        safeColor(defaultColor, "#66ccff").lightness(),\n'
            '    );',
            1,
        ),
        (
            '    const [currentAlpha, setCurrentAlpha] = useState(\n'
            '        Color(defaultColor).alpha(),\n'
            '    );',
            '    const [currentAlpha, setCurrentAlpha] = useState(\n'
            '        safeColor(defaultColor, "#66ccff").alpha(),\n'
            '    );',
            1,
        ),
        (
            '    const [inputValue, setInputValue] = useState(() =>\n'
            '        Color(defaultColor).rgb().hexa().toString()\n'
            '    );',
            '    const [inputValue, setInputValue] = useState(() =>\n'
            '        safeColor(defaultColor, "#66ccff").rgb().hexa().toString()\n'
            '    );',
            1,
        ),
    ])


# ---------------------------------------------------------------- A3
def fix_assets_empty_guard():
    # result.assets?.[0].uri：空数组时 [0] 是 undefined，.uri 直接
    # throw。前三处后面已有 if (!uri) return；后三处要补守卫。
    for path in (
        "src/components/dialogs/components/editSheetDetail.tsx",
        "src/components/panels/types/editMusicSheetInfo.tsx",
        "src/pages/setCustomTheme/body.tsx",
    ):
        _apply(path, [
            (
                "            const uri = result.assets?.[0].uri;",
                "            const uri = result.assets?.[0]?.uri;",
                1,
            ),
        ])
    _apply("src/components/panels/types/musicItemLyricOptions.tsx", [
        (
            "                    const pickedDoc = result.assets[0].uri;\n"
            "                    const lyricContent = await readAsStringAsync(pickedDoc, {",
            "                    const pickedDoc = result.assets?.[0]?.uri;\n"
            "                    if (!pickedDoc) {\n"
            "                        return;\n"
            "                    }\n"
            "                    const lyricContent = await readAsStringAsync(pickedDoc, {",
            2,
        ),
    ])
    _apply("src/pages/setting/settingTypes/backupSetting.tsx", [
        (
            "            const result = await readAsStringAsync(pickResult.assets[0].uri);",
            "            const pickedUri = pickResult.assets?.[0]?.uri;\n"
            "            if (!pickedUri) {\n"
            "                return;\n"
            "            }\n"
            "            const result = await readAsStringAsync(pickedUri);",
            1,
        ),
    ])


# ---------------------------------------------------------------- A4
def fix_sheet_tags_guard():
    # tagGroupItem.data 来自插件返回的 JSON，类型说必填，运行时不
    # 验证：插件给个缺 data 的分组就 throw，整个面板白屏。
    _apply("src/components/panels/types/sheetTags.tsx", [
        (
            "                                    {tagGroupItem.data.map(_ => (",
            "                                    {(tagGroupItem.data ?? []).map(_ => (",
            1,
        ),
    ])


# ---------------------------------------------------------------- B1
def fix_action_button_glass():
    # 首页快捷入口卡片还是实色，兄弟（首页搜索框、我的页卡片）都已
    # 经是玻璃。圆角：两个调用点都用 actionButtonStyle 覆写成
    # rpx(18)，组件默认 12；玻璃取 18（取大无视觉问题，取小露方角）。
    _apply("src/pages/home/components/ActionButton.tsx", [
        (
            'import Icon, { IIconName } from "@/components/base/icon.tsx";',
            'import Icon, { IIconName } from "@/components/base/icon.tsx";\n'
            'import GlassView from "@/components/glassView";',
            1,
        ),
        (
            "            style={[\n"
            "                styles.wrapper,\n"
            "                {\n"
            "                    backgroundColor: colors.card,\n"
            "                },\n"
            "                style,\n"
            "            ]}>\n"
            "            <>\n",
            "            style={[\n"
            "                styles.wrapper,\n"
            "                {\n"
            "                    backgroundColor: \"transparent\",\n"
            "                },\n"
            "                style,\n"
            "            ]}>\n"
            "            {/* 两个调用点都用 actionButtonStyle 把圆角覆写成\n"
            "              * rpx(18)；玻璃圆角取大不取小——比容器圆角小会在\n"
            "              * 圆角处露方角，比容器大则无视觉问题。 */}\n"
            "            <GlassView\n"
            "                style={StyleSheet.absoluteFill}\n"
            "                tint={colors.card}\n"
            "                fallbackColor={colors.card}\n"
            "                cornerRadius={rpx(18)}\n"
            "            />\n"
            "            <>\n",
            1,
        ),
    ])


# ---------------------------------------------------------------- B2
def fix_panel_listitem_glass():
    # 五个面板的 ListItem 行缺 glass 属性（musicItemOptions:304
    # 已有）。ListItem 的 glass 在内部渲染 GlassView absoluteFill，
    # tint 是 placeholder（listItem.tsx:82）。
    _apply("src/components/panels/types/addToMusicSheet.tsx", [
        (
            "                                <ListItem\n"
            "                                    withHorizontalPadding\n",
            "                                <ListItem\n"
            "                                    glass\n"
            "                                    withHorizontalPadding\n",
            2,
        ),
    ])
    _apply("src/components/panels/types/importMusicSheet.tsx", [
        (
            "                                    <ListItem\n"
            "                                        withHorizontalPadding\n",
            "                                    <ListItem\n"
            "                                        glass\n"
            "                                        withHorizontalPadding\n",
            1,
        ),
    ])
    _apply("src/components/panels/types/simpleSelect.tsx", [
        (
            "                                    <ListItem\n"
            "                                        heightType=\"small\"\n",
            "                                    <ListItem\n"
            "                                        glass\n"
            "                                        heightType=\"small\"\n",
            1,
        ),
    ])
    _apply("src/components/panels/types/musicItemLyricOptions.tsx", [
        (
            "                                    <ListItem\n"
            "                                        withHorizontalPadding\n",
            "                                    <ListItem\n"
            "                                        glass\n"
            "                                        withHorizontalPadding\n",
            1,
        ),
    ])
    _apply("src/components/panels/types/setUserVariables.tsx", [
        (
            "                                <ListItem\n"
            "                                    withHorizontalPadding\n",
            "                                <ListItem\n"
            "                                    glass\n"
            "                                    withHorizontalPadding\n",
            1,
        ),
    ])


# ---------------------------------------------------------------- B3
def fix_fab_glass():
    # 悬浮按钮还是实色（colors.backdrop，108x108，圆角 54）。
    _apply("src/components/base/fab.tsx", [
        (
            'import Icon, { IIconName } from "@/components/base/icon.tsx";',
            'import Icon, { IIconName } from "@/components/base/icon.tsx";\n'
            'import GlassView from "@/components/glassView";',
            1,
        ),
        (
            "            style={[\n"
            "                styles.container,\n"
            "                {\n"
            "                    backgroundColor: colors.backdrop,\n"
            "                    shadowColor: colors.shadow,\n"
            "                },\n"
            "            ]}>\n"
            "            {icon ? (\n",
            "            style={[\n"
            "                styles.container,\n"
            "                {\n"
            "                    backgroundColor: \"transparent\",\n"
            "                    shadowColor: colors.shadow,\n"
            "                },\n"
            "            ]}>\n"
            "            <GlassView\n"
            "                style={StyleSheet.absoluteFill}\n"
            "                tint={colors.backdrop}\n"
            "                fallbackColor={colors.backdrop}\n"
            "                cornerRadius={rpx(54)}\n"
            "            />\n"
            "            {icon ? (\n",
            1,
        ),
    ])


# ---------------------------------------------------------------- B4
def fix_edit_sheet_confirm_button():
    # 编辑歌单信息的确认按钮是手写的 TouchableOpacity + primary 色，
    # 绕过了已玻璃化的 Button 基础组件（尺寸完全一致：高 rpx(72)，
    # 圆角 8）。换成 Button，TouchableOpacity 导入保留（封面选择器
    # 还在用）。
    _apply("src/components/panels/types/editMusicSheetInfo.tsx", [
        (
            'import AppBar from "@/components/base/appBar.tsx";',
            'import AppBar from "@/components/base/appBar.tsx";\n'
            'import { Button } from "@/components/base/button.tsx";',
            1,
        ),
        (
            "                <TouchableOpacity\n"
            "                    activeOpacity={0.6}\n"
            "                    onPress={onConfirm}\n"
            "                    style={[\n"
            "                        {\n"
            "                            backgroundColor: colors.primary,\n"
            "                        },\n"
            "                        style.button,\n"
            "                    ]}>\n"
            "                    <ThemeText color={\"white\"}>{t(\"common.confirm\")}</ThemeText>\n"
            "                </TouchableOpacity>\n",
            "                <Button\n"
            "                    type={\"primary\"}\n"
            "                    text={t(\"common.confirm\")}\n"
            "                    style={style.button}\n"
            "                    onPress={onConfirm}\n"
            "                />\n",
            1,
        ),
    ])


# ---------------------------------------------------------------- B5
def fix_timing_close_pills_glass():
    # 定时关闭的快捷时间 pill 和取消按钮还是半透明纯色填充
    #（#99999999 / #ff666699），同页其它元素已玻璃化。
    _apply("src/components/panels/types/timingClose.tsx", [
        (
            'import rpx from "@/utils/rpx";',
            'import rpx from "@/utils/rpx";\n'
            'import GlassView from "@/components/glassView";',
            1,
        ),
        (
            '        backgroundColor: "#99999999",',
            '        backgroundColor: "transparent",',
            1,
        ),
        (
            '        backgroundColor: "#ff666699",',
            '        backgroundColor: "transparent",',
            1,
        ),
        (
            "                            }}>\n"
            "                                <ThemeText>{time}</ThemeText>\n",
            "                            }}>\n"
            "                                <GlassView\n"
            "                                    style={StyleSheet.absoluteFill}\n"
            "                                    tint={\"#999999\"}\n"
            "                                    fallbackColor={\"#999999\"}\n"
            "                                    cornerRadius={rpx(12)}\n"
            "                                />\n"
            "                                <ThemeText>{time}</ThemeText>\n",
            1,
        ),
        (
            "                        }}>\n"
            "                            <ThemeText>{t(\"panel.timingClose.customize\")}</ThemeText>\n",
            "                        }}>\n"
            "                            <GlassView\n"
            "                                style={StyleSheet.absoluteFill}\n"
            "                                tint={\"#999999\"}\n"
            "                                fallbackColor={\"#999999\"}\n"
            "                                cornerRadius={rpx(12)}\n"
            "                            />\n"
            "                            <ThemeText>{t(\"panel.timingClose.customize\")}</ThemeText>\n",
            1,
        ),
        (
            "                            }}>\n"
            "                                <ThemeText style={styles.cancelButtonText}>{t(\"panel.timingClose.cancelScheduleClose\")}</ThemeText>\n",
            "                            }}>\n"
            "                                <GlassView\n"
            "                                    style={StyleSheet.absoluteFill}\n"
            "                                    tint={\"#ff6666\"}\n"
            "                                    fallbackColor={\"#ff6666\"}\n"
            "                                    cornerRadius={rpx(8)}\n"
            "                                />\n"
            "                                <ThemeText style={styles.cancelButtonText}>{t(\"panel.timingClose.cancelScheduleClose\")}</ThemeText>\n",
            1,
        ),
    ])


# ---------------------------------------------------------------- B6
def fix_plugin_item_glass():
    # 插件卡片还是实色（colors.card，圆角 8），卡片里的按钮已经是
    # 玻璃。GlassView 放容器第一个孩子，盖住容器背景。
    _apply("src/pages/setting/settingTypes/pluginSetting/components/pluginItem.tsx", [
        (
            'import { StyleSheet, View } from "react-native";',
            'import { StyleSheet, View } from "react-native";\n'
            'import GlassView from "@/components/glassView";',
            1,
        ),
        (
            "        <View\n"
            "            style={[\n"
            "                styles.container,\n"
            "                {\n"
            "                    backgroundColor: colors.card,\n"
            "                },\n"
            "            ]}>\n"
            "            <View style={styles.header}>\n",
            "        <View\n"
            "            style={[\n"
            "                styles.container,\n"
            "                {\n"
            "                    backgroundColor: \"transparent\",\n"
            "                },\n"
            "            ]}>\n"
            "            <GlassView\n"
            "                style={StyleSheet.absoluteFill}\n"
            "                tint={colors.card}\n"
            "                fallbackColor={colors.card}\n"
            "                cornerRadius={rpx(8)}\n"
            "            />\n"
            "            <View style={styles.header}>\n",
            1,
        ),
    ])


# ---------------------------------------------------------------- B7
def fix_search_page_input_glass():
    # 搜索页的搜索框还是实色（Input 背景 colors.pageBackground，
    # 圆角 64）。GlassView 放搜索框容器第一个孩子；原生玻璃视图
    # userInteractionEnabled=NO，聚焦不受影响。面板里的输入框
    #（simpleInput / createMusicSheet / associateLrc / searchLrc）
    # 这次不改——先验证 B7。
    _apply("src/pages/searchPage/components/navBar.tsx", [
        (
            'import Button from "@/components/base/textButton.tsx";',
            'import Button from "@/components/base/textButton.tsx";\n'
            'import GlassView from "@/components/glassView";',
            1,
        ),
        (
            "            <View style={style.searchBarContainer}>\n"
            "                <Icon\n",
            "            <View style={style.searchBarContainer}>\n"
            "                <GlassView\n"
            "                    style={StyleSheet.absoluteFill}\n"
            "                    tint={colors.placeholder}\n"
            "                    fallbackColor={colors.placeholder}\n"
            "                    cornerRadius={rpx(64)}\n"
            "                />\n"
            "                <Icon\n",
            1,
        ),
        (
            "                    style={[\n"
            "                        style.searchBar,\n"
            "                        {\n"
            "                            color: colors.text,\n"
            "                            backgroundColor: colors.pageBackground,\n"
            "                        },\n"
            "                    ]}\n",
            "                    style={[\n"
            "                        style.searchBar,\n"
            "                        {\n"
            "                            color: colors.text,\n"
            "                            backgroundColor: \"transparent\",\n"
            "                        },\n"
            "                    ]}\n",
            1,
        ),
    ])


# ---------------------------------------------------------------- C1
def fix_panel_bottom_insets():
    # 8 个面板声明了 safeAreaInsets 却一次都没用（文件里恰好只出现
    # 一次，就是声明本身），内容在屏幕底部贴边结束，被 Home
    # Indicator 盖住。给每个列表加 contentContainerStyle，下边留出
    # 底部安全区。两个选项面板的 ListFooterComponent（rpx(30)）
    # 不动。
    _apply("src/components/panels/types/addToMusicSheet.tsx", [
        (
            "                        <FlatList\n",
            "                        <FlatList\n"
            "                            contentContainerStyle={{\n"
            "                                paddingBottom: safeAreaInsets.bottom,\n"
            "                            }}\n",
            1,
        ),
    ])
    _apply("src/components/panels/types/importMusicSheet.tsx", [
        (
            "                            <FlatList\n",
            "                            <FlatList\n"
            "                                contentContainerStyle={{\n"
            "                                    paddingBottom: safeAreaInsets.bottom,\n"
            "                                }}\n",
            1,
        ),
    ])
    _apply("src/components/panels/types/musicItemOptions.tsx", [
        (
            "                        <FlatList\n",
            "                        <FlatList\n"
            "                            contentContainerStyle={{\n"
            "                                paddingBottom: safeAreaInsets.bottom,\n"
            "                            }}\n",
            1,
        ),
    ])
    _apply("src/components/panels/types/musicItemLyricOptions.tsx", [
        (
            "                        <FlatList\n",
            "                        <FlatList\n"
            "                            contentContainerStyle={{\n"
            "                                paddingBottom: safeAreaInsets.bottom,\n"
            "                            }}\n",
            1,
        ),
    ])
    for path in (
        "src/components/panels/types/musicQuality.tsx",
        "src/components/panels/types/playRate.tsx",
        "src/components/panels/types/sheetTags.tsx",
        "src/components/panels/types/simpleSelect.tsx",
    ):
        _apply(path, [
            (
                "                    <ScrollView\n",
                "                    <ScrollView\n"
                "                        contentContainerStyle={{\n"
                "                            paddingBottom: safeAreaInsets.bottom,\n"
                "                        }}\n",
                1,
            ),
        ])


# ---------------------------------------------------------------- C2
def fix_panel_base_top_overshoot():
    # 顶边弹层：top 按（窗口高 + 顶部安全区）- 高度算，底边超出屏
    # 幕约一个顶部安全区（灵动岛机型约 59pt）。只有 timingClose 和
    # setUserVariables 走 positionMethod="top"；定时关闭内容约
    # 183pt，可见只有约 175pt，倒计时运行时取消行被裁掉约 8-10pt。
    # 再减掉底部安全区，可见约 209pt，内容放得下。
    _apply("src/components/panels/base/panelBase.tsx", [
        (
            "                    top: positionMethod === \"top\" ? (Dimensions.get(\"window\").height + safeAreaInsets.top) - height : Dimensions.get(\"window\").height - height,\n",
            "                    // 顶边弹层也减掉底部安全区：之前底边超出屏幕约一个顶\n"
            "                    // 部安全区，定时关闭的取消行被裁掉约 8-10pt。\n"
            "                    top: positionMethod === \"top\" ? (Dimensions.get(\"window\").height + safeAreaInsets.top - safeAreaInsets.bottom) - height : Dimensions.get(\"window\").height - height,\n",
            1,
        ),
    ])


# ---------------------------------------------------------------- C3
def fix_bottom_bars_safe_area():
    # 底部锚定的栏在 VerticalSafeAreaView 页面上（iOS edges=[]）
    # 没有底部安全区：歌单编辑器底部栏（高 rpx(144)，每个格子自带
    # colors.appBar 背景、容器本身没有背景）和文件选择器的扫描按
    # 钮（高 rpx(120)，背景 colors.appBar）。照 BottomTabBar 的
    # paddingBottom: insets.bottom 做法：高度加底部安全区、下边留
    # 空、容器补 appBar 背景 + 整块玻璃。
    _apply("src/pages/musicListEditor/components/bottom.tsx", [
        (
            'import useColors from "@/hooks/useColors";',
            'import useColors from "@/hooks/useColors";\n'
            'import GlassView from "@/components/glassView";\n'
            'import { useSafeAreaInsets } from "react-native-safe-area-context";',
            1,
        ),
        (
            '    const { musicSheet } = useParams<"music-list-editor">();',
            '    const { musicSheet } = useParams<"music-list-editor">();\n'
            '    const colors = useColors();\n'
            '    const insets = useSafeAreaInsets();',
            1,
        ),
        (
            "        <View style={style.wrapper}>\n",
            "        <View\n"
            "            style={[\n"
            "                style.wrapper,\n"
            "                {\n"
            "                    height: rpx(144) + insets.bottom,\n"
            "                    paddingBottom: insets.bottom,\n"
            "                    backgroundColor: colors.appBar,\n"
            "                },\n"
            "            ]}>\n"
            "            <GlassView\n"
            "                style={StyleSheet.absoluteFill}\n"
            "                tint={colors.appBar}\n"
            "                fallbackColor={colors.appBar}\n"
            "            />\n",
            1,
        ),
    ])
    _apply("src/pages/fileSelector/index.tsx", [
        (
            'import useColors from "@/hooks/useColors";',
            'import useColors from "@/hooks/useColors";\n'
            'import GlassView from "@/components/glassView";\n'
            'import { useSafeAreaInsets } from "react-native-safe-area-context";',
            1,
        ),
        (
            "    const colors = useColors();",
            "    const colors = useColors();\n"
            "    const insets = useSafeAreaInsets();",
            1,
        ),
        (
            "                <View\n"
            "                    style={[\n"
            "                        style.scanBtn,\n"
            "                        {\n"
            "                            backgroundColor: colors.appBar,\n"
            "                        },\n"
            "                    ]}>\n"
            "                    <ThemeText\n",
            "                <View\n"
            "                    style={[\n"
            "                        style.scanBtn,\n"
            "                        {\n"
            "                            backgroundColor: \"transparent\",\n"
            "                            height: rpx(120) + insets.bottom,\n"
            "                            paddingBottom: insets.bottom,\n"
            "                        },\n"
            "                    ]}>\n"
            "                    <GlassView\n"
            "                        style={StyleSheet.absoluteFill}\n"
            "                        tint={colors.appBar}\n"
            "                        fallbackColor={colors.appBar}\n"
            "                    />\n"
            "                    <ThemeText\n",
            1,
        ),
    ])


# ---------------------------------------------------------------- D1+D3+D6
def fix_lyric_manager():
    # D3: setup 只跑一次。initTrackPlayer 在播放器初始化失败重试时
    # 会再调一次，播放器是单例、监听器都在第一次挂好了，重跑会把
    # 每种监听都挂两份（歌词行变化推两次岛、切歌取两次歌词）。
    # D6: syncSeq 序号守卫，并发 sync 中旧的回来发现序号变了就丢弃。
    # D1: 重复歌词行按文本+序号判——副歌重复、“oh oh oh”、连续空
    # 行文本相同但序号不同，只比文本就永远不更新，详情页高亮和岛
    # 上的下一行都会冻在第一次出现的那行。
    _apply("src/core/lyricManager.ts", [
        (
            "    private lastPlaybackPlaying = false;\n",
            "    private lastPlaybackPlaying = false;\n"
            "\n"
            "    // setup 只跑一次的哨兵（见 setup()）和 sync 序号守卫\n"
            "    //（见 syncLiveActivity()）。\n"
            "    private setupDone = false;\n"
            "    private syncSeq = 0;\n",
            1,
        ),
        (
            "    setup() {\n"
            "        // 更新歌词\n",
            "    setup() {\n"
            "        // 只跑一次：initTrackPlayer 在播放器初始化失败重试\n"
            "        // 时会再调一次，播放器是单例，监听器都在第一次挂好\n"
            "        // 了，重跑会把每种监听都挂两份（歌词行变化推两次岛、\n"
            "        // 切歌取两次歌词）。\n"
            "        if (this.setupDone) {\n"
            "            return;\n"
            "        }\n"
            "        this.setupDone = true;\n"
            "        // 更新歌词\n",
            1,
        ),
        (
            "            if (currentLyricItem?.lrc !== newLyricItem?.lrc) {\n"
            "                // 更新当前歌词状态\n"
            "                getDefaultStore().set(currentLyricItemAtom, newLyricItem ?? null);\n"
            "            }\n",
            "            // 行变化按文本+序号判：重复歌词行（副歌重复、“oh oh\n"
            "            // oh”、连续空行）文本相同但序号不同，只比文本就永远\n"
            "            // 不更新，详情页高亮和岛上的下一行都会冻在第一次出\n"
            "            // 现的那行。\n"
            "            if (\n"
            "                currentLyricItem?.index !== newLyricItem?.index ||\n"
            "                currentLyricItem?.lrc !== newLyricItem?.lrc\n"
            "            ) {\n"
            "                // 更新当前歌词状态\n"
            "                getDefaultStore().set(currentLyricItemAtom, newLyricItem ?? null);\n"
            "            }\n",
            1,
        ),
        (
            "        // 歌词行一变就同步一次灵动岛（currentLyricItemAtom 只在行文本\n"
            "        // 变化时更新，所以这里天然就是“行变化才推”，不会每秒都推）。\n",
            "        // 歌词行一变就同步一次灵动岛（currentLyricItemAtom 只在行文本\n"
            "        // 或行序号变化时更新，所以这里天然就是“行变化才推”，不会每秒都推）。\n",
            1,
        ),
        (
            "    async syncLiveActivity() {\n"
            "        if (!this.appConfig.getConfig(\"lyric.showStatusBarLyric\")) {\n",
            "    async syncLiveActivity() {\n"
            "        const seq = ++this.syncSeq;\n"
            "        if (!this.appConfig.getConfig(\"lyric.showStatusBarLyric\")) {\n",
            1,
        ),
        (
            "        } catch {\n"
            "            // 拿不到实时进度就用缓存，不阻塞歌词显示。\n"
            "        }\n"
            "        const startedAtMs = Date.now() - position * 1000;\n",
            "        } catch {\n"
            "            // 拿不到实时进度就用缓存，不阻塞歌词显示。\n"
            "        }\n"
            "        // 并发守卫：sync 是 async 的，getProgress 的 await 期间\n"
            "        // 可能有更新的 sync 进来；旧的回来发现序号变了就丢弃，\n"
            "        // 别让旧行盖掉新行。\n"
            "        if (seq !== this.syncSeq) {\n"
            "            return;\n"
            "        }\n"
            "        const startedAtMs = Date.now() - position * 1000;\n",
            1,
        ),
    ])


# ---------------------------------------------------------------- D1+D2+D5 (headless)
def fix_headless_lyric_sync():
    # D1: 后台按时间判行变化，不按文本（重复行文本相同但时间不同）。
    # 新增 lastHeadlessLyricTime 哨兵，6 处重置点都清掉。
    # D2b: 后台也按翻译开关走——开关关了就不传翻译。
    # D5: 前奏（还没到第一行）/ 空行时，心跳到了且岛在跑（之前推
    # 过），就推一次只有歌名的空行续期，免得前奏太长岛过期。行哨
    # 兵不动（它是“曾经推过”的标记）；只更新 lastHeadlessPushTime。
    _apply("src/service/index.ts", [
        (
            'let lastHeadlessLyricLine = "";',
            'let lastHeadlessLyricLine = "";\nlet lastHeadlessLyricTime = -1;',
            1,
        ),
        (
            "            const pos = position - (data.offset ?? 0);\n"
            "            if (pos < items[0].time) {\n"
            "                return;\n"
            "            }\n"
            "            let current = items[0];\n"
            "            for (let i = 0; i < items.length; i++) {\n"
            "                if (items[i].time <= pos) {\n"
            "                    current = items[i];\n"
            "                } else {\n"
            "                    break;\n"
            "                }\n"
            "            }\n"
            "            const cur = splitLyricLine(current.lrc ?? \"\", current.translation ?? null);\n"
            "            const line = cur.main;\n"
            "            const now = Date.now();\n"
            "            const lineChanged = !!line && line !== lastHeadlessLyricLine;\n"
            "            const heartbeatDue =\n"
            "                now - lastHeadlessPushTime >= HEADLESS_HEARTBEAT_MS;\n"
            "            if (!line || (!lineChanged && !heartbeatDue)) {\n"
            "                return;\n"
            "            }\n"
            "            lastHeadlessLyricLine = line;\n"
            "            lastHeadlessPushTime = now;\n"
            "            const idx = items.indexOf(current);\n"
            "            const nextItem = items[idx + 1];\n"
            "            const nxt = splitLyricLine(nextItem?.lrc ?? \"\", nextItem?.translation ?? null);\n",
            "            const showTranslation = PersistStatus.get(\"lyric.showTranslation\");\n"
            "            const pos = position - (data.offset ?? 0);\n"
            "            if (pos < items[0].time) {\n"
            "                // 还没到第一行（前奏）：平时不推；但如果岛已经在跑\n"
            "                //（之前推过），心跳到了就推一次只有歌名的空行续期，\n"
            "                // 免得前奏太长岛过期。行哨兵不动（空着表示没推过）。\n"
            "                if (\n"
            "                    lastHeadlessLyricLine &&\n"
            "                    Date.now() - lastHeadlessPushTime >= HEADLESS_HEARTBEAT_MS\n"
            "                ) {\n"
            "                    lastHeadlessPushTime = Date.now();\n"
            "                    startLyricsLiveActivity(\n"
            "                        data.title ?? \"\",\n"
            "                        data.artist ?? \"\",\n"
            "                        \"\",\n"
            "                        \"\",\n"
            "                        \"\",\n"
            "                        \"\",\n"
            "                        Date.now() - position * 1000,\n"
            "                        duration,\n"
            "                    );\n"
            "                }\n"
            "                return;\n"
            "            }\n"
            "            let current = items[0];\n"
            "            for (let i = 0; i < items.length; i++) {\n"
            "                if (items[i].time <= pos) {\n"
            "                    current = items[i];\n"
            "                } else {\n"
            "                    break;\n"
            "                }\n"
            "            }\n"
            "            const cur = splitLyricLine(\n"
            "                current.lrc ?? \"\",\n"
            "                showTranslation ? (current.translation ?? null) : null,\n"
            "            );\n"
            "            const line = cur.main;\n"
            "            const now = Date.now();\n"
            "            // 行变化按时间判，不按文本：重复歌词行（副歌重复、\n"
            "            // “oh oh oh”、连续空行）文本相同但时间不同，之前按\n"
            "            // 文本判就永远不推，岛上的下一行就冻住了。\n"
            "            const lineChanged = current.time !== lastHeadlessLyricTime;\n"
            "            const heartbeatDue =\n"
            "                now - lastHeadlessPushTime >= HEADLESS_HEARTBEAT_MS;\n"
            "            if (!line) {\n"
            "                // 空行（间奏里的空歌词行）：平时不推；心跳到了且岛\n"
            "                // 在跑时推一次歌名+下一行续期。行哨兵不动。\n"
            "                if (heartbeatDue && lastHeadlessLyricLine) {\n"
            "                    lastHeadlessPushTime = now;\n"
            "                    const idx = items.indexOf(current);\n"
            "                    const nextItem = items[idx + 1];\n"
            "                    const nxt = splitLyricLine(\n"
            "                        nextItem?.lrc ?? \"\",\n"
            "                        showTranslation ? (nextItem?.translation ?? null) : null,\n"
            "                    );\n"
            "                    startLyricsLiveActivity(\n"
            "                        data.title ?? \"\",\n"
            "                        data.artist ?? \"\",\n"
            "                        \"\",\n"
            "                        cur.trans,\n"
            "                        nxt.main,\n"
            "                        nxt.trans,\n"
            "                        Date.now() - position * 1000,\n"
            "                        duration,\n"
            "                    );\n"
            "                }\n"
            "                return;\n"
            "            }\n"
            "            if (!lineChanged && !heartbeatDue) {\n"
            "                return;\n"
            "            }\n"
            "            lastHeadlessLyricLine = line;\n"
            "            lastHeadlessLyricTime = current.time;\n"
            "            lastHeadlessPushTime = now;\n"
            "            const idx = items.indexOf(current);\n"
            "            const nextItem = items[idx + 1];\n"
            "            const nxt = splitLyricLine(\n"
            "                nextItem?.lrc ?? \"\",\n"
            "                showTranslation ? (nextItem?.translation ?? null) : null,\n"
            "            );\n",
            1,
        ),
        # 无歌词数据的两处重置（try 内和无 items 分支，文本完全相同）。
        (
            "                if (lastHeadlessLyricLine) {\n"
            "                    lastHeadlessLyricLine = \"\";\n"
            "                    lastHeadlessPushTime = 0;\n"
            "                    endLyricsLiveActivity();\n"
            "                }\n",
            "                if (lastHeadlessLyricLine) {\n"
            "                    lastHeadlessLyricLine = \"\";\n"
            "                    lastHeadlessLyricTime = -1;\n"
            "                    lastHeadlessPushTime = 0;\n"
            "                    endLyricsLiveActivity();\n"
            "                }\n",
            2,
        ),
        # 切歌重置。
        (
            "    RNTrackPlayer.addEventListener(Event.PlaybackActiveTrackChanged, () => {\n"
            "        lastHeadlessLyricLine = \"\";\n"
            "        lastHeadlessPushTime = 0;\n",
            "    RNTrackPlayer.addEventListener(Event.PlaybackActiveTrackChanged, () => {\n"
            "        lastHeadlessLyricLine = \"\";\n"
            "        lastHeadlessLyricTime = -1;\n"
            "        lastHeadlessPushTime = 0;\n",
            1,
        ),
        # 停止 / 暂停重置（两处文本相同）。
        (
            "            lastHeadlessLyricLine = \"\";\n"
            "            endLyricsLiveActivity();\n",
            "            lastHeadlessLyricLine = \"\";\n"
            "            lastHeadlessLyricTime = -1;\n"
            "            endLyricsLiveActivity();\n",
            2,
        ),
        # 队列结束重置。
        (
            "        lastHeadlessLyricLine = \"\";\n"
            "        endLyricsLiveActivity();\n",
            "        lastHeadlessLyricLine = \"\";\n"
            "        lastHeadlessLyricTime = -1;\n"
            "        endLyricsLiveActivity();\n",
            1,
        ),
    ])


# ---------------------------------------------------------------- D2a+D7+D8
def fix_translation_toggle_and_parser():
    # D2a: 翻译开关当时就同步灵动岛，不用等下一行歌词。开关只写
    # 配置，歌词管理器不订阅它；basicSetting.tsx:728 就是同样
    # 的 fire-and-forget 写法。
    _apply("src/pages/musicDetail/components/content/lyric/lyricOperations.tsx", [
        (
            "                    PersistStatus.set(\n"
            "                        \"lyric.showTranslation\",\n"
            "                        !showTranslation,\n"
            "                    );\n"
            "                    scrollToCurrentLrcItem();\n",
            "                    PersistStatus.set(\n"
            "                        \"lyric.showTranslation\",\n"
            "                        !showTranslation,\n"
            "                    );\n"
            "                    // 翻译开关当时就同步灵动岛，不用等下一行歌词\n"
            "                    //（开关只写配置，歌词管理器不订阅它）。\n"
            "                    lyricManager.syncLiveActivity();\n"
            "                    scrollToCurrentLrcItem();\n",
            1,
        ),
    ])
    # D7: 没匹配到翻译时间戳的行 translation 是 ""，直接拼 "\n"
    # 会多出一行空行、把行高撑大。
    _apply("src/pages/musicDetail/components/content/lyric/index.tsx", [
        (
            "                                let text = item.lrc;\n"
            "                                if (showTranslation && hasTranslation) {\n"
            "                                    text += `\\n${item?.translation ?? \"\"}`;\n"
            "                                }\n",
            "                                let text = item.lrc;\n"
            "                                // 没匹配到翻译时间戳的行 translation 是 \"\"，\n"
            "                                // 直接拼 \"\\n\" 会多出一行空行、把行高撑大。\n"
            "                                if (showTranslation && hasTranslation && item.translation) {\n"
            "                                    text += `\\n${item.translation}`;\n"
            "                                }\n",
            1,
        ),
    ])
    # D8: 翻译只有空白字符时解析结果是空数组：下面直接读
    # transLrcItems[0].time 会 throw，整首歌词会被当成“没有歌词”。
    # 空翻译就当没有翻译，直接跳过合并（这是构造函数的最后一条
    # 语句，提前 return 是安全的）。
    _apply("src/utils/lrcParser.ts", [
        (
            "        if (translation) {\n"
            "            this.hasTranslation = true;\n"
            "            const transLrcItems = this.parseLyricImpl(translation).lrcItems;\n",
            "        if (translation) {\n"
            "            const transLrcItems = this.parseLyricImpl(translation).lrcItems;\n"
            "            // 翻译只有空白字符时解析结果是空数组：下面直接读\n"
            "            // transLrcItems[0].time 会 throw，整首歌词会被当成\n"
            "            // “没有歌词”。空翻译就当没有翻译，直接跳过合并。\n"
            "            if (transLrcItems.length === 0) {\n"
            "                return;\n"
            "            }\n"
            "            this.hasTranslation = true;\n",
            1,
        ),
    ])


# ---------------------------------------------------------------- D4
def fix_module_swift_duplicate_activity():
    # 换歌时旧活动是异步结束的，连续两次 start 之间可能短暂出现
    # 两个活动：新活动建好后把除它之外的都收掉，只留一个。
    # （不改成 async：JS 侧把 startActivity 当同步 Bool 用，改
    # async 会让它永远返回真值、失败也测不出来。startActivity 仍
    # 是 8 个参数，不加第 9 个。）
    _apply("ios/MusicFreeWidgets/Module.swift", [
        (
            "                    if activity.attributes.title == title &&\n"
            "                        activity.attributes.artist == artist {\n"
            "                        Task {\n"
            "                            await activity.update(activityContent)\n"
            "                        }\n"
            "                        return true\n"
            "                    }\n",
            "                    if activity.attributes.title == title &&\n"
            "                        activity.attributes.artist == artist {\n"
            "                        Task {\n"
            "                            await activity.update(activityContent)\n"
            "                            // 清掉之前重复 start 漏下的重复活动（只留当前\n"
            "                            // 这一个），否则重复活动一直显示旧行，直到\n"
            "                            // 2 分钟过期才消失。\n"
            "                            for other in Activity<LyricsLiveActivityAttributes>.activities where other.id != activity.id {\n"
            "                                await other.end(nil, dismissalPolicy: .immediate)\n"
            "                            }\n"
            "                        }\n"
            "                        return true\n"
            "                    }\n",
            1,
        ),
        (
            "                do {\n"
            "                    let activity = try Activity.request(\n"
            "                        attributes: attributes, content: activityContent)\n"
            "                    print(\"[LyricsLiveActivity] started \\(activity.id)\")\n"
            "                    return true\n",
            "                do {\n"
            "                    let activity = try Activity.request(\n"
            "                        attributes: attributes, content: activityContent)\n"
            "                    print(\"[LyricsLiveActivity] started \\(activity.id)\")\n"
            "                    // 换歌时旧活动是异步结束的，连续两次 start 之间可\n"
            "                    // 能短暂出现两个活动：把除新活动外的都收掉，只留一个。\n"
            "                    Task {\n"
            "                        for other in Activity<LyricsLiveActivityAttributes>.activities where other.id != activity.id {\n"
            "                            await other.end(nil, dismissalPolicy: .immediate)\n"
            "                        }\n"
            "                    }\n"
            "                    return true\n",
            1,
        ),
    ])


# ---------------------------------------------------------------- D9 (app side)
def fix_smoke_timing_close_deeplink():
    # 冒烟测试第二个面板：TimingClose 不带参数、纯本地（倒计时状
    # 态，不依赖歌单/网络/插件），误报风险最低。走同一个 smoke
    # 深链分支。ios-build.yml 的对应步骤在本地文件里改，不走本
    # 脚本（workflow 文件要走 web UI 上传）。
    _apply("src/entry/bootstrap/bootstrap.ts", [
        (
            "                const name = url.slice(\"com.anonymous.musicfree://smoke/panel/\".length);\n"
            "                if (name === \"PlayList\") {\n"
            "                    showPanel(\"PlayList\");\n"
            "                    console.log(\"[smoke] opened panel PlayList\");\n"
            "                }\n",
            "                const name = url.slice(\"com.anonymous.musicfree://smoke/panel/\".length);\n"
            "                if (name === \"PlayList\") {\n"
            "                    showPanel(\"PlayList\");\n"
            "                    console.log(\"[smoke] opened panel PlayList\");\n"
            "                } else if (name === \"TimingClose\") {\n"
            "                    showPanel(\"TimingClose\");\n"
            "                    console.log(\"[smoke] opened panel TimingClose\");\n"
            "                }\n",
            1,
        ),
    ])


if __name__ == "__main__":
    fix_search_refocus_on_return()
    fix_theme_color_sanitize()
    fix_assets_empty_guard()
    fix_sheet_tags_guard()
    fix_action_button_glass()
    fix_panel_listitem_glass()
    fix_fab_glass()
    fix_edit_sheet_confirm_button()
    fix_timing_close_pills_glass()
    fix_plugin_item_glass()
    fix_search_page_input_glass()
    fix_panel_bottom_insets()
    fix_panel_base_top_overshoot()
    fix_bottom_bars_safe_area()
    fix_lyric_manager()
    fix_headless_lyric_sync()
    fix_translation_toggle_and_parser()
    fix_module_swift_duplicate_activity()
    fix_smoke_timing_close_deeplink()
    print("fix-run69 applied: all edits done")
