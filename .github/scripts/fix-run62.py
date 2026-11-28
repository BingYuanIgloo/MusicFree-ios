#!/usr/bin/env python3
"""fix-run62: navigation redesign (drawer -> bottom tab bar) + draggable panels.

User direction (2026-11-28): the side drawer (top-left button -> settings /
plugin install) becomes a BOTTOM TAB BAR; the settings/plugin interface
becomes a FULL-SCREEN page (not a drawer). And wherever something can be
pulled, it must be pullable (bottom sheets / comments drag to dismiss).

Changes:
  A. Bottom tab bar (new): src/components/bottomTabBar/index.tsx
     - Two tabs: 首页 (Home) and 我的 (Mine). Custom bar (no new dep;
       @react-navigation/bottom-tabs is NOT installed, so no yarn.lock
       change). Active tab uses theme primary; inactive uses textSecondary.
     - Uses the stack router's navigate (goes to the existing screen if
       already in the stack, so tapping a tab does not push duplicates).
  B. Mine page (new, full-screen): src/pages/mine/index.tsx
     - The drawer content rendered as a full-screen page: app name header
       + settings list (basic / plugin / theme / backup / language /
       schedule-close / about) + MusicBar + BottomTabBar.
     - Tapping an item navigates to the Setting page with the type, exactly
       like the drawer did. The drawer file is left in place (unused).
  C. Router: add MINE route ("mine") to ROUTE_PATH, RouterParams, routes.
  D. Home: remove the DrawerNavigator wrapper (default export is now Home
     itself) and render BottomTabBar below the MusicBar capsule.
  E. Home NavBar: remove the top-left hamburger (openDrawer) button; the
     search bar stays. The drawer is gone, so there is nothing to open.
  F. Panels draggable: panelBase gets a grabber handle + Pan gesture
     (react-native-gesture-handler, already installed and rooted at entry).
     Drag the handle down to dismiss (past 120pt or fast flick); otherwise
     it springs back. Only for bottom panels (positionMethod "bottom").
     The comments panel (MusicComment) uses panelBase, so it becomes
     draggable too. Dismiss goes through the same snapPoint->0 path as
     tapping the mask, so hide callbacks / unmount still run.

Audit (same-type): checked all other SafeAreaView edges= uses and all
other openDrawer call sites. The drawer was only opened from the Home
NavBar hamburger; the Setting page also uses edges=["bottom"] (a bottom
strip) — left alone here because Setting is a detail page, not a tab;
it can be aligned in a later pass if the user wants it.
"""

import sys

