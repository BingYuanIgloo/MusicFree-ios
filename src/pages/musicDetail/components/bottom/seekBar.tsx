import React, { useRef, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import rpx from "@/utils/rpx";
import Slider from "@react-native-community/slider";
import timeformat from "@/utils/timeformat";
import { fontSizeConst } from "@/constants/uiConst";
import TrackPlayer, { useProgress } from "@/core/trackPlayer";
import useColors from "@/hooks/useColors";
import GlassView from "@/components/glassView";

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
    const [tmpProgress, setTmpProgress] = useState<number | null>(null);
    const slidingRef = useRef(false);

    return (
        <View style={style.wrapper}>
            <GlassView
                style={StyleSheet.absoluteFill}
                tint={colors.placeholder}
                fallbackColor={colors.placeholder}
                cornerRadius={rpx(20)}
            />
            <TimeLabel time={tmpProgress ?? progress.position} />
            <Slider
                style={style.slider}
                minimumTrackTintColor={colors.text}
                maximumTrackTintColor={colors.divider}
                thumbTintColor={colors.text}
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
        width: "100%",
        height: rpx(40),
        justifyContent: "center",
        alignItems: "center",
        flexDirection: "row",
        // 液态玻璃条：底色透明、玻璃层做背景（着色=它自己的中性色）。
        backgroundColor: "transparent",
        borderRadius: rpx(20),
    },
    slider: {
        width: "73%",
        height: rpx(40),
    },
    text: {
        fontSize: fontSizeConst.description,
        includeFontPadding: false,
    },
});
