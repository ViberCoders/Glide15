// The few private iOS 15 interfaces Glide15 uses. Each call is checked with
// respondsToSelector: first, so a missing method means stock behaviour.
#import <UIKit/UIKit.h>

@interface SBLockScreenManager : NSObject
+ (instancetype)sharedInstance;
+ (instancetype)sharedInstanceIfExists;
- (BOOL)isUILocked;
- (BOOL)isUIUnlocking;
- (BOOL)_isPasscodeVisible;
- (void)lockScreenViewControllerRequestsUnlock;
- (BOOL)unlockUIFromSource:(int)source withOptions:(id)options;
@end

@interface _UILegibilitySettings : NSObject
@property (nonatomic, retain) UIColor *primaryColor;
@end

@interface CSFixedFooterView : UIView
@property (nonatomic, readonly) UIView *callToActionShakeView;   // "Press home to unlock"
@property (nonatomic, readonly) UIView *pageControl;             // page dots and camera icon
@end

@interface CSTeachableMomentsContainerView : UIView
@property (nonatomic, retain) UIView *callToActionLabelContainerView;   // "Swipe up to unlock"
@end

@interface SBControlCenterController : NSObject
+ (instancetype)sharedInstance;
- (BOOL)isVisible;
- (BOOL)allowShowTransition;   // NO when Control Center is switched off for the lock screen
- (void)presentAnimated:(BOOL)animated;
@end

@interface SBIdleTimerGlobalCoordinator : NSObject
+ (instancetype)sharedInstance;
- (void)resetIdleTimerForReason:(NSString *)reason;
- (void)resetIdleTimer;
@end

@interface SBCoverSheetPresentationManager : NSObject
@end

@interface SBCoverSheetSlidingViewController : UIViewController
@end

@interface CSCoverSheetView : UIView
@property (nonatomic, retain) UIScrollView *scrollView;
@property (nonatomic, retain) UIView *mainPageView;
@property (nonatomic, retain) UIView *dateView;
@property (nonatomic, retain) UIView *proudLockContainerView;
@property (nonatomic, retain) UIView *quickActionsView;
@property (nonatomic, retain) CSTeachableMomentsContainerView *teachableMomentsContainerView;
@property (nonatomic, retain) CSFixedFooterView *fixedFooterView;
@property (nonatomic, retain) UIView *modalPresentationView;
@property (nonatomic, retain) UIView *backgroundView;
- (NSUInteger)_indexOfMainPage;
@end

@interface CSCoverSheetViewController : UIViewController
- (BOOL)isPasscodeLockVisible;
- (_UILegibilitySettings *)legibilitySettings;
@end
