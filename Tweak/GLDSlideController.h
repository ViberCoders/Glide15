#import "Private.h"

@interface GLDSlideController : NSObject <UIGestureRecognizerDelegate>
+ (instancetype)shared;
- (void)loadPreferences;
- (void)attachTo:(CSCoverSheetViewController *)coverSheet;
- (void)setNeedsRefresh;    // lock state, settings or layout changed
- (void)lockedChanged:(BOOL)locked;
- (void)coverSheetChanged;          // the lock screen is about to show, or has gone
- (BOOL)shouldFadeOut;              // YES when a slide, not the Home button, is unlocking
- (void)fadeOut;                    // cover the screen with a picture of itself and fade it
- (BOOL)handlesSwipeUp:(UIPanGestureRecognizer *)gesture;
- (void)fingerDown;
- (void)fingerUp;
- (void)reset;              // put everything back where iOS had it, right now
@end
