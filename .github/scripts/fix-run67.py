#!/usr/bin/env python3
"""fix-run67: panel clip-through (穿模), search flash, Liquid Glass coverage,
plus the standing audit (reported bug + ~9 related).

USER REPORT (2026-11-29 ~07:44 EST, build #66, phone test, 5 screenshots):
  (1) 穿模：底部弹层打开时，迷你播放条 MusicBar 和底栏 BottomTabBar
      在面板下面露出来（被遮罩变暗后仍可见）。
  (2) 点搜索还是会闪一下屏。
  (3) 液态玻璃没做全：很多按钮、滑块、点击项和界面没有玻璃处理。
  (4) 让 agent 自己再扫一遍漏洞，并在手机虚拟机上测黑条/灵动岛/UI。

BUG 1 — 穿模 ROOT CAUSE (two layers, both fixed):
  (a) 几何：panelBase.tsx 用 top = windowHeight - height 定位面板，
      从不设 bottom。实测（逐像素量 5 张截图，390x844pt）：
      面板顶边 đúng 在 windowHeight - height（如 vh(80) 在 169pt），
      但面板底边到不了屏幕底——vh(80) 面板白区只到 ~694pt，
      rpx(520) 的音质/倍速面板只到 ~786pt，默认 vh(60) 只到 ~732pt。
      缺口恒为面板高度的 ~22%，且遮罩同样只盖到 ~700pt（面板上方
      页面被遮罩压到 125 亮度，面板下方是 207、没被遮罩）——
      说明面板子树被布局在一个比窗口矮的父容器里，top 定位算出的
      底边落在父容器之外、被裁掉。只写 top 修不好它。
      Fix：bottom 弹层同时写 top + bottom: 0。Yoga 里 top+bottom
      同时指定会拉伸元素（height 被忽略），面板从既定的顶边一直
      铺到父容器的底边，底边再也不会悬空；父容器就是全窗口时，
      底边正好贴住屏幕底。positionMethod="top" 的 3 个弹层不动。
  (b) 遮挡：就算面板底边贴住了，开关面板的动画过程里 MusicBar
      和 BottomTabBar 仍会透出来。Fix：MusicBar / BottomTabBar
      订阅 panelInfoStore，任何面板打开（panelInfoState.name 非空）
      就返回 null，面板关了再显示。MusicBar 是 memo(..., () => true)，
      但 panelInfoStore.useValue() 是内部 useState 订阅（和现有的
      useCurrentMusic 一个机制），memo 拦不住内部 state 更新，
      所以隐藏会生效。

BUG 2 — 搜索闪屏 ROOT CAUSE (不是 run61 修的那个)：
  run61 给搜索页加了不透明背景 + top inset 保底 59，背景透出的问题
  已经没了。但搜索页 NavBar 的 Input 仍有 autoFocus：页面在
  slide_from_right 转场动画进行中就立刻弹键盘，键盘升起时转场中
  的页面整体跳一下——这就是还剩的那一下闪。
  Fix：Input 改 forwardRef（原来不透传 ref，没法手动聚焦）；
  搜索 NavBar 去掉 autoFocus，用 useFocusEffect +
  InteractionManager.runAfterInteractions 在转场结束后再聚焦，
  另加 600ms 超时兜底（防止 runAfterInteractions 不触发时键盘
  永远不出来）。键盘在页面落定后才滑出，只是一次平滑的键盘动画，
  不再闪。

BUG 3 — 液态玻璃没做全：
  之前只有 MusicBar 胶囊、BottomTabBar、base Button 三处有玻璃。
  按用户点的优先级补上（全部是 absoluteFill 玻璃背景层，着色取
  元素自己的颜色——中性按钮/行取 colors.placeholder，和 run63
  的 Button 规则一致；不改布局、尺寸、颜色）：
  (a) 详情页：PlayControl 整行包一层玻璃条（圆角=高的一半）、
      SeekBar 整行包一层玻璃条；
  (b) 面板：播放列表头部的两个 IconTextButton（循环/清空）玻璃化；
      音质、倍速选择器的每一行玻璃化；歌曲操作面板
      （musicItemOptions）的每一行玻璃化——为此给 ListItem 加了
      可选的 glass 属性（默认 false，只给明确要玻璃的行用）；
  (c) 首页搜索条玻璃化（底色改透明、玻璃层着色 placeholder）；
  (d) 我的页：3 张设置卡片各包一层玻璃卡；设置子页（基础/备份/
      主题/插件订阅/插件项）的 ListItem 行全部加 glass。

AUDIT (同类问题，顺手一起修)：
  (i) 设置页 SafeAreaView 还在用 edges={["bottom"]}——全应用唯一
      一个 iOS 底边（首页/详情/搜索/我的都已是 top 或 []），底部
      会留一条 34pt 的空白条。改成 edges={[]}（和搜索页同一写法；
      顶部仍由 paddingTop: topInset 手动处理，不会重复）。
  (ii) 全树扫过：只有 panelBase 一处用 Dimensions 高度算 top，
      其它页面根容器要么不透明、要么靠根容器的 pageBackground
      （同色，不闪）；SafeAreaView 底边除设置页外已无残留。
  (iii) 缺失 import / 未定义 JSX（run66 那类）由 preflight 第 6 项
      检查覆盖——本次所有新增 <GlassView> 都在同文件 import。
"""
import re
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