NEW_FILES = {
    "src/components/bottomTabBar/index.tsx": '''import { ROUTE_PATH, useNavigate } from "@/core/router";
import { useRoute } from "@react-navigation/native";
import React from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import rpx from "@/utils/rpx";
import useColors from "@/hooks/useColors";
import Icon from "@/components/base/icon";
import ThemeText from "@/components/base/themeText";

/**
 * 底栏（替代原来的左侧抽屉）。
 * 两个主界面：首页（音乐）和我的（设置/插件，全屏页）。
 * 用 stack 的 navigate 切界面：目标已在栈里就回到它，不会重复压栈。
 * 不引入 @react-navigation/bottom-tabs（没装，避免改 yarn.lock）。
 */
export default function BottomTabBar() {
    const navigate = useNavigate();
    const route = useRoute();
    const colors = useColors();
    const insets = useSafeAreaInsets();

    const isHome = route.name === ROUTE_PATH.HOME;
    const isMine = route.name === ROUTE_PATH.MINE;

    return (
        <View
            style={[
                style.bar,
                {
                    backgroundColor:
                        colors.tabBar ?? colors.pageBackground ?? "#fafafa",
                    paddingBottom: insets.bottom,
                    borderTopColor: colors.divider,
                },
            ]}>
            <Pressable
                style={style.tab}
                onPress={() => {
                    if (!isHome) {
                        navigate(ROUTE_PATH.HOME);
                    }
                }}>
                <Icon
                    name="home-outline"
                    size={rpx(48)}
                    color={isHome ? colors.primary : colors.textSecondary}
                />
                <ThemeText
                    fontSize="subTitle"
                    color={isHome ? colors.primary : colors.textSecondary}>
                    首页
                </ThemeText>
            </Pressable>
            <Pressable
                style={style.tab}
                onPress={() => {
                    if (!isMine) {
                        navigate(ROUTE_PATH.MINE);
                    }
                }}>
                <Icon
                    name="user"
                    size={rpx(48)}
                    color={isMine ? colors.primary : colors.textSecondary}
                />
                <ThemeText
                    fontSize="subTitle"
                    color={isMine ? colors.primary : colors.textSecondary}>
                    我的
                </ThemeText>
            </Pressable>
        </View>
    );
}

const style = StyleSheet.create({
    bar: {
        flexDirection: "row",
        width: "100%",
        borderTopWidth: 1,
    },
    tab: {
        flex: 1,
        alignItems: "center",
        justifyContent: "center",
        paddingTop: rpx(10),
        paddingBottom: rpx(8),
    },
});
''',
    "src/pages/mine/index.tsx": '''import Divider from "@/components/base/divider";
import ListItem from "@/components/base/listItem";
import ThemeText from "@/components/base/themeText";
import BottomTabBar from "@/components/bottomTabBar";
import MusicBar from "@/components/musicBar";
import StatusBar from "@/components/base/statusBar";
import { showDialog } from "@/components/dialogs/useDialog";
import { showPanel } from "@/components/panels/usePanel";
import { useI18N } from "@/core/i18n";
import { ROUTE_PATH, useNavigate } from "@/core/router";
import { checkUpdateAndShowResult } from "@/hooks/useCheckUpdate.ts";
import useColors from "@/hooks/useColors";
import useStableTopInset from "@/hooks/useStableTopInset";
import rpx from "@/utils/rpx";
import { useScheduleCloseCountDown } from "@/utils/scheduleClose";
import timeformat from "@/utils/timeformat";
import React, { memo } from "react";
import { Platform, ScrollView, StyleSheet, View } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { default as DeviceInfo, default as deviceInfoModule } from "react-native-device-info";

/**
 * “我的”全屏页：原来左侧抽屉里的内容，改成底栏切换的全屏界面。
 * 列表项与抽屉一致，点进去仍是 Setting 全屏页（按 type 区分）。
 */
export default function Mine() {
    const navigate = useNavigate();
    const { t, getSupportedLanguages, getLanguage, setLanguage } = useI18N();
    const colors = useColors();
    const topInset = useStableTopInset();

    function navigateToSetting(settingType: string) {
        navigate(ROUTE_PATH.SETTING, {
            type: settingType,
        });
    }

    return (
        <SafeAreaView
            edges={["top"]}
            style={[
                style.wrapper,
                {
                    backgroundColor: colors?.pageBackground ?? "#fafafa",
                    paddingTop: topInset,
                },
            ]}>
            <StatusBar />
            <ScrollView style={style.scroll}>
                <View style={style.header}>
                    <ThemeText fontSize="appbar" fontWeight="bold">
                        {DeviceInfo.getApplicationName()}
                    </ThemeText>
                </View>
                <View style={style.card}>
                    <ListItem withHorizontalPadding heightType="smallest">
                        <ListItem.ListItemText
                            fontSize="subTitle"
                            fontWeight="bold">
                            {t("common.setting")}
                        </ListItem.ListItemText>
                    </ListItem>
                    <ListItem
                        withHorizontalPadding
                        onPress={() => navigateToSetting("basic")}>
                        <ListItem.ListItemIcon
                            icon="cog-8-tooth"
                            width={rpx(48)}
                        />
                        <ListItem.Content
                            title={t("sidebar.basicSettings")}
                        />
                    </ListItem>
                    <ListItem
                        withHorizontalPadding
                        onPress={() => navigateToSetting("plugin")}>
                        <ListItem.ListItemIcon
                            icon="javascript"
                            width={rpx(48)}
                        />
                        <ListItem.Content
                            title={t("sidebar.pluginManagement")}
                        />
                    </ListItem>
                    <ListItem
                        withHorizontalPadding
                        onPress={() => navigateToSetting("theme")}>
                        <ListItem.ListItemIcon
                            icon="t-shirt-outline"
                            width={rpx(48)}
                        />
                        <ListItem.Content
                            title={t("sidebar.themeSettings")}
                        />
                    </ListItem>
                </View>
                <View style={style.card}>
                    <ListItem withHorizontalPadding heightType="smallest">
                        <ListItem.ListItemText
                            fontSize="subTitle"
                            fontWeight="bold">
                            {t("common.other")}
                        </ListItem.ListItemText>
                    </ListItem>
                    <CountDownItem />
                    <ListItem
                        withHorizontalPadding
                        onPress={() => navigateToSetting("backup")}>
                        <ListItem.ListItemIcon
                            icon="circle-stack"
                            width={rpx(48)}
                        />
                        <ListItem.Content
                            title={t("sidebar.backupAndResume")}
                        />
                    </ListItem>
                    {Platform.OS === "android" ? (
                        <ListItem
                            withHorizontalPadding
                            onPress={() => {
                                navigate(ROUTE_PATH.PERMISSIONS);
                            }}>
                            <ListItem.ListItemIcon
                                icon="shield-keyhole-outline"
                                width={rpx(48)}
                            />
                            <ListItem.Content
                                title={t("sidebar.permissionManagement")}
                            />
                        </ListItem>
                    ) : null}
                    <ListItem
                        withHorizontalPadding
                        onPress={() => {
                            showDialog("RadioDialog", {
                                content: getSupportedLanguages().map(
                                    item => ({
                                        title: item.name,
                                        value: item.locale,
                                        label: item.name,
                                    }),
                                ),
                                title: t("sidebar.languageSettings"),
                                onOk(value) {
                                    setLanguage(value as string);
                                },
                                defaultSelected: getLanguage().locale,
                            });
                        }}>
                        <ListItem.ListItemIcon
                            icon="language"
                            width={rpx(48)}
                        />
                        <ListItem.Content
                            title={t("sidebar.languageSettings")}
                        />
                        <ListItem.ListItemText
                            fontSize="subTitle"
                            position="right">
                            {getLanguage().name}
                        </ListItem.ListItemText>
                    </ListItem>
                </View>
                <View style={style.card}>
                    <ListItem withHorizontalPadding heightType="smallest">
                        <ListItem.ListItemText
                            fontSize="subTitle"
                            fontWeight="bold">
                            {t("common.software")}
                        </ListItem.ListItemText>
                    </ListItem>
                    {Platform.OS !== "ios" ? (
                        <ListItem
                            withHorizontalPadding
                            onPress={() => {
                                checkUpdateAndShowResult(true);
                            }}>
                            <ListItem.ListItemIcon
                                icon="arrow-path"
                                width={rpx(48)}
                            />
                            <ListItem.Content
                                title={t("sidebar.checkUpdate")}
                            />
                            <ListItem.ListItemText
                                position="right"
                                fontSize="subTitle">
                                {`${t("sidebar.currentVersion")}${deviceInfoModule.getVersion()}`}
                            </ListItem.ListItemText>
                        </ListItem>
                    ) : null}
                    <ListItem
                        withHorizontalPadding
                        onPress={() => navigateToSetting("about")}>
                        <ListItem.ListItemIcon
                            icon="information-circle"
                            width={rpx(48)}
                        />
                        <ListItem.Content
                            title={`${t("common.about")} ${deviceInfoModule.getApplicationName()}`}
                        />
                    </ListItem>
                </View>
                <Divider />
            </ScrollView>
            <MusicBar />
            <BottomTabBar />
        </SafeAreaView>
    );
}

function _CountDownItem() {
    const countDown = useScheduleCloseCountDown();
    const { t } = useI18N();

    return (
        <ListItem
            withHorizontalPadding
            onPress={() => {
                showPanel("TimingClose");
            }}>
            <ListItem.ListItemIcon icon="alarm-outline" width={rpx(48)} />
            <ListItem.Content title={t("sidebar.scheduleClose")} />
            <ListItem.ListItemText position="right" fontSize="subTitle">
                {countDown ? timeformat(countDown) : ""}
            </ListItem.ListItemText>
        </ListItem>
    );
}

const CountDownItem = memo(_CountDownItem, () => true);

const style = StyleSheet.create({
    wrapper: {
        width: "100%",
        flex: 1,
    },
    scroll: {
        flex: 1,
    },
    header: {
        height: rpx(120),
        width: "100%",
        flexDirection: "row",
        justifyContent: "space-between",
        alignItems: "center",
        marginLeft: rpx(24),
    },
    card: {
        marginBottom: rpx(24),
    },
});
''',
}

