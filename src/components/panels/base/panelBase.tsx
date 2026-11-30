import useColors from "@/hooks/useColors";
import useOrientation from "@/hooks/useOrientation";
import rpx, { vh } from "@/utils/rpx";
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
    Platform,
    BackHandler,
    DeviceEventEmitter,
    KeyboardAvoidingView,
    NativeEventSubscription,
    Pressable,
    StyleSheet,
    Dimensions,
    View,
} from "react-native";
import Animated, {
    Easing,
    EasingFunction,
    runOnJS,
    useAnimatedReaction,
    useAnimatedStyle,
    useSharedValue,
    withTiming,
} from "react-native-reanimated";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { Gesture, GestureDetector } from "react-native-gesture-handler";
import { panelInfoStore } from "../usePanel";

const ANIMATION_EASING: EasingFunction = Easing.out(Easing.exp);
const ANIMATION_DURATION = 250;

const timingConfig = {
    duration: ANIMATION_DURATION,
    easing: ANIMATION_EASING,
};

interface IPanelBaseProps {
    keyboardAvoidBehavior?: "height" | "padding" | "position" | "none";
    height?: number;
    // 定位方式
    positionMethod?: "top" | "bottom";
    renderBody: (loading: boolean) => JSX.Element;
}

export default function (props: IPanelBaseProps) {
    const {
        height = vh(60),
        renderBody,
        keyboardAvoidBehavior,
        positionMethod = "bottom",
    } = props;
    const snapPoint = useSharedValue(0);
    // 下拉手势的位移（只允许往下拉，正值）。
    const dragY = useSharedValue(0);
    // 底部弹层可拉：拉住顶部把手往下拉，拉够远或甩得够快就关闭，
    // 否则弹回。关闭走 snapPoint->0 的老路径，遮罩点按、返回键
    // 的关闭回调和卸载逻辑都不变。
    const dragGesture = Gesture.Pan()
        .onUpdate(e => {
            dragY.value = Math.max(0, e.translationY);
        })
        .onEnd(e => {
            if (dragY.value > 120 || e.velocityY > 800) {
                dragY.value = 0;
                snapPoint.value = withTiming(0, timingConfig);
            } else {
                dragY.value = withTiming(0, { duration: 200 });
            }
        });
   
    const colors = useColors();
    const [loading, setLoading] = useState(true); // 是否处于弹出状态
    const timerRef = useRef<any>();
    const safeAreaInsets = useSafeAreaInsets();
    const orientation = useOrientation();
    // 底部弹层总高 = 内容高 + 底部安全区：底边贴住屏幕，backdrop
    // 盖住 Home Indicator 那条带，不留黑条；打开动画的行程同步加长。
    const panelTotalHeight = useMemo(
        () =>
            orientation === "horizontal"
                ? height
                : height + safeAreaInsets.bottom,
        [orientation, height, safeAreaInsets.bottom],
    );
    const useAnimatedBase = useMemo(
        () =>
            orientation === "horizontal" ? rpx(750) : panelTotalHeight,
        [orientation, panelTotalHeight],
    );

    const backHandlerRef = useRef<NativeEventSubscription>();

    const hideCallbackRef = useRef<Function[]>([]);

    useEffect(() => {
        snapPoint.value = withTiming(1, timingConfig);

        timerRef.current = setTimeout(() => {
            if (loading) {
                // 兜底
                setLoading(false);
            }
        }, 400);
        if (backHandlerRef.current) {
            backHandlerRef.current.remove();
            backHandlerRef.current = undefined;
        }
        backHandlerRef.current = BackHandler.addEventListener(
            "hardwareBackPress",
            () => {
                snapPoint.value = withTiming(0, timingConfig);
                return true;
            },
        );

        const listenerSubscription = DeviceEventEmitter.addListener(
            "hidePanel",
            (callback?: () => void) => {
                if (callback) {
                    hideCallbackRef.current.push(callback);
                }
                snapPoint.value = withTiming(0, timingConfig);
            },
        );

        return () => {
            if (timerRef.current) {
                clearTimeout(timerRef.current);
                timerRef.current = null;
            }
            if (backHandlerRef.current) {
                backHandlerRef.current?.remove();
                backHandlerRef.current = undefined;
            }
            listenerSubscription.remove();
        };
    }, []);

    const maskAnimated = useAnimatedStyle(() => {
        return {
            opacity: snapPoint.value * 0.5,
        };
    });

    const panelAnimated = useAnimatedStyle(() => {
        return {
            transform: [
                orientation === "vertical"
                    ? {
                        translateY:
                            (1 - snapPoint.value) * useAnimatedBase +
                            dragY.value,
                    }
                    : {
                        translateX: (1 - snapPoint.value) * useAnimatedBase,
                    },
            ],
        };
    }, [orientation]);

    const mountPanel = useCallback(() => {
        setLoading(false);
    }, []);

    const unmountPanel = useCallback(() => {
        panelInfoStore.setValue({
            name: null,
            payload: null,
        });
        hideCallbackRef.current.forEach(cb => cb?.());
    }, []);

    useAnimatedReaction(
        () => snapPoint.value,
        (result, prevResult) => {
            if (
                ((prevResult !== null && result > prevResult) ||
                    prevResult === null) &&
                result > 0.8
            ) {
                runOnJS(mountPanel)();
            }

            if (prevResult && result < prevResult && result === 0) {
                runOnJS(unmountPanel)();
            }
        },
        [],
    );

    const panelBody = (
        <Animated.View
            style={[
                style.wrapper,
                orientation === "horizontal" ? {
                    height: vh(100) - safeAreaInsets.top,
                    bottom: 0,
                } : positionMethod === "top" ? {
                    // 顶边弹层保持原样：底边减掉底部安全区，之前底边
                    // 超出屏幕约一个顶部安全区，定时关闭的取消行被
                    // 裁掉约 8-10pt。
                    top: (Dimensions.get("window").height + safeAreaInsets.top - safeAreaInsets.bottom) - height,
                    height: height,
                } : {
                    // 只定 bottom + height：之前 top+bottom+height 三者
                    // 齐写，底边落点交给 Yoga 的优先级规则；现在底边
                    // 必定贴住父容器底边，不留黑条。高度含底部安全区。
                    bottom: 0,
                    height: panelTotalHeight,
                },
                {
                    backgroundColor: colors.backdrop,
                },
                panelAnimated,
            ]}>
            {positionMethod !== "top" ? (
                <GestureDetector gesture={dragGesture}>
                    <View style={style.handle}>
                        <View
                            style={[
                                style.handleBar,
                                { backgroundColor: colors.divider },
                            ]}
                        />
                    </View>
                </GestureDetector>
            ) : null}
            {renderBody(loading)}
        </Animated.View>
    );

    return (
        <>
            <Pressable
                style={style.maskWrapper}
                onPress={() => {
                    snapPoint.value = withTiming(0, timingConfig);
                }}>
                <Animated.View
                    style={[style.maskWrapper, style.mask, maskAnimated]}
                />
            </Pressable>
            {!keyboardAvoidBehavior || keyboardAvoidBehavior === "none" ? (
                panelBody
            ) : (
                <KeyboardAvoidingView
                    style={style.kbContainer}
                    behavior={Platform.OS === "ios" ?
                        orientation === "horizontal" ? keyboardAvoidBehavior : "padding"
                        : (keyboardAvoidBehavior || "padding")}>
                    {panelBody}
                </KeyboardAvoidingView>
            )}
        </>
    );
}

const style = StyleSheet.create({
    maskWrapper: {
        position: "absolute",
        width: "100%",
        height: "100%",
        top: 0,
        left: 0,
        right: 0,
        bottom: 0,
        zIndex: 15000,
    },
    mask: {
        backgroundColor: "#000",
        opacity: 0.5,
    },
    wrapper: {
        position: "absolute",
        width: rpx(750),
        right: 0,
        borderTopLeftRadius: rpx(28),
        borderTopRightRadius: rpx(28),
        overflow: "hidden",
        zIndex: 15010,
    },
    // 底部弹层的拖动把手（iOS 底 sheet 的小横条）：拉住它可下拉关闭。
    handle: {
        width: "100%",
        alignItems: "center",
        paddingTop: rpx(16),
        paddingBottom: rpx(8),
    },
    handleBar: {
        width: rpx(80),
        height: rpx(8),
        borderRadius: rpx(4),
    },
    kbContainer: {
        // flex: 1,
        zIndex: 15010,
    },
});
