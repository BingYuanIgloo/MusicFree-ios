import React, { useRef, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import rpx from "@/utils/rpx";
import Slider from "@react-native-community/slider";
import timeformat from "@/utils/timeformat";
import { fontSizeConst } from "@/constants/uiConst";
import TrackPlayer, { useProgress } from "@/core/trackPlayer";
import useColors from "@/hooks/useColors";
import Theme from "@/core/theme";
import { ImgAsset } from "@/constants/assetsConst";

interface ITimeLabelProps {
    time: number;
}

function TimeLabel(props: ITimeLabelProps) {
    const colors = useColors();
    return (
        <Text style={[style.text, { color: colors.textSecondary }]}>
            {timeformat(Math.max(props.time, 0))}
        </Text>
    );
}

export default function SeekBar() {
    const progress = useProgress(1000);
    const colors = useColors();
    const theme = Theme.useTheme();
    const [tmpProgress, setTmpProgress] = useState<number | null>(null);
    const slidingRef = useRef(false);

    return (
        <View style={style.wrapper}>
            <TimeLabel time={tmpProgress ?? progress.position} />
            <Slider
                style={style.slider}
                minimumTrackTintColor={colors.primary}
                maximumTrackTintColor={colors.divider}
                // Coda 式小圆点：16pt accent 圆（颜色已烘进图里，原生
                // Slider 不会对自定义 thumb 图做 tint；深浅主题各一张）。
                thumbImage={
                    theme.dark
                        ? ImgAsset.sliderThumbDark
                        : ImgAsset.sliderThumbLight
                }
                thumbTintColor={colors.primary}
                minimumValue={0}
                maximumValue={progress.duration}
                onSlidingStart={() => {
                    slidingRef.current = true;
                }}
                onValueChange={val => {
                    if (slidingRef.current) {
                        setTmpProgress(val);
                    }
                }}
                onSlidingComplete={val => {
                    slidingRef.current = false;
                    setTmpProgress(null);
                    if (val >= progress.duration - 2) {
                        val = progress.duration - 2;
                    }
                    TrackPlayer.seekTo(val);
                }}
                value={progress.position}
            />
            <TimeLabel time={progress.duration} />
        </View>
    );
}

const style = StyleSheet.create({
    wrapper: {
        // Coda 式扁平进度条：无胶囊底、无圆角、无玻璃。
        width: "100%",
        height: rpx(72),
        justifyContent: "center",
        alignItems: "center",
        flexDirection: "row",
        backgroundColor: "transparent",
    },
    slider: {
        width: "73%",
        height: rpx(40),
    },
    text: {
        fontSize: fontSizeConst.description,
        includeFontPadding: false,
        // 等宽数字：秒数跳动时标签宽度不变，滑块不左右抖。
        fontVariant: ["tabular-nums"],
    },
});