def _apply_regex(path, pattern, repl):
    text, crlf = _read(path)
    new_text, n = re.subn(pattern, repl, text)
    if n == 0:
        print(f"FAIL {path}: regex found nothing: {pattern}")
        sys.exit(1)
    _write(path, new_text, crlf)
    print(f"  ok {path} (regex, {n} replacements)")


# ---------------------------------------------------------------- bug 1a
def fix_panelbase_geometry():
    _apply("src/components/panels/base/panelBase.tsx", [(
        """                } : {
                    // 底部弹层直接按窗口高度算 top，让面板底边贴着屏幕
                    // 底边，不依赖父容器的 bottom: 0。父容器若被安全区
                    // 或迷你播放条垫高，bottom: 0 会让面板悬在半空，
                    // 底下露出被遮罩变暗的页面（“列表放到了屏幕中间”、
                    // 横向黑条）。
                    top: positionMethod === "top" ? (Dimensions.get("window").height + safeAreaInsets.top) - height : Dimensions.get("window").height - height,
                    bottom: undefined,
                    height: height,
                },""",
        """                } : {
                    // 底部弹层：top 按窗口高度算（顶边位置不变），再加
                    // bottom: 0——top+bottom 同时指定时 Yoga 会拉伸面板，
                    // 让它的底边贴住父容器的底边。只写 top 的话，父容器
                    // 比窗口矮时面板底边会悬在半空、底下露出被遮罩变暗
                    // 的迷你播放条和底栏（穿模）。positionMethod 为 top
                    // 的弹层不走这条，保持原样。
                    top: positionMethod === "top" ? (Dimensions.get("window").height + safeAreaInsets.top) - height : Dimensions.get("window").height - height,
                    bottom: positionMethod === "top" ? undefined : 0,
                    height: height,
                },""",
        1,
    )])


# ---------------------------------------------------------------- bug 1b
def fix_hide_bars_when_panel_open():
    _apply("src/components/musicBar/index.tsx", [
        (
            'import { showPanel } from "../panels/usePanel";',
            'import { panelInfoStore, showPanel } from "../panels/usePanel";',
            1,
        ),
        (
            """function MusicBar() {
    const musicItem = useCurrentMusic();""",
            """function MusicBar() {
    const musicItem = useCurrentMusic();
    // 面板打开时把迷你播放条藏起来：面板底边若没盖住屏幕底部，
    // 胶囊会在面板下面露出来（穿模）。面板关了再显示。
    const panelInfoState = panelInfoStore.useValue();""",
            1,
        ),
        (
            "            {musicItem && !showKeyboard && (",
            "            {musicItem && !showKeyboard && !panelInfoState.name && (",
            1,
        ),
    ])
    _apply("src/components/bottomTabBar/index.tsx", [
        (
            'import GlassView from "@/components/glassView";',
            'import GlassView from "@/components/glassView";\nimport { panelInfoStore } from "@/components/panels/usePanel";',
            1,
        ),
        (
            """    const insets = useSafeAreaInsets();

    const isHome = route.name === ROUTE_PATH.HOME;""",
            """    const insets = useSafeAreaInsets();
    // 面板打开时把底栏藏起来：面板底边若没盖住屏幕底部，
    // 底栏会在面板下面露出来（穿模）。面板关了再显示。
    const panelInfoState = panelInfoStore.useValue();

    const isHome = route.name === ROUTE_PATH.HOME;""",
            1,
        ),
        (
            """    const tabBarColor =
        colors.tabBar ?? colors.pageBackground ?? "#fafafa";
    return (""",
            """    const tabBarColor =
        colors.tabBar ?? colors.pageBackground ?? "#fafafa";
    if (panelInfoState.name) {
        return null;
    }
    return (""",
            1,
        ),
    ])


