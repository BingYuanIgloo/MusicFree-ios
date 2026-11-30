import repeatModeConst, { MusicRepeatMode } from "@/constants/repeatModeConst";
import rpx from "@/utils/rpx";
import React from "react";
import { InteractionManager, Pressable, StyleSheet, View } from "react-native";

import Icon from "@/components/base/icon.tsx";
import { showPanel } from "@/components/panels/usePanel";
import TrackPlayer, { useMusicState, useRepeatMode } from "@/core/trackPlayer";
import useOrientation from "@/hooks/useOrientation";
import delay from "@/utils/delay";
import { musicIsPaused } from "@/utils/trackUtils";
import useColors from "@/hooks/useColors";

export default function () {
    const repeatMode = useRepeatMode();
    const musicState = useMusicState();

    const orientation = useOrientation();
    const colors = useColors();

    // Coda: 循环模式激活时（单曲/随机）图标用 accent 色，列表循环为默认态。
    const repeatActive =
        repeatMode === MusicRepeatMode.SINGLE ||
        repeatMode === MusicRepeatMode.SHUFFLE;

    return (
        <>
            <View
                style={[
                    style.wrapper,
                    orientation === "horizontal"
                        ? {
                            marginTop: 0,
                        }
                        : null,
                ]}>
                <Icon
                    color={repeatActive ? colors.primary : colors.textSecondary}
                    name={repeatModeConst[repeatMode].icon}
                    size={rpx(56)}
                    onPress={async () => {
                        InteractionManager.runAfterInteractions(async () => {
                            await delay(20, false);
                            TrackPlayer.toggleRepeatMode();
                        });
                    }}
                />
                <Icon
                    color={colors.text}
                    name={"skip-left"}
                    size={rpx(62)}
                    onPress={() => {
                        TrackPlayer.skipToPrevious();
                    }}
                />
                {/* Coda 式播放键：accent 实心圆 80pt，白 36pt 图标。
                    整圆可点（不要只把 onPress 挂在图标字形上）。 */}
                <Pressable
                    style={[
                        style.playButton,
                        { backgroundColor: colors.primary },
                    ]}
                    onPress={() => {
                        if (musicIsPaused(musicState)) {
                            TrackPlayer.play();
                        } else {
                            TrackPlayer.pause();
                        }
                    }}>
                    <Icon
                        color={"#FFFFFF"}
                        name={musicIsPaused(musicState) ? "play" : "pause"}
                        size={rpx(70)}
                    />
                </Pressable>
                <Icon
                    color={colors.text}
                    name={"skip-right"}
                    size={rpx(62)}
                    onPress={() => {
                        TrackPlayer.skipToNext();
                    }}
                />
                <Icon
                    color={colors.text}
                    name={"playlist"}
                    size={rpx(56)}
                    onPress={() => {
                        showPanel("PlayList");
                    }}
                />
            </View>
        </>
    );
}

const style = StyleSheet.create({
    wrapper: {
        // Coda 式扁平控制行：无白色胶囊底、无圆角、无玻璃。
        width: "100%",
        marginTop: rpx(24),
        height: rpx(160),
        flexDirection: "row",
        justifyContent: "space-around",
        alignItems: "center",
        backgroundColor: "transparent",
    },
    playButton: {
        width: rpx(154),
        height: rpx(154),
        borderRadius: rpx(77),
        alignItems: "center",
        justifyContent: "center",
        shadowColor: "#000",
        shadowOffset: { width: 0, height: 4 },
        shadowOpacity: 0.3,
        shadowRadius: 8,
        elevation: 4,
    },
});
