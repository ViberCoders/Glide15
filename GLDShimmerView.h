#import <UIKit/UIKit.h>

// "slide to unlock" text with the moving shine from iOS 7 to 9.
@interface GLDShimmerView : UIView
- (void)setText:(NSString *)text chevron:(BOOL)chevron color:(UIColor *)color;
@end