# ---------------------------------------------------------------- bug 2
def fix_search_flash():
    _apply("src/components/base/input.tsx", [
        (
            "export default function Input(props: IInputProps) {",
            "const Input = React.forwardRef<TextInput, IInputProps>(function Input(props, ref) {",
            1,
        ),
        (
            """    return (
        <TextInput
            placeholderTextColor={Color(currentColor).alpha(0.7).toString()}""",
            """    return (
        <TextInput
            ref={ref}
            placeholderTextColor={Color(currentColor).alpha(0.7).toString()}""",
            1,
        ),
        (
            """        />
    );
}

const styles = StyleSheet.create({""",
            """        />
    );
});

export default Input;

const styles = StyleSheet.create({""",
            1,
        ),
    ])
    _apply("src/pages/searchPage/components/navBar.tsx", [
        (
            'import React from "react";',
            'import React, { useCallback, useRef } from "react";',
            1,
        ),
        (
            'import { StyleSheet, View } from "react-native";',
            'import { InteractionManager, StyleSheet, TextInput, View } from "react-native";',
            1,
        ),
        (
            'import { addHistory } from "../common/historySearch";',
            'import { useFocusEffect } from "@react-navigation/native";\nimport { addHistory } from "../common/historySearch";',
            1,
        ),
        (
            """    const setSearchResultsState = useSetAtom(searchResultsAtom);
    const { t } = useI18N();""",
            """    const setSearchResultsState = useSetAtom(searchResultsAtom);
    const { t } = useI18N();
    const inputRef = useRef<TextInput>(null);
    const focusedRef = useRef(false);
    // 键盘不要在转场动画进行中弹出来：动画中弹键盘会让整个页面
    // 跳一下（闪屏）。等转场结束再聚焦，键盘随后滑出，页面已定。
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
    );""",
            1,
        ),
        (
            """                <Input
                    autoFocus
                    style={[""",
            """                <Input
                    ref={inputRef}
                    style={[""",
            1,
        ),
    ])


# ---------------------------------------------------------------- bug 3a
def fix_detail_glass():
    _apply("src/pages/musicDetail/components/bottom/playControl.tsx", [
        (
            'import Icon from "@/components/base/icon.tsx";',
            'import Icon from "@/components/base/icon.tsx";\nimport GlassView from "@/components/glassView";',
            1,
        ),
        (
            """                ]}>
                <Icon
                    color={colors.text}
                    name={repeatModeConst[repeatMode].icon}""",
            """                ]}>
                <GlassView
                    style={StyleSheet.absoluteFill}
                    tint={colors.placeholder}
                    fallbackColor={colors.placeholder}
                    cornerRadius={rpx(50)}
                />
                <Icon
                    color={colors.text}
                    name={repeatModeConst[repeatMode].icon}""",
            1,
        ),
        (
            """    wrapper: {
        width: "100%",
        marginTop: rpx(36),
        height: rpx(100),
        flexDirection: "row",
        justifyContent: "space-around",
        alignItems: "center",
    },""",
            """    wrapper: {
        width: "100%",
        marginTop: rpx(36),
        height: rpx(100),
        flexDirection: "row",
        justifyContent: "space-around",
        alignItems: "center",
        // 液态玻璃条：底色透明、玻璃层做背景（着色=它自己的中性色）。
        backgroundColor: "transparent",
        borderRadius: rpx(50),
    },""",
            1,
        ),
    ])
    _apply("src/pages/musicDetail/components/bottom/seekBar.tsx", [
        (
            'import useColors from "@/hooks/useColors";',
            'import useColors from "@/hooks/useColors";\nimport GlassView from "@/components/glassView";',
            1,
        ),
        (
            """    return (
        <View style={style.wrapper}>
            <TimeLabel time={tmpProgress ?? progress.position} />""",
            """    return (
        <View style={style.wrapper}>
            <GlassView
                style={StyleSheet.absoluteFill}
                tint={colors.placeholder}
                fallbackColor={colors.placeholder}
                cornerRadius={rpx(20)}
            />
            <TimeLabel time={tmpProgress ?? progress.position} />""",
            1,
        ),
        (
            """    wrapper: {
        width: "100%",
        height: rpx(40),
        justifyContent: "center",
        alignItems: "center",
        flexDirection: "row",
    },""",
            """    wrapper: {
        width: "100%",
        height: rpx(40),
        justifyContent: "center",
        alignItems: "center",
        flexDirection: "row",
        // 液态玻璃条：底色透明、玻璃层做背景（着色=它自己的中性色）。
        backgroundColor: "transparent",
        borderRadius: rpx(20),
    },""",
            1,
        ),
    ])


