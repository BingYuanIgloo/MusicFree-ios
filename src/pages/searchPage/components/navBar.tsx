import AppBar from "@/components/base/appBar";
import Icon from "@/components/base/icon.tsx";
import IconButton from "@/components/base/iconButton";
import Input from "@/components/base/input";
import Button from "@/components/base/textButton.tsx";
import GlassView from "@/components/glassView";
import { iconSizeConst } from "@/constants/uiConst";
import { useI18N } from "@/core/i18n";
import useColors from "@/hooks/useColors";
import rpx from "@/utils/rpx";
import Color from "color";
import { useAtom, useSetAtom } from "jotai";
import React, { useCallback, useRef } from "react";
import { InteractionManager, StyleSheet, TextInput, View } from "react-native";
import { useFocusEffect } from "@react-navigation/native";
import { addHistory } from "../common/historySearch";
import useSearch from "../hooks/useSearch";
import {
    PageStatus,
    initSearchResults,
    pageStatusAtom,
    queryAtom,
    searchResultsAtom,
} from "../store/atoms";

export default function NavBar() {
    const search = useSearch();
    const [query, setQuery] = useAtom(queryAtom);
    const setPageStatus = useSetAtom(pageStatusAtom);
    const colors = useColors();
    const setSearchResultsState = useSetAtom(searchResultsAtom);
    const { t } = useI18N();
    const inputRef = useRef<TextInput>(null);
    const hasAutoFocusedRef = useRef(false);
    // 键盘不要在转场动画进行中弹出来：动画中弹键盘会让整个页面
    // 跳一下（闪屏）。等转场结束再聚焦，键盘随后滑出，页面已定。
    // 只在首次挂载聚焦：useFocusEffect 每次回到本页都会重跑，
    // 之前每次都把 focusedRef 重置，导致从详情页返回时键盘又
    // 弹出来盖住搜索结果。只在第一次聚焦，之后由用户自己点。
    useFocusEffect(
        useCallback(() => {
            if (hasAutoFocusedRef.current) {
                return;
            }
            const task = InteractionManager.runAfterInteractions(() => {
                if (!hasAutoFocusedRef.current) {
                    hasAutoFocusedRef.current = true;
                    inputRef.current?.focus();
                }
            });
            const timer = setTimeout(() => {
                if (!hasAutoFocusedRef.current) {
                    hasAutoFocusedRef.current = true;
                    inputRef.current?.focus();
                }
            }, 600);
            return () => {
                task.cancel();
                clearTimeout(timer);
            };
        }, []),
    );

    const onSearchSubmit = async () => {
        if (query === "") {
            return;
        }
        setSearchResultsState(initSearchResults);
        setPageStatus(prev =>
            prev === PageStatus.EDITING ? PageStatus.SEARCHING : prev,
        );
        await search(query, 1);
        await addHistory(query);
    };

    const hintTextColor = Color(colors.text).alpha(0.6).toString();

    return (
        <AppBar containerStyle={style.appbar} contentStyle={style.appbar}>
            <View style={style.searchBarContainer}>
                <GlassView
                    style={StyleSheet.absoluteFill}
                    tint={colors.placeholder}
                    fallbackColor={colors.placeholder}
                    cornerRadius={rpx(64)}
                />
                <Icon
                    name="magnifying-glass"
                    color={hintTextColor}
                    size={iconSizeConst.small}
                    style={style.magnify}
                />
                <Input
                    ref={inputRef}
                    style={[
                        style.searchBar,
                        {
                            color: colors.text,
                            backgroundColor: "transparent",
                        },
                    ]}
                    accessible
                    accessibilityLabel={t("searchPage.searchLabel.a11y")}
                    accessibilityHint={t("searchPage.searchPlaceHolder")}
                    onFocus={() => {
                        setPageStatus(PageStatus.EDITING);
                    }}
                    placeholderTextColor={hintTextColor}
                    placeholder={t("searchPage.searchPlaceHolder")}
                    onSubmitEditing={onSearchSubmit}
                    onChangeText={_ => {
                        if (_ === "") {
                            setPageStatus(PageStatus.EDITING);
                        }
                        setQuery(_);
                    }}
                    value={query}
                />
                {query.length ? (
                    <IconButton
                        style={style.close}
                        sizeType="light"
                        onPress={() => {
                            setQuery("");
                            setPageStatus(PageStatus.EDITING);
                        }}
                        color={hintTextColor}
                        name="x-mark"
                    />
                ) : null}
            </View>
            <Button
                style={[style.button]}
                hitSlop={0}
                fontColor={"appBarText"}
                onPress={onSearchSubmit}>
                {t("common.search")}
            </Button>
        </AppBar>
    );
}

const style = StyleSheet.create({
    appbar: {
        paddingRight: 0,
    },
    button: {
        paddingHorizontal: rpx(24),
        height: "100%",
        justifyContent: "center",
        flexDirection: "row",
        alignItems: "center",
    },
    searchBarContainer: {
        flex: 1,
        flexDirection: "row",
        alignItems: "center",
    },
    searchBar: {
        minWidth: rpx(375),
        flex: 1,
        paddingHorizontal: rpx(64),
        borderRadius: rpx(64),
        height: rpx(64),
        maxHeight: rpx(64),
        alignItems: "center",
    },
    magnify: {
        position: "absolute",
        left: rpx(16),
        zIndex: 100,
    },
    close: {
        position: "absolute",
        right: rpx(16),
    },
});
