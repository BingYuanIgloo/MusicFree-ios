import AppBar from "@/components/base/appBar";
import Input from "@/components/base/input";
import StatusBar from "@/components/base/statusBar";
import VerticalSafeAreaView from "@/components/base/verticalSafeAreaView";
import MusicBar from "@/components/musicBar";
import globalStyle from "@/constants/globalStyle";
import { fontSizeConst } from "@/constants/uiConst";
import { useI18N } from "@/core/i18n";
import { useParams } from "@/core/router";
import useColors from "@/hooks/useColors";
import rpx from "@/utils/rpx";
import React, { useCallback, useRef, useState } from "react";
import { InteractionManager, StyleSheet, TextInput } from "react-native";
import { useFocusEffect } from "@react-navigation/native";
import SearchResult from "./searchResult";

function filterMusic(query: string, musicList: IMusic.IMusicItem[]) {
    if (query?.length === 0) {
        return musicList;
    }
    return musicList.filter(_ =>
        `${_.title} ${_.artist} ${_.album} ${_.platform}`
            .toLowerCase()
            .includes(query.toLowerCase()),
    );
}

export default function SearchMusicList() {
    const { musicList, musicSheet } = useParams<"search-music-list">();
    const [result, setResult] = useState<IMusic.IMusicItem[]>(musicList ?? []);
    const [query, setQuery] = useState("");

    const colors = useColors();
    const { t } = useI18N();

    const inputRef = useRef<TextInput>(null);
    const hasAutoFocusedRef = useRef(false);
    // 键盘不要在转场动画进行中弹出来：动画中弹键盘会让整个页面
    // 跳一下（闪屏）。和搜索页是同一类问题（run67 修了搜索页，
    // 这里漏了）。等转场结束再聚焦，键盘随后滑出，页面已定。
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

    const onChangeSearch = (_: string) => {
        setQuery(_);
        // useTransition做优化
        setResult(filterMusic(_.trim(), musicList ?? []));
    };

    return (
        <VerticalSafeAreaView style={globalStyle.fwflex1}>
            <StatusBar />
            <AppBar>
                <Input
                    ref={inputRef}
                    style={[
                        style.searchBar,
                        { backgroundColor: colors.placeholder },
                    ]}
                    fontColor={colors.appBarText}
                    placeholder={t("searchMusicList.searchPlaceHolder")}
                    accessible
                    accessibilityLabel="搜索框"
                    accessibilityHint={t("searchMusicList.searchLabel.a11y")}
                    value={query}
                    onChangeText={onChangeSearch}
                />
            </AppBar>
            <SearchResult result={result} musicSheet={musicSheet} />
            <MusicBar />
        </VerticalSafeAreaView>
    );
}

const style = StyleSheet.create({
    appbar: {
        shadowColor: "transparent",
        backgroundColor: "#2b333eaa",
    },
    searchBar: {
        minWidth: rpx(375),
        flex: 1,
        // Coda 式圆角矩形搜索框（之前是胶囊，圆角 64）。
        borderRadius: rpx(20),
        paddingHorizontal: rpx(24),
        height: rpx(64),
        fontSize: rpx(32),
    },
    input: {
        padding: 0,
        color: "#666666",
        height: rpx(64),
        fontSize: fontSizeConst.subTitle,
        textAlignVertical: "center",
        includeFontPadding: false,
    },
});
