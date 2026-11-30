import {
    GestureResponderEvent,
    StyleProp,
    StyleSheet,
    TouchableOpacity,
    ViewStyle,
} from "react-native";
import useColors from "@/hooks/useColors.ts";
import ThemeText from "@/components/base/themeText.tsx";
import GlassView from "@/components/glassView";
import React from "react";
import rpx from "@/utils/rpx.ts";

export function Button(props: {
    type?: "normal" | "primary";
    text: string;
    style?: StyleProp<ViewStyle>;
    onPress?: (evt: GestureResponderEvent) => void;
}) {
    const { type = "normal", text, style, onPress } = props;
    const colors = useColors();

    const bgColor =
        type === "normal" ? colors.placeholder : colors.primary;
    return (
        <TouchableOpacity
            activeOpacity={0.6}
            onPress={onPress}
            style={[
                styles.bottomBtn,
                {
                    // 按钮底色改透明，玻璃层做背景（着色=它自己的颜色）。
                    backgroundColor: "transparent",
                },
                style,
            ]}>
            <GlassView
                style={StyleSheet.absoluteFill}
                tint={bgColor}
                fallbackColor={bgColor}
                cornerRadius={rpx(16)}
            />
            <ThemeText color={type === "normal" ? undefined : "white"}>
                {text}
            </ThemeText>
        </TouchableOpacity>
    );
}

const styles = StyleSheet.create({
    bottomBtn: {
        // Coda: 按钮圆角 8pt（之前 4pt）。
        borderRadius: rpx(16),
        flexShrink: 0,
        justifyContent: "center",
        alignItems: "center",
        height: rpx(72),
    },
});
