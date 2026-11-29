import { ROUTE_PATH, useNavigate } from "@/core/router";
import { useRoute } from "@react-navigation/native";
import React from "react";
import { Pressable, StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import rpx from "@/utils/rpx";
import useColors from "@/hooks/useColors";
import Icon from "@/components/base/icon";
import ThemeText from "@/components/base/themeText";
import GlassView from "@/components/glassView";
import { panelInfoStore } from "@/components/panels/usePanel";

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
    // 面板打开时把底栏藏起来：面板底边若没盖住屏幕底部，
    // 底栏会在面板下面露出来（穿模）。面板关了再显示。
    const panelInfoState = panelInfoStore.useValue();

    const isHome = route.name === ROUTE_PATH.HOME;
    const isMine = route.name === ROUTE_PATH.MINE;

    const tabBarColor =
        colors.tabBar ?? colors.pageBackground ?? "#fafafa";
    if (panelInfoState.name) {
        return null;
    }
    return (
        <View
            style={[
                style.bar,
                {
                    // 底栏底色改透明，玻璃层做背景（着色=它自己的颜色）。
                    backgroundColor: "transparent",
                    paddingBottom: insets.bottom,
                    borderTopColor: colors.divider,
                },
            ]}>
            <GlassView
                style={StyleSheet.absoluteFill}
                tint={tabBarColor}
                fallbackColor={tabBarColor}
                cornerRadius={0}
            />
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