# ---------------------------------------------------------------- bug 3b/c
def fix_panel_and_home_glass():
    # 首页搜索条
    _apply("src/pages/home/components/navBar.tsx", [
        (
            'import Icon from "@/components/base/icon.tsx";',
            'import Icon from "@/components/base/icon.tsx";\nimport GlassView from "@/components/glassView";',
            1,
        ),
        (
            """                style={[
                    styles.searchBar,
                    {
                        backgroundColor: colors.placeholder,
                    },
                ]}""",
            """                style={[
                    styles.searchBar,
                    {
                        // 底色改透明，玻璃层做背景（着色=它自己的颜色）。
                        backgroundColor: "transparent",
                    },
                ]}""",
            1,
        ),
        (
            """                onPress={() => {
                    navigation.navigate(ROUTE_PATH.SEARCH_PAGE);
                }}>
                <Icon""",
            """                onPress={() => {
                    navigation.navigate(ROUTE_PATH.SEARCH_PAGE);
                }}>
                <GlassView
                    style={StyleSheet.absoluteFill}
                    tint={colors.placeholder}
                    fallbackColor={colors.placeholder}
                    cornerRadius={rpx(36)}
                />
                <Icon""",
            1,
        ),
    ])
    # 播放列表头部的两个按钮（IconTextButton，插件页的按钮也顺带有了）
    _apply("src/components/base/iconTextButton.tsx", [
        (
            'import Icon, { IIconName } from "@/components/base/icon.tsx";',
            'import Icon, { IIconName } from "@/components/base/icon.tsx";\nimport GlassView from "@/components/glassView";',
            1,
        ),
        (
            """        <TouchableOpacity
            activeOpacity={0.7}
            style={[style.container, containerStyle]}
            onPress={onPress}>
            <Icon name={icon} size={iconSizeConst.light} color={colors.text} />""",
            """        <TouchableOpacity
            activeOpacity={0.7}
            style={[style.container, containerStyle]}
            onPress={onPress}>
            <GlassView
                style={StyleSheet.absoluteFill}
                tint={colors.placeholder}
                fallbackColor={colors.placeholder}
                cornerRadius={rpx(16)}
            />
            <Icon name={icon} size={iconSizeConst.light} color={colors.text} />""",
            1,
        ),
        (
            """    container: {
        flexDirection: "row",
        alignItems: "center",
        paddingHorizontal: rpx(16),
        paddingVertical: rpx(8),
    },""",
            """    container: {
        flexDirection: "row",
        alignItems: "center",
        paddingHorizontal: rpx(16),
        paddingVertical: rpx(8),
        // 液态玻璃按钮：底色透明、玻璃层做背景（着色=它自己的中性色）。
        backgroundColor: "transparent",
        borderRadius: rpx(16),
    },""",
            1,
        ),
    ])
    # 音质选择器行
    _apply("src/components/panels/types/musicQuality.tsx", [
        (
            'import ThemeText from "@/components/base/themeText";',
            'import ThemeText from "@/components/base/themeText";\nimport GlassView from "@/components/glassView";\nimport useColors from "@/hooks/useColors";',
            1,
        ),
        (
            """export default function MusicQuality(props: IMusicQualityProps) {
    const safeAreaInsets = useSafeAreaInsets();
    const i18n = useI18N();""",
            """export default function MusicQuality(props: IMusicQualityProps) {
    const safeAreaInsets = useSafeAreaInsets();
    const colors = useColors();
    const i18n = useI18N();""",
            1,
        ),
        (
            """                                    <Pressable
                                        key={`btn-${key}`}
                                        style={style.item}
                                        onPress={() => {
                                            onQualityPress(key, musicItem);
                                            hidePanel();
                                        }}>
                                        <ThemeText>""",
            """                                    <Pressable
                                        key={`btn-${key}`}
                                        style={style.item}
                                        onPress={() => {
                                            onQualityPress(key, musicItem);
                                            hidePanel();
                                        }}>
                                        <GlassView
                                            style={StyleSheet.absoluteFill}
                                            tint={colors.placeholder}
                                            fallbackColor={colors.placeholder}
                                            cornerRadius={rpx(16)}
                                        />
                                        <ThemeText>""",
            1,
        ),
        (
            """    item: {
        height: rpx(96),
        justifyContent: "center",
    },""",
            """    item: {
        height: rpx(96),
        justifyContent: "center",
        // 液态玻璃行：底色透明、玻璃层做背景（着色=它自己的中性色）。
        backgroundColor: "transparent",
        borderRadius: rpx(16),
    },""",
            1,
        ),
    ])
    # 倍速选择器行
    _apply("src/components/panels/types/playRate.tsx", [
        (
            'import ThemeText from "@/components/base/themeText";',
            'import ThemeText from "@/components/base/themeText";\nimport GlassView from "@/components/glassView";\nimport useColors from "@/hooks/useColors";',
            1,
        ),
        (
            """export default function PlayRate(props: IPlayRateProps) {
    const { onRatePress } = props ?? {};
    const i18n = useI18N();""",
            """export default function PlayRate(props: IPlayRateProps) {
    const { onRatePress } = props ?? {};
    const colors = useColors();
    const i18n = useI18N();""",
            1,
        ),
        (
            """                                    <Pressable
                                        key={`btn-${key}`}
                                        style={style.item}
                                        onPress={() => {
                                            onRatePress(key);
                                            hidePanel();
                                        }}>
                                        <ThemeText>{key / 100}x</ThemeText>""",
            """                                    <Pressable
                                        key={`btn-${key}`}
                                        style={style.item}
                                        onPress={() => {
                                            onRatePress(key);
                                            hidePanel();
                                        }}>
                                        <GlassView
                                            style={StyleSheet.absoluteFill}
                                            tint={colors.placeholder}
                                            fallbackColor={colors.placeholder}
                                            cornerRadius={rpx(16)}
                                        />
                                        <ThemeText>{key / 100}x</ThemeText>""",
            1,
        ),
        (
            """    item: {
        height: rpx(96),
        justifyContent: "center",
    },""",
            """    item: {
        height: rpx(96),
        justifyContent: "center",
        // 液态玻璃行：底色透明、玻璃层做背景（着色=它自己的中性色）。
        backgroundColor: "transparent",
        borderRadius: rpx(16),
    },""",
            1,
        ),
    ])


