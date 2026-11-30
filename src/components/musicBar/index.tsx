import React, { memo } from "react";
import { StyleSheet, View } from "react-native";
import rpx from "@/utils/rpx";

import { useSafeAreaInsets } from "react-native-safe-area-context";
import useColors from "@/hooks/useColors";
import IconButton from "../base/iconButton";
import TrackPlayer, { useCurrentMusic, useMusicState } from "@/core/trackPlayer";
import { musicIsPaused } from "@/utils/trackUtils";
import MusicInfo from "./musicInfo";
import Icon from "@/components/base/icon.tsx";
import { showPanel } from "../panels/usePanel";

// Coda remodel: flat bottom bar (was a floating glass capsule).
// The bar stays mounted at all times: hiding it on keyboard show or
// panel open resized the content above it, which made lists jump
// (search page). Panels are opaque and anchored at the screen bottom,
// so they cover the bar while open.
function PlayPauseBtn() {
    const musicState = useMusicState();
    const colors = useColors();

    const isPaused = musicIsPaused(musicState);

    return (
        <IconButton
            accessibilityLabel={"播放或暂停歌曲"}
            name={isPaused ? "play" : "pause"}
            sizeType={"big"}
            hitSlop={{
                top: 10,
                left: 10,
                right: 10,
                bottom: 10,
            }}
            color={colors.primary}
            onPress={async () => {
                if (isPaused) {
                    await TrackPlayer.play();
                } else {
                    await TrackPlayer.pause();
                }
            }}
        />
    );
}
function MusicBar() {
    const musicItem = useCurrentMusic();

    const colors = useColors();
    const safeAreaInsets = useSafeAreaInsets();

    return (
        <>
            {musicItem && (
                <View
                    style={[
                        style.wrapper,
                        {
                            backgroundColor: colors.musicBar,
                            borderTopColor: colors.divider,
                            // 高度含底部安全区（同 musicListEditor 底栏写法）：
                            // 内容区保持 rpx(104)，底边贴住屏幕、不留黑条。
                            height: rpx(104) + safeAreaInsets.bottom,
                            paddingRight: safeAreaInsets.right + rpx(32),
                            paddingBottom: safeAreaInsets.bottom,
                        },
                    ]}
                    accessible
                    accessibilityLabel={`歌曲: ${musicItem.title} 歌手: ${musicItem.artist}`}
                >
                    <MusicInfo musicItem={musicItem} />
                    <View style={style.actionGroup}>
                        <PlayPauseBtn />
                        <Icon
                            accessible
                            accessibilityLabel="播放列表"
                            name="playlist"
                            size={rpx(42)}
                            onPress={() => {
                                showPanel("PlayList");
                            }}
                            color={colors.musicBarText}
                            style={[style.actionIcon]}
                        />
                    </View>
                </View>
            )}
        </>
    );
}

export default memo(MusicBar, () => true);

const style = StyleSheet.create({
    wrapper: {
        // Coda 式扁平底栏：全宽、贴底、上 hairline 分隔线，无胶囊、
        // 无圆角、无阴影。高度 = 内容 + 底部安全区（不留黑条）。
        width: "100%",
        flexDirection: "row",
        alignItems: "center",
        paddingLeft: rpx(32),
        borderTopWidth: StyleSheet.hairlineWidth,
    },
    actionGroup: {
        justifyContent: "flex-end",
        flexDirection: "row",
        alignItems: "center",
    },
    actionIcon: {
        marginLeft: rpx(24),
    },
});
