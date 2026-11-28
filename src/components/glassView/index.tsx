import { requireNativeComponent, StyleProp, ViewStyle } from "react-native";
import React from "react";

const NativeGlassView = requireNativeComponent<{
    glassTint?: string;
    glassFallbackColor?: string;
    glassCornerRadius?: number;
    glassInteractive?: boolean;
    style?: StyleProp<ViewStyle>;
}>("LiquidGlassView");

/**
 * 液态玻璃背景层（真 iOS 26 UIGlassEffect，不是模糊冒充）。
 * 用法：放在容器里 absoluteFill 当背景，内容画在上面。
 * tint：玻璃的着色——跟随元素本身的颜色（白按钮=透明玻璃、
 * 蓝按钮=蓝色玻璃、黑按钮=黑色玻璃），不是全改成一个颜色。
 * fallbackColor：iOS 26 以下的回落纯色（与原来一致）。
 */
export default function GlassView(props: {
    tint?: string;
    fallbackColor?: string;
    cornerRadius?: number;
    interactive?: boolean;
    style?: StyleProp<ViewStyle>;
}) {
    const {
        tint,
        fallbackColor,
        cornerRadius = 0,
        interactive = true,
        style,
    } = props;
    return (
        <NativeGlassView
            style={style}
            glassTint={tint}
            glassFallbackColor={fallbackColor}
            glassCornerRadius={cornerRadius}
            glassInteractive={interactive}
        />
    );
}
