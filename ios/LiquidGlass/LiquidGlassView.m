#import "LiquidGlassView.h"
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
