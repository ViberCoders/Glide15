// Glide15: slide to unlock for iOS 15. Inspired by Slyd by Nepeta.
//
// The Home button, Touch ID, Face ID and passcode are never touched. The only thing
// that can be held back is the swipe up gesture, and only while sliding works.
#import "GLDSlideController.h"
#import "../GLDShared.h"

%hook CSCoverSheetViewController

- (void)viewDidLoad {
	%orig;
	[[GLDSlideController shared] attachTo:self];
}

- (void)viewWillAppear:(BOOL)animated {
	%orig;
	[[GLDSlideController shared] attachTo:self];
	[[GLDSlideController shared] coverSheetChanged];
}

- (void)viewDidDisappear:(BOOL)animated {
	%orig;
	[[GLDSlideController shared] coverSheetChanged];
}

%end

%hook CSCoverSheetView

- (void)layoutSubviews {
	%orig;
	[[GLDSlideController shared] setNeedsRefresh];
}

%end

%hook CSFixedFooterView

- (void)layoutSubviews {
	%orig;
	[[GLDSlideController shared] setNeedsRefresh];
}

%end

%hook CSTeachableMomentsContainerView

- (void)layoutSubviews {
	%orig;
	[[GLDSlideController shared] setNeedsRefresh];
}

%end

// Dismissing the lock screen: the manager asks the sliding controller to do it.
%group Manager
%hook SBCoverSheetPresentationManager

- (void)setCoverSheetPresented:(BOOL)presented animated:(BOOL)animated options:(unsigned long long)options withCompletion:(id)completion {
	if (!presented && [[GLDSlideController shared] shouldFadeOut]) animated = NO;
	%orig(presented, animated, options, completion);
}

%end
%end

%group Sliding
%hook SBCoverSheetSlidingViewController

- (void)setPresented:(BOOL)presented forUserGesture:(BOOL)gesture animated:(BOOL)animated withCompletion:(id)completion {
	if (!presented && !gesture && [[GLDSlideController shared] shouldFadeOut]) {
		[[GLDSlideController shared] fadeOut];
		animated = NO;
	}
	%orig(presented, gesture, animated, completion);
}

%end
%end

%group SwipeUp
%hook SBCoverSheetSlidingViewController

- (void)_handleDismissGesture:(UIPanGestureRecognizer *)gesture {
	if ([[GLDSlideController shared] handlesSwipeUp:gesture]) return;
	%orig;
}

%end
%end

%group LockState
%hook SBLockScreenManager

- (void)_setUILocked:(BOOL)locked {
	%orig;
	[[GLDSlideController shared] lockedChanged:locked];
}

%end
%end

static void preferencesChanged(CFNotificationCenterRef center, void *observer, CFStringRef name, const void *object, CFDictionaryRef info) {
	[[GLDSlideController shared] loadPreferences];
}

%ctor {
	@autoreleasepool {
		[[GLDSlideController shared] loadPreferences];
		CFNotificationCenterAddObserver(CFNotificationCenterGetDarwinNotifyCenter(), NULL, preferencesChanged,
			GLD_CHANGED, NULL, CFNotificationSuspensionBehaviorDeliverImmediately);
		%init;
		// Methods that may differ between iOS 15 versions. Without them that part stays stock.
		Class sliding = %c(SBCoverSheetSlidingViewController);
		if ([sliding instancesRespondToSelector:@selector(setPresented:forUserGesture:animated:withCompletion:)]) {
			%init(Sliding);
			if ([%c(SBCoverSheetPresentationManager) instancesRespondToSelector:@selector(setCoverSheetPresented:animated:options:withCompletion:)]) %init(Manager);
		}
		if ([sliding instancesRespondToSelector:@selector(_handleDismissGesture:)]) %init(SwipeUp);
		if ([%c(SBLockScreenManager) instancesRespondToSelector:@selector(_setUILocked:)]) %init(LockState);
	}
}
