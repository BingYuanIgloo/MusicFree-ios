import Divider from "@/components/base/divider";
import GlassView from "@/components/glassView";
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
        // 液态玻璃卡：底色透明、玻璃层做背景（着色=它自己的中性色）。
        backgroundColor: "transparent",
        borderRadius: rpx(24),
    },
});
