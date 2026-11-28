#!/usr/bin/env python3
"""fix-run63: Liquid Glass (real iOS 26 glass, per-element tint).

User direction (2026-11-28): the next build adds Liquid Glass, and the
glass is TINTED per element -- a white button is transparent glass, a blue
button is blue glass, a black button is black glass -- not one single
colour for everything.

Implementation (a native interface, not a rewrite -- as the user guessed):
  * New local pod ios/LiquidGlass (same pattern as the FileSaver pod):
    a UIVisualEffectView hosting a UIGlassEffect (iOS 26+), with a
    `glassTint` prop (any UIColor). Below iOS 26 there is no real glass,
    so it falls back to the element's original solid colour (identical to
    how the app looks now) -- never a blur pretending to be glass.
    The view sets userInteractionEnabled=NO so it never eats taps; it is
    purely a background layer, the RN content renders on top of it.
  * JS component src/components/glassView/index.tsx wraps the native view
    (requireNativeComponent "LiquidGlassView").
  * Applied to the three most visible surfaces, each tinted with its OWN
    colour:
      - MusicBar capsule: tint = colors.musicBar (light #f2f2f2 / dark
        #262626), cornerRadius = half its height (66).
      - BottomTabBar (from fix-run62): tint = colors.tabBar
        (light #f0f0f0 / dark #303030), cornerRadius 0.
      - Button (normal / primary): tint = its own background colour
        (placeholder / primary), cornerRadius 8.
  * Podfile gains `pod 'LiquidGlass', :path => './LiquidGlass'`.

IMPORTANT -- the workflow file is NOT touched here: GITHUB_TOKEN cannot
push .github/workflows/*, so the Xcode 26.3 selection
(`sudo xcode-select -s /Applications/Xcode_26.3.app`, needed because the
macos-15 runner defaults to Xcode 16.4 / iOS 18 SDK, which has no
UIGlassEffect) must be uploaded to .github/workflows/ios-build.yml via
the web UI AFTER this fix lands. That upload auto-triggers build #61.
"""

import sys

NEW_FILES = {
    "ios/LiquidGlass/LiquidGlass.podspec": """Pod::Spec.new do |s|
  s.name             = 'LiquidGlass'
  s.version          = '1.0.0'
  s.summary          = 'iOS 26 Liquid Glass background view (UIGlassEffect) for React Native, with a solid-colour fallback below iOS 26.'
  s.homepage         = 'https://example.com'
  s.license          = { :type => 'MIT' }
  s.author           = { 'MusicFree' => '' }
  s.source           = { :git => '', :tag => '1.0.0' }
  s.platform         = :ios, '15.1'
  s.source_files     = '*.{h,m}'
  s.dependency 'React-Core'
end
""",
    "ios/LiquidGlass/LiquidGlassView.h": """#import <UIKit/UIKit.h>

// 纯背景层：只画玻璃效果，不接管触摸（userInteractionEnabled=NO），
// RN 内容画在它上面。iOS 26 以下回落到 glassFallbackColor 纯色。
@interface LiquidGlassView : UIView
@property (nonatomic, strong) UIColor *glassTint;
@property (nonatomic, strong) UIColor *glassFallbackColor;
@property (nonatomic, assign) CGFloat glassCornerRadius;
@property (nonatomic, assign) BOOL glassInteractive;
@end
""",
    "ios/LiquidGlass/LiquidGlassView.m": """#import "LiquidGlassView.h"
#import <React/RCTViewManager.h>

@interface LiquidGlassView ()
@property (nonatomic, strong) UIVisualEffectView *effectView;
@end

@implementation LiquidGlassView

- (instancetype)init {
    self = [super init];
    if (self) {
        _glassCornerRadius = 0;
        _glassInteractive = YES;
        // 背景层不吃触摸：点按要落到上面的按钮/内容。
        self.userInteractionEnabled = NO;
        _effectView = [[UIVisualEffectView alloc] initWithEffect:nil];
        _effectView.translatesAutoresizingMaskIntoConstraints = NO;
        _effectView.clipsToBounds = YES;
        _effectView.userInteractionEnabled = NO;
        [self addSubview:_effectView];
        [NSLayoutConstraint activateConstraints:@[
            [_effectView.topAnchor constraintEqualToAnchor:self.topAnchor],
            [_effectView.bottomAnchor constraintEqualToAnchor:self.bottomAnchor],
            [_effectView.leadingAnchor constraintEqualToAnchor:self.leadingAnchor],
            [_effectView.trailingAnchor constraintEqualToAnchor:self.trailingAnchor],
        ]];
        [self updateEffect];
    }
    return self;
}

- (void)updateEffect {
    self.layer.cornerRadius = self.glassCornerRadius;
    self.clipsToBounds = YES;
    self.effectView.layer.cornerRadius = self.glassCornerRadius;
    self.effectView.clipsToBounds = YES;
    if (@available(iOS 26.0, *)) {
        // 真液态玻璃：UIGlassEffect（iOS 26 SDK 才有，须用 Xcode 26.3 编）。
        UIGlassEffect *effect = [UIGlassEffect effectWithStyle:UIGlassEffectStyleRegular];
        if (self.glassTint) {
            effect.tintColor = self.glassTint;
        }
        effect.interactive = self.glassInteractive;
        self.effectView.effect = effect;
        self.backgroundColor = [UIColor clearColor];
    } else {
        // iOS 26 之前没有真玻璃：回落到原来的纯色，和现在长得一样。
        self.effectView.effect = nil;
        self.backgroundColor = self.glassFallbackColor ?: [UIColor clearColor];
    }
}

- (void)setGlassTint:(UIColor *)glassTint {
    _glassTint = glassTint;
    [self updateEffect];
}

- (void)setGlassFallbackColor:(UIColor *)glassFallbackColor {
    _glassFallbackColor = glassFallbackColor;
    [self updateEffect];
}

- (void)setGlassCornerRadius:(CGFloat)glassCornerRadius {
    _glassCornerRadius = glassCornerRadius;
    [self updateEffect];
}

- (void)setGlassInteractive:(BOOL)glassInteractive {
    _glassInteractive = glassInteractive;
    [self updateEffect];
}

@end

@interface LiquidGlassViewManager : RCTViewManager
@end

@implementation LiquidGlassViewManager

RCT_EXPORT_MODULE(LiquidGlassView)

- (UIView *)view {
    return [[LiquidGlassView alloc] init];
}

RCT_EXPORT_VIEW_PROPERTY(glassTint, UIColor, LiquidGlassView)
RCT_EXPORT_VIEW_PROPERTY(glassFallbackColor, UIColor, LiquidGlassView)
RCT_EXPORT_VIEW_PROPERTY(glassCornerRadius, CGFloat, LiquidGlassView)
RCT_EXPORT_VIEW_PROPERTY(glassInteractive, BOOL, LiquidGlassView)

@end
""",
    "src/components/glassView/index.tsx": '''import { requireNativeComponent, StyleProp, ViewStyle } from "react-native";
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
''',
}

