#import <UIKit/UIKit.h>

// 纯背景层：只画玻璃效果，不接管触摸（userInteractionEnabled=NO），
// RN 内容画在它上面。iOS 26 以下回落到 glassFallbackColor 纯色。
@interface LiquidGlassView : UIView
@property (nonatomic, strong) UIColor *glassTint;
@property (nonatomic, strong) UIColor *glassFallbackColor;
@property (nonatomic, assign) CGFloat glassCornerRadius;
@property (nonatomic, assign) BOOL glassInteractive;
@end