REPLACEMENTS = [
    # ---- C1. Router: add MINE to ROUTE_PATH ----
    (
        "src/core/router/index.ts",
        "    /** 主页 */\n"
        "    HOME: \"home\",\n",
        "    /** 主页 */\n"
        "    HOME: \"home\",\n"
        "    /** 我的（设置/插件，全屏页，底栏切换） */\n"
        "    MINE: \"mine\",\n",
    ),
    # ---- C2. Router: add mine to RouterParams ----
    (
        "src/core/router/index.ts",
        "interface RouterParams extends RouterParamsBase {\n"
        "    home: undefined;\n",
        "interface RouterParams extends RouterParamsBase {\n"
        "    home: undefined;\n"
        "    mine: undefined;\n",
    ),
    # ---- C3. routes.tsx: import Mine + add route ----
    (
        "src/core/router/routes.tsx",
        "import Home from \"@/pages/home\";\n",
        "import Home from \"@/pages/home\";\n"
        "import Mine from \"@/pages/mine\";\n",
    ),
    (
        "src/core/router/routes.tsx",
        "    {\n"
        "        path: ROUTE_PATH.HOME,\n"
        "        component: Home,\n"
        "    },\n",
        "    {\n"
        "        path: ROUTE_PATH.HOME,\n"
        "        component: Home,\n"
        "    },\n"
        "    {\n"
        "        path: ROUTE_PATH.MINE,\n"
        "        component: Mine,\n"
        "    },\n",
    ),
    # ---- D1. Home: drop drawer imports, add BottomTabBar ----
    (
        "src/pages/home/index.tsx",
        "import NavBar from \"./components/navBar\";\n"
        "import MusicBar from \"@/components/musicBar\";\n"
        "import { createDrawerNavigator } from \"@react-navigation/drawer\";\n"
        "import HomeDrawer from \"./components/drawer\";\n",
        "import NavBar from \"./components/navBar\";\n"
        "import MusicBar from \"@/components/musicBar\";\n"
        "import BottomTabBar from \"@/components/bottomTabBar\";\n",
    ),
    # ---- D2. Home: render BottomTabBar below MusicBar ----
    (
        "src/pages/home/index.tsx",
        "            </HorizontalSafeAreaView>\n"
        "            <MusicBar />\n"
        "        </SafeAreaView>",
        "            </HorizontalSafeAreaView>\n"
        "            <MusicBar />\n"
        "            <BottomTabBar />\n"
        "        </SafeAreaView>",
    ),
    # ---- D3. Home: remove the DrawerNavigator wrapper, export Home ----
    (
        "src/pages/home/index.tsx",
        "const LeftDrawer = createDrawerNavigator();\n"
        "export default function App() {\n"
        "    return (\n"
        "        <LeftDrawer.Navigator\n"
        "            screenOptions={{\n"
        "                headerShown: false,\n"
        "                drawerStyle: {\n"
        "                    width: \"80%\",\n"
        "                },\n"
        "            }}\n"
        "            initialRouteName=\"HOME-MAIN\"\n"
        "            drawerContent={props => <HomeDrawer {...props} />}>\n"
        "            <LeftDrawer.Screen name=\"HOME-MAIN\" component={Home} />\n"
        "        </LeftDrawer.Navigator>\n"
        "    );\n"
        "}\n",
        "// 抽屉已移除：主界面改由底栏切换（首页 / 我的）。\n"
        "export default Home;\n",
    ),
    # ---- E. NavBar: remove the hamburger / openDrawer button ----
    (
        "src/pages/home/components/navBar.tsx",
        "import IconButton from \"@/components/base/iconButton\";\n",
        "",
    ),
    (
        "src/pages/home/components/navBar.tsx",
        "        <View style={styles.appbar}>\n"
        "            <IconButton\n"
        "                accessibilityLabel={t(\"home.openSidebar.a11y\")}\n"
        "                name=\"bars-3\"\n"
        "                style={styles.menu}\n"
        "                color={colors.text}\n"
        "                onPress={() => {\n"
        "                    navigation?.openDrawer();\n"
        "                }}\n"
        "            />\n"
        "\n",
        "        <View style={styles.appbar}>\n"
        "            {/* 左上角抽屉按钮已移除：导航改由底栏切换。 */}\n",
    ),
    # ---- F1. panelBase: import Gesture ----
    (
        "src/components/panels/base/panelBase.tsx",
        "import { useSafeAreaInsets } from \"react-native-safe-area-context\";\n"
        "import { panelInfoStore } from \"../usePanel\";",
        "import { useSafeAreaInsets } from \"react-native-safe-area-context\";\n"
        "import { Gesture, GestureDetector } from \"react-native-gesture-handler\";\n"
        "import { panelInfoStore } from \"../usePanel\";",
    ),
    # ---- F2. panelBase: drag shared value + gesture ----
    (
        "src/components/panels/base/panelBase.tsx",
        "    const snapPoint = useSharedValue(0);\n",
        "    const snapPoint = useSharedValue(0);\n"
        "    // 下拉手势的位移（只允许往下拉，正值）。\n"
        "    const dragY = useSharedValue(0);\n"
        "    // 底部弹层可拉：拉住顶部把手往下拉，拉够远或甩得够快就关闭，\n"
        "    // 否则弹回。关闭走 snapPoint->0 的老路径，遮罩点按、返回键\n"
        "    // 的关闭回调和卸载逻辑都不变。\n"
        "    const dragGesture = Gesture.Pan()\n"
        "        .onUpdate(e => {\n"
        "            dragY.value = Math.max(0, e.translationY);\n"
        "        })\n"
        "        .onEnd(e => {\n"
        "            if (dragY.value > 120 || e.velocityY > 800) {\n"
        "                dragY.value = 0;\n"
        "                snapPoint.value = withTiming(0, timingConfig);\n"
        "            } else {\n"
        "                dragY.value = withTiming(0, { duration: 200 });\n"
        "            }\n"
        "        });\n",
    ),
    # ---- F3. panelBase: panel translate includes drag offset ----
    (
        "src/components/panels/base/panelBase.tsx",
        "    const panelAnimated = useAnimatedStyle(() => {\n"
        "        return {\n"
        "            transform: [\n"
        "                orientation === \"vertical\"\n"
        "                    ? {\n"
        "                        translateY: (1 - snapPoint.value) * useAnimatedBase,\n"
        "                    }\n"
        "                    : {\n"
        "                        translateX: (1 - snapPoint.value) * useAnimatedBase,\n"
        "                    },\n"
        "            ],\n"
        "        };\n"
        "    }, [orientation]);",
        "    const panelAnimated = useAnimatedStyle(() => {\n"
        "        return {\n"
        "            transform: [\n"
        "                orientation === \"vertical\"\n"
        "                    ? {\n"
        "                        translateY:\n"
        "                            (1 - snapPoint.value) * useAnimatedBase +\n"
        "                            dragY.value,\n"
        "                    }\n"
        "                    : {\n"
        "                        translateX: (1 - snapPoint.value) * useAnimatedBase,\n"
        "                    },\n"
        "            ],\n"
        "        };\n"
        "    }, [orientation]);",
    ),
    # ---- F4. panelBase: grabber handle at the top of bottom panels ----
    (
        "src/components/panels/base/panelBase.tsx",
        "                panelAnimated,\n"
        "            ]}>\n"
        "            {renderBody(loading)}\n"
        "        </Animated.View>",
        "                panelAnimated,\n"
        "            ]}>\n"
        "            {positionMethod !== \"top\" ? (\n"
        "                <GestureDetector gesture={dragGesture}>\n"
        "                    <View style={style.handle}>\n"
        "                        <View\n"
        "                            style={[\n"
        "                                style.handleBar,\n"
        "                                { backgroundColor: colors.divider },\n"
        "                            ]}\n"
        "                        />\n"
        "                    </View>\n"
        "                </GestureDetector>\n"
        "            ) : null}\n"
        "            {renderBody(loading)}\n"
        "        </Animated.View>",
    ),
    # ---- F5. panelBase: handle styles ----
    (
        "src/components/panels/base/panelBase.tsx",
        "    wrapper: {\n"
        "        position: \"absolute\",\n"
        "        width: rpx(750),\n"
        "        right: 0,\n"
        "        borderTopLeftRadius: rpx(28),\n"
        "        borderTopRightRadius: rpx(28),\n"
        "        zIndex: 15010,\n"
        "    },",
        "    wrapper: {\n"
        "        position: \"absolute\",\n"
        "        width: rpx(750),\n"
        "        right: 0,\n"
        "        borderTopLeftRadius: rpx(28),\n"
        "        borderTopRightRadius: rpx(28),\n"
        "        zIndex: 15010,\n"
        "    },\n"
        "    // 底部弹层的拖动把手（iOS 底 sheet 的小横条）：拉住它可下拉关闭。\n"
        "    handle: {\n"
        "        width: \"100%\",\n"
        "        alignItems: \"center\",\n"
        "        paddingTop: rpx(16),\n"
        "        paddingBottom: rpx(8),\n"
        "    },\n"
        "    handleBar: {\n"
        "        width: rpx(80),\n"
        "        height: rpx(8),\n"
        "        borderRadius: rpx(4),\n"
        "    },",
    ),
]


def _read(path: str) -> tuple[str, bool]:
    with open(path, "rb") as f:
        raw = f.read()
    is_crlf = b"\r\n" in raw
    return raw.decode("utf-8").replace("\r\n", "\n"), is_crlf


def _write(path: str, content: str, is_crlf: bool) -> None:
    if is_crlf:
        content = content.replace("\n", "\r\n")
    with open(path, "wb") as f:
        f.write(content.encode("utf-8"))


def main() -> int:
    failures = []
    # New files (create parent dirs as needed).
    for path, content in NEW_FILES.items():
        try:
            import os

            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"OK (new) {path}")
        except OSError as e:
            failures.append(f"{path}: cannot write new file: {e}")
    # Replacements in existing files.
    for path, old, new in REPLACEMENTS:
        try:
            content, is_crlf = _read(path)
        except FileNotFoundError:
            failures.append(f"{path}: file not found")
            continue
        count = content.count(old)
        if count != 1:
            failures.append(f"{path}: expected 1 match, found {count}")
            continue
        content = content.replace(old, new)
        _write(path, content, is_crlf)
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
