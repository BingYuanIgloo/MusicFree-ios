import React from "react";
import { StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import SeekBar from "./seekBar";
import PlayControl from "./playControl";

export default function Bottom() {
    const insets = useSafeAreaInsets();
    return (
        <View style={[style.wrapper, { paddingBottom: insets.bottom }]}>
            <SeekBar />
            <PlayControl />
        </View>
    );
}

const style = StyleSheet.create({
    wrapper: {
        // 高度由内容撑起（之前写死 rpx(240)，新版控制行更高会溢出）。
        width: "100%",
    },
});