# ---------------------------------------------------------------- bug 3b/d
def fix_listitem_glass_prop():
    # ListItem 加可选 glass 属性（默认 false，不动现有行）
    _apply("src/components/base/listItem.tsx", [
        (
            'import Icon, { IIconName } from "@/components/base/icon.tsx";',
            'import Icon, { IIconName } from "@/components/base/icon.tsx";\nimport GlassView from "@/components/glassView";',
            1,
        ),
        (
            """    onPress?: () => void;
    onLongPress?: () => void;
}""",
            """    onPress?: () => void;
    onLongPress?: () => void;
    // 行背景改液态玻璃（默认 false，只给明确要玻璃的行用）
    glass?: boolean;
}""",
            1,
        ),
        (
            """        children,
        onPress,
        onLongPress,
    } = props;""",
            """        children,
        onPress,
        onLongPress,
        glass,
    } = props;""",
            1,
        ),
        (
            """            <View style={[styles.container, defaultStyle, style]}>
                {children}
            </View>""",
            """            <View style={[styles.container, defaultStyle, style]}>
                {glass ? (
                    <GlassView
                        style={StyleSheet.absoluteFill}
                        tint={colors.placeholder}
                        fallbackColor={colors.placeholder}
                        cornerRadius={0}
                    />
                ) : null}
                {children}
            </View>""",
            1,
        ),
    ])
    # 歌曲操作面板的行
    _apply("src/components/panels/types/musicItemOptions.tsx", [(
        """                                    <ListItem
                                        withHorizontalPadding
                                        heightType="small"
                                        onPress={item.onPress}>""",
        """                                    <ListItem
                                        glass
                                        withHorizontalPadding
                                        heightType="small"
                                        onPress={item.onPress}>""",
        1,
    )])
    # 设置子页的行（基础/备份/主题/插件订阅/插件项）
    for path in [
        "src/pages/setting/settingTypes/basicSetting.tsx",
        "src/pages/setting/settingTypes/backupSetting.tsx",
        "src/pages/setting/settingTypes/themeSetting/mode.tsx",
        "src/pages/setting/settingTypes/pluginSetting/views/pluginSubscribe.tsx",
        "src/pages/setting/settingTypes/pluginSetting/components/pluginItem.tsx",
    ]:
        # 只加到真正的 <ListItem 行上：不碰 <ListItemHeader、<ListItem.xxx，
        # 不重复加（已带 glass 的跳过）。
        _apply_regex(path, r"<ListItem(?=[\s>])(?!\s+glass\b)", "<ListItem glass")