REPLACEMENTS = [
    # ---- Podfile: register the LiquidGlass local pod ----
    (
        "ios/Podfile",
        "  # 本地原生模块：苹果文件管理器保存（下载 / 备份导出用）。\n"
        "  pod 'FileSaver', :path => './FileSaver'\n",
        "  # 本地原生模块：苹果文件管理器保存（下载 / 备份导出用）。\n"
        "  pod 'FileSaver', :path => './FileSaver'\n"
        "\n"
        "  # 本地原生模块：iOS 26 液态玻璃背景（UIGlassEffect），iOS 26 以下回落纯色。\n"
        "  pod 'LiquidGlass', :path => './LiquidGlass'\n",
    ),
    # ---- MusicBar: glass background, tinted with its own colour ----
    (
        "src/components/musicBar/index.tsx",
        "import MusicInfo from \"./musicInfo\";\n"
        "import Icon from \"@/components/base/icon.tsx\";",
        "import MusicInfo from \"./musicInfo\";\n"
        "import Icon from \"@/components/base/icon.tsx\";\n"
        "import GlassView from \"@/components/glassView\";",
    ),
    (
        "src/components/musicBar/index.tsx",
        "                <View\n"
        "                    style={[\n"
        "                        style.wrapper,\n"
        "                        {\n"
        "                            backgroundColor: colors.musicBar,\n"
        "                            paddingRight: safeAreaInsets.right + rpx(24),\n"
        "                        },\n"
        "                    ]}",
        "                <View\n"
        "                    style={[\n"
        "                        style.wrapper,\n"
        "                        {\n"
        "                            // 胶囊底色改透明，玻璃层做背景（着色=它自己的颜色）。\n"
        "                            backgroundColor: \"transparent\",\n"
        "                            paddingRight: safeAreaInsets.right + rpx(24),\n"
        "                        },\n"
        "                    ]}",
    ),
    (
        "src/components/musicBar/index.tsx",
        "                    // onPress={() => {\n"
        "                    //     navigate(ROUTE_PATH.MUSIC_DETAIL);\n"
        "                    // }}\n"
        "                >\n"
        "                    <MusicInfo musicItem={musicItem} />",
        "                    // onPress={() => {\n"
        "                    //     navigate(ROUTE_PATH.MUSIC_DETAIL);\n"
        "                    // }}\n"
        "                >\n"
        "                    <GlassView\n"
        "                        style={StyleSheet.absoluteFill}\n"
        "                        tint={colors.musicBar}\n"
        "                        fallbackColor={colors.musicBar}\n"
        "                        cornerRadius={rpx(66)}\n"
        "                    />\n"
        "                    <MusicInfo musicItem={musicItem} />",
    ),
    # ---- BottomTabBar: glass background, tinted with its own colour ----
    (
        "src/components/bottomTabBar/index.tsx",
        "import Icon from \"@/components/base/icon\";\n"
        "import ThemeText from \"@/components/base/themeText\";",
        "import Icon from \"@/components/base/icon\";\n"
        "import ThemeText from \"@/components/base/themeText\";\n"
        "import GlassView from \"@/components/glassView\";\n"
        "import { StyleSheet } from \"react-native\";",
    ),
    (
        "src/components/bottomTabBar/index.tsx",
        "    return (\n"
        "        <View\n"
        "            style={[\n"
        "                style.bar,\n"
        "                {\n"
        "                    backgroundColor:\n"
        "                        colors.tabBar ?? colors.pageBackground ?? \"#fafafa\",\n"
        "                    paddingBottom: insets.bottom,\n"
        "                    borderTopColor: colors.divider,\n"
        "                },\n"
        "            ]}>",
        "    const tabBarColor =\n"
        "        colors.tabBar ?? colors.pageBackground ?? \"#fafafa\";\n"
        "    return (\n"
        "        <View\n"
        "            style={[\n"
        "                style.bar,\n"
        "                {\n"
        "                    // 底栏底色改透明，玻璃层做背景（着色=它自己的颜色）。\n"
        "                    backgroundColor: \"transparent\",\n"
        "                    paddingBottom: insets.bottom,\n"
        "                    borderTopColor: colors.divider,\n"
        "                },\n"
        "            ]}>\n"
        "            <GlassView\n"
        "                style={StyleSheet.absoluteFill}\n"
        "                tint={tabBarColor}\n"
        "                fallbackColor={tabBarColor}\n"
        "                cornerRadius={0}\n"
        "            />",
    ),
    # ---- Button: glass background, tinted with its own colour ----
    (
        "src/components/base/button.tsx",
        "import ThemeText from \"@/components/base/themeText.tsx\";\n"
        "import React from \"react\";",
        "import ThemeText from \"@/components/base/themeText.tsx\";\n"
        "import GlassView from \"@/components/glassView\";\n"
        "import React from \"react\";",
    ),
    (
        "src/components/base/button.tsx",
        "    return (\n"
        "        <TouchableOpacity\n"
        "            activeOpacity={0.6}\n"
        "            onPress={onPress}\n"
        "            style={[\n"
        "                styles.bottomBtn,\n"
        "                {\n"
        "                    backgroundColor:\n"
        "                        type === \"normal\" ? colors.placeholder : colors.primary,\n"
        "                },\n"
        "                style,\n"
        "            ]}>\n"
        "            <ThemeText color={type === \"normal\" ? undefined : \"white\"}>\n"
        "                {text}\n"
        "            </ThemeText>\n"
        "        </TouchableOpacity>\n"
        "    );",
        "    const bgColor =\n"
        "        type === \"normal\" ? colors.placeholder : colors.primary;\n"
        "    return (\n"
        "        <TouchableOpacity\n"
        "            activeOpacity={0.6}\n"
        "            onPress={onPress}\n"
        "            style={[\n"
        "                styles.bottomBtn,\n"
        "                {\n"
        "                    // 按钮底色改透明，玻璃层做背景（着色=它自己的颜色）。\n"
        "                    backgroundColor: \"transparent\",\n"
        "                },\n"
        "                style,\n"
        "            ]}>\n"
        "            <GlassView\n"
        "                style={StyleSheet.absoluteFill}\n"
        "                tint={bgColor}\n"
        "                fallbackColor={bgColor}\n"
        "                cornerRadius={rpx(8)}\n"
        "            />\n"
        "            <ThemeText color={type === \"normal\" ? undefined : \"white\"}>\n"
        "                {text}\n"
        "            </ThemeText>\n"
        "        </TouchableOpacity>\n"
        "    );",
    ),
]


def _read(path: str) -> tuple[str, bool]:
    with open(path, "rb") as f:
        raw = f.read()
    is_crlf = b"\r\n" in raw
    return raw.decode("utf-8").replace("\r\n", "\n"), is_crlf


def _write(path: str, content: str, is_crlf: bool) -> None:
    if is_crlf:
        content = content.replace("\n", "\r\n")
    with open(path, "wb") as f:
        f.write(content.encode("utf-8"))


def main() -> int:
    failures = []
    for path, content in NEW_FILES.items():
        try:
            import os

            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"OK (new) {path}")
        except OSError as e:
            failures.append(f"{path}: cannot write new file: {e}")
    for path, old, new in REPLACEMENTS:
        try:
            content, is_crlf = _read(path)
        except FileNotFoundError:
            failures.append(f"{path}: file not found")
            continue
        count = content.count(old)
        if count != 1:
            failures.append(f"{path}: expected 1 match, found {count}")
            continue
        content = content.replace(old, new)
        _write(path, content, is_crlf)
        print(f"OK {path}")
    if failures:
        print("FAILURES:")
        for failure in failures:
            print(f"  - {failure}")
        return 1
    print("ALL OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