# ---------------------------------------------------------------- bug 3d
def fix_mine_cards_glass():
    _apply("src/pages/mine/index.tsx", [
        (
            'import Divider from "@/components/base/divider";',
            'import Divider from "@/components/base/divider";\nimport GlassView from "@/components/glassView";',
            1,
        ),
        (
            """                <View style={style.card}>
                    <ListItem withHorizontalPadding heightType="smallest">
                        <ListItem.ListItemText
                            fontSize="subTitle"
                            fontWeight="bold">
                            {t("common.setting")}""",
            """                <View style={style.card}>
                    <GlassView
                        style={StyleSheet.absoluteFill}
                        tint={colors.placeholder}
                        fallbackColor={colors.placeholder}
                        cornerRadius={rpx(24)}
                    />
                    <ListItem withHorizontalPadding heightType="smallest">
                        <ListItem.ListItemText
                            fontSize="subTitle"
                            fontWeight="bold">
                            {t("common.setting")}""",
            1,
        ),
        (
            """                <View style={style.card}>
                    <ListItem withHorizontalPadding heightType="smallest">
                        <ListItem.ListItemText
                            fontSize="subTitle"
                            fontWeight="bold">
                            {t("common.other")}""",
            """                <View style={style.card}>
                    <GlassView
                        style={StyleSheet.absoluteFill}
                        tint={colors.placeholder}
                        fallbackColor={colors.placeholder}
                        cornerRadius={rpx(24)}
                    />
                    <ListItem withHorizontalPadding heightType="smallest">
                        <ListItem.ListItemText
                            fontSize="subTitle"
                            fontWeight="bold">
                            {t("common.other")}""",
            1,
        ),
        (
            """                <View style={style.card}>
                    <ListItem withHorizontalPadding heightType="smallest">
                        <ListItem.ListItemText
                            fontSize="subTitle"
                            fontWeight="bold">
                            {t("common.software")}""",
            """                <View style={style.card}>
                    <GlassView
                        style={StyleSheet.absoluteFill}
                        tint={colors.placeholder}
                        fallbackColor={colors.placeholder}
                        cornerRadius={rpx(24)}
                    />
                    <ListItem withHorizontalPadding heightType="smallest">
                        <ListItem.ListItemText
                            fontSize="subTitle"
                            fontWeight="bold">
                            {t("common.software")}""",
            1,
        ),
        (
            """    card: {
        marginBottom: rpx(24),
    },""",
            """    card: {
        marginBottom: rpx(24),
        // 液态玻璃卡：底色透明、玻璃层做背景（着色=它自己的中性色）。
        backgroundColor: "transparent",
        borderRadius: rpx(24),
    },""",
            1,
        ),
    ])


# ---------------------------------------------------------------- audit
def fix_setting_bottom_edge():
    # 设置页是全应用唯一一个 iOS 底边：底部留 34pt 空白条。
    # 改成 edges={[]}（和搜索页同一写法；顶部仍由 paddingTop: topInset 处理）。
    _apply("src/pages/setting/index.tsx", [(
        '<SafeAreaView edges={["bottom"]} style={[style.wrapper, { backgroundColor: colors?.pageBackground ?? "#fafafa", paddingTop: topInset }]}>',
        '<SafeAreaView edges={[]} style={[style.wrapper, { backgroundColor: colors?.pageBackground ?? "#fafafa", paddingTop: topInset }]}>',
        1,
    )])


if __name__ == "__main__":
    fix_panelbase_geometry()
    fix_hide_bars_when_panel_open()
    fix_search_flash()
    fix_detail_glass()
    fix_panel_and_home_glass()
    fix_listitem_glass_prop()
    fix_mine_cards_glass()
    fix_setting_bottom_edge()
    print("fix-run67 applied: all edits done")
