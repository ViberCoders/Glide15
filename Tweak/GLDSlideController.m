#import "GLDSlideController.h"
#import <UIKit/UIGestureRecognizerSubclass.h>
#import "../GLDShared.h"
#import "../GLDShimmerView.h"
#import "../GLDSlideMath.h"

static NSString *const kSlideKey = @"GLDSlide";

#pragma mark - Gesture

@interface GLDSlideGesture : UIPanGestureRecognizer
@end

@implementation GLDSlideGesture
// iOS watches for diagonal swipes near the bottom edge so it can cancel paging.
// That should not cancel a slide to unlock.
- (BOOL)canBePreventedByGestureRecognizer:(UIGestureRecognizer *)other {
	if ([NSStringFromClass(other.class) isEqualToString:@"CSHorizontalScrollFailureRecognizer"]) return NO;
	return [super canBePreventedByGestureRecognizer:other];
}
@end

#pragma mark - Touch watcher

// Notices fingers on the lock screen and nothing else. It never recognizes, so it
// cannot block, delay or cancel anything iOS does with the same touch.
@interface GLDSlideTouchWatcher : UIGestureRecognizer
@end

@implementation GLDSlideTouchWatcher {
	NSInteger _fingers;
}

- (BOOL)canPreventGestureRecognizer:(UIGestureRecognizer *)other { return NO; }
- (BOOL)canBePreventedByGestureRecognizer:(UIGestureRecognizer *)other { return NO; }

- (void)touchesBegan:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event {
	if (_fingers <= 0) [GLDSlideController.shared fingerDown];
	_fingers += touches.count;
}

- (void)touchesEnded:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event {
	_fingers -= touches.count;
	if (_fingers > 0) return;
	[GLDSlideController.shared fingerUp];
	self.state = UIGestureRecognizerStateFailed;
}

- (void)touchesCancelled:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event {
	[self touchesEnded:touches withEvent:event];
}

- (void)reset {
	[super reset];
	if (_fingers > 0) [GLDSlideController.shared fingerUp];
	_fingers = 0;
}
@end

#pragma mark - Fade window

@interface GLDFadeWindow : UIWindow
@end

@implementation GLDFadeWindow
// Without this iOS will not draw the window while the phone still counts as locked.
- (BOOL)_shouldCreateContextAsSecure { return YES; }
@end

#pragma mark - Controller

typedef NS_ENUM(NSInteger, GLDState) { GLDIdle, GLDSliding, GLDUnlocking };

@implementation GLDSlideController {
	__weak CSCoverSheetViewController *_coverSheet;
	GLDSlideGesture *_gesture;
	GLDSlideTouchWatcher *_watcher;
	NSUInteger _hold;          // changes on every touch and release
	UIVisualEffectView *_blur;
	GLDShimmerView *_textView;
	GLDState _state;
	NSUInteger _attempt;       // makes timers from an earlier slide do nothing
	CGFloat _offset;
	BOOL _refreshQueued, _lookChanged;
	BOOL _leaving;             // unlocked, but the lock screen is still on its way out
	NSHashTable<UIView *> *_hiddenViews;
	GLDFadeWindow *_fadeWindow;
	CFTimeInterval _fadeUntil;
	BOOL _swipeActive, _swipeIsOurs, _swipeDone;
	BOOL _slideFailed;         // iOS ignored a slide: give swipe up back to iOS
	UIColor *_shownColor;

	BOOL _enabled, _chevron, _hidesHint, _hidesDots;
	GLDSwipeUp _swipeUp;
	NSString *_text;
	GLDAppearance _appearance;
}

+ (instancetype)shared {
	static GLDSlideController *shared;
	static dispatch_once_t once;
	dispatch_once(&once, ^{ shared = [self new]; });
	return shared;
}

#pragma mark Settings

static id GLDCopyPref(CFStringRef key, CFStringRef domain, Class type) {
	id value = CFBridgingRelease(CFPreferencesCopyAppValue(key, domain));
	return [value isKindOfClass:type] ? value : nil;
}

// First run only: take over the look settings from Slyd or Slyd13. Its
// "Disable home button" and "Disable swipe up" settings are left behind on purpose.
static void GLDMigrate(void) {
	if (GLDCopyPref(CFSTR("Migrated"), GLD_DOMAIN, NSNumber.class)) return;
	NSDictionary *types = @{@"Text": NSString.class, @"ShowChevron": NSNumber.class, @"Appearance": NSNumber.class};
	NSDictionary *file = [NSDictionary dictionaryWithContentsOfFile:@"/var/jb/var/mobile/Library/Preferences/me.nepeta.slyd.plist"];
	for (NSString *key in types) {
		CFStringRef name = (__bridge CFStringRef)key;
		if (GLDCopyPref(name, GLD_DOMAIN, types[key])) continue;
		id old = GLDCopyPref(name, GLD_OLD_DOMAIN, types[key]) ?: file[key];
		if ([old isKindOfClass:types[key]]) CFPreferencesSetAppValue(name, (__bridge CFPropertyListRef)old, GLD_DOMAIN);
	}
	CFPreferencesSetAppValue(CFSTR("Migrated"), kCFBooleanTrue, GLD_DOMAIN);
	CFPreferencesAppSynchronize(GLD_DOMAIN);
}

- (void)loadPreferences {
	CFPreferencesAppSynchronize(GLD_DOMAIN);
	GLDMigrate();
	NSNumber *enabled = GLDCopyPref(CFSTR("Enabled"), GLD_DOMAIN, NSNumber.class);
	_enabled = enabled ? enabled.boolValue : YES;
	_chevron = [GLDCopyPref(CFSTR("ShowChevron"), GLD_DOMAIN, NSNumber.class) boolValue];
	NSNumber *hidesHint = GLDCopyPref(CFSTR("HideHomeHint"), GLD_DOMAIN, NSNumber.class);
	_hidesHint = hidesHint ? hidesHint.boolValue : YES;
	NSNumber *hidesDots = GLDCopyPref(CFSTR("HidePageDots"), GLD_DOMAIN, NSNumber.class);
	_hidesDots = hidesDots ? hidesDots.boolValue : YES;
	NSNumber *swipeUp = GLDCopyPref(CFSTR("SwipeUp"), GLD_DOMAIN, NSNumber.class);
	_swipeUp = swipeUp ? swipeUp.integerValue : GLDSwipeUpControlCenter;
	_appearance = [GLDCopyPref(CFSTR("Appearance"), GLD_DOMAIN, NSNumber.class) integerValue];
	_text = GLDCopyPref(CFSTR("Text"), GLD_DOMAIN, NSString.class) ?: @"";
	if (!_enabled) [self reset];
	_lookChanged = YES;
	[self setNeedsRefresh];
}

#pragma mark State of the lock screen

- (CSCoverSheetView *)view {
	return (CSCoverSheetView *)_coverSheet.viewIfLoaded;
}

- (SBLockScreenManager *)manager {
	// Never create it: iOS builds the lock screen while this object is still being made.
	Class manager = NSClassFromString(@"SBLockScreenManager");
	return [manager respondsToSelector:@selector(sharedInstanceIfExists)] ? [manager sharedInstanceIfExists] : [manager sharedInstance];
}

// NO when the same screen is pulled down as Notification Center.
- (BOOL)isLocked {
	SBLockScreenManager *manager = self.manager;
	return [manager respondsToSelector:@selector(isUILocked)] && manager.isUILocked;
}

- (BOOL)isPasscodeVisible {
	CSCoverSheetViewController *coverSheet = _coverSheet;
	if ([coverSheet respondsToSelector:@selector(isPasscodeLockVisible)] && coverSheet.isPasscodeLockVisible) return YES;
	SBLockScreenManager *manager = self.manager;
	return [manager respondsToSelector:@selector(_isPasscodeVisible)] && manager._isPasscodeVisible;
}

// NO on the camera page, or while a page is still moving.
- (BOOL)isOnMainPage {
	CSCoverSheetView *view = self.view;
	if (![view respondsToSelector:@selector(scrollView)] || ![view respondsToSelector:@selector(_indexOfMainPage)]) return YES;
	UIScrollView *pages = view.scrollView;
	CGFloat width = pages.bounds.size.width;
	return !pages || width <= 0 || fabs(pages.contentOffset.x - view._indexOfMainPage * width) < 2;
}

#pragma mark Setup

- (void)attachTo:(CSCoverSheetViewController *)coverSheet {
	if (!coverSheet.viewIfLoaded || (_coverSheet == coverSheet && _gesture.view == coverSheet.view)) return;
	[self reset];
	_coverSheet = coverSheet;

	[_gesture.view removeGestureRecognizer:_gesture];
	_gesture = [[GLDSlideGesture alloc] initWithTarget:self action:@selector(slide:)];
	_gesture.delegate = self;
	_gesture.maximumNumberOfTouches = 1;
	[coverSheet.view addGestureRecognizer:_gesture];

	[_watcher.view removeGestureRecognizer:_watcher];
	_watcher = [[GLDSlideTouchWatcher alloc] initWithTarget:nil action:NULL];
	_watcher.cancelsTouchesInView = NO;
	_watcher.delaysTouchesEnded = NO;
	[coverSheet.view addGestureRecognizer:_watcher];
	[self setNeedsRefresh];
}

// Always runs on the next turn of the main queue. Hooks can fire in the middle of
// iOS setting up or laying out the lock screen, which is a bad time to ask questions.
- (void)setNeedsRefresh {
	if (_refreshQueued) return;
	_refreshQueued = YES;
	dispatch_async(dispatch_get_main_queue(), ^{
		self->_refreshQueued = NO;
		[self refresh];
	});
}

- (void)refresh {
	CSCoverSheetView *view = self.view;
	if (!view || _leaving) return;
	_gesture.enabled = _enabled;
	_watcher.enabled = _enabled;

	BOOL locked = _enabled && self.isLocked;
	BOOL showsText = locked && (_text.length || _chevron);

	UIView *page = [view respondsToSelector:@selector(mainPageView)] ? view.mainPageView : nil;
	if (showsText && page) {
		if (!_textView) _textView = [GLDShimmerView new];
		if (_textView.superview != page) [page insertSubview:_textView atIndex:0];
		_textView.frame = CGRectMake(0, page.bounds.size.height - 105, page.bounds.size.width, 60);
		UIColor *color = self.textColor;
		if (_lookChanged || ![color isEqual:_shownColor]) [_textView setText:_text chevron:_chevron color:color];
		_lookChanged = NO;
		_shownColor = color;
		_textView.hidden = NO;
	} else {
		_textView.hidden = YES;
	}

	// "Press home to unlock" on phones with a Home button, "Swipe up to unlock" on the rest.
	BOOL hidesHint = locked && (_hidesHint || showsText);
	CSFixedFooterView *footer = [view respondsToSelector:@selector(fixedFooterView)] ? view.fixedFooterView : nil;
	if ([footer respondsToSelector:@selector(callToActionShakeView)]) [self hide:hidesHint view:footer.callToActionShakeView];
	if ([footer respondsToSelector:@selector(pageControl)]) [self hide:locked && _hidesDots view:footer.pageControl];
	CSTeachableMomentsContainerView *teach = [view respondsToSelector:@selector(teachableMomentsContainerView)] ? view.teachableMomentsContainerView : nil;
	if ([teach respondsToSelector:@selector(callToActionLabelContainerView)]) [self hide:hidesHint view:teach.callToActionLabelContainerView];
}

// Only ever shows a view again if it was Glide15 that hid it.
- (void)hide:(BOOL)hide view:(UIView *)view {
	if (!view) return;
	if (!_hiddenViews) _hiddenViews = [NSHashTable weakObjectsHashTable];
	if (hide) {
		view.hidden = YES;
		[_hiddenViews addObject:view];
	} else if ([_hiddenViews containsObject:view]) {
		view.hidden = NO;
		[_hiddenViews removeObject:view];
	}
}

- (UIColor *)textColor {
	if (_appearance == GLDAppearanceLight) return UIColor.whiteColor;
	if (_appearance == GLDAppearanceDark) return UIColor.blackColor;
	CSCoverSheetViewController *coverSheet = _coverSheet;
	if ([coverSheet respondsToSelector:@selector(legibilitySettings)]) {
		_UILegibilitySettings *legibility = coverSheet.legibilitySettings;
		if ([legibility respondsToSelector:@selector(primaryColor)] && legibility.primaryColor) return legibility.primaryColor;
	}
	return UIColor.whiteColor;
}

#pragma mark Keeping the display on

// iOS only restarts the lock screen's display timer for some touches. Here every
// touch does: it can't run out under a finger, and starts afresh on release.
- (void)fingerDown {
	[self keepAwakeWhileHeld:++_hold];
}

- (void)fingerUp {
	_hold++;
	[self restartDisplayTimer];
}

- (void)keepAwakeWhileHeld:(NSUInteger)hold {
	if (hold != _hold) return;
	[self restartDisplayTimer];
	__weak typeof(self) weakSelf = self;
	dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 2 * NSEC_PER_SEC), dispatch_get_main_queue(), ^{
		[weakSelf keepAwakeWhileHeld:hold];
	});
}

- (void)restartDisplayTimer {
	if (!_enabled || !self.isLocked || self.isPasscodeVisible) return;
	SBIdleTimerGlobalCoordinator *timer = [NSClassFromString(@"SBIdleTimerGlobalCoordinator") sharedInstance];
	if ([timer respondsToSelector:@selector(resetIdleTimerForReason:)]) [timer resetIdleTimerForReason:@"Glide15"];
	else if ([timer respondsToSelector:@selector(resetIdleTimer)]) [timer resetIdleTimer];
}

#pragma mark Deciding which touches are ours

- (BOOL)gestureRecognizer:(UIGestureRecognizer *)gesture shouldReceiveTouch:(UITouch *)touch {
	if (!_enabled || _state != GLDIdle || !self.isLocked || self.isPasscodeVisible || !self.isOnMainPage) return NO;

	CSCoverSheetView *view = self.view;
	UIView *modal = [view respondsToSelector:@selector(modalPresentationView)] ? view.modalPresentationView : nil;
	for (UIView *hit = touch.view; hit && hit != view; hit = hit.superview) {
		// Alarms, passcode and other full screen alerts.
		if (hit == modal) return NO;
		// Sliders, and the scrubber in the music player.
		if ([hit isKindOfClass:UISlider.class]) return NO;
		NSString *name = NSStringFromClass(hit.class);
		if ([name containsString:@"Slider"] || [name containsString:@"NowPlayingTimeControl"]) return NO;
		// Notifications keep their own swipes.
		if ([name containsString:@"NotificationListCell"] || [name containsString:@"ShortLook"] ||
		    [name containsString:@"LongLook"] || [name containsString:@"SummaryPlatter"]) return NO;
	}
	return YES;
}

- (BOOL)gestureRecognizerShouldBegin:(UIPanGestureRecognizer *)gesture {
	if (_state != GLDIdle || !self.isLocked || self.isPasscodeVisible || !self.isOnMainPage) return NO;
	CGPoint movement = [gesture velocityInView:gesture.view];
	if (movement.x == 0 && movement.y == 0) movement = [gesture translationInView:gesture.view];
	return GLDShouldBegin(movement.x, movement.y);
}

// Paging and list scrolling wait until we know it is not a slide. For any other
// direction we give up at the very first movement, so the camera, scrolling and
// Control Center feel the same as stock. It also keeps Today View from opening.
- (BOOL)gestureRecognizer:(UIGestureRecognizer *)gesture shouldBeRequiredToFailByGestureRecognizer:(UIGestureRecognizer *)other {
	UIView *view = other.view;
	return [view isKindOfClass:UIScrollView.class] && ((UIScrollView *)view).panGestureRecognizer == other;
}

#pragma mark Moving the lock screen

// Shifting sublayerTransform moves what is inside a view without touching the
// frames that iOS lays out, so there is nothing for its layout code to fight.
- (NSArray<CALayer *> *)movingLayers {
	CSCoverSheetView *view = self.view;
	NSMutableArray<UIView *> *views = [NSMutableArray new];
	#define ADD(name) if ([view respondsToSelector:@selector(name)] && view.name) [views addObject:view.name]
	ADD(mainPageView);
	ADD(dateView);
	ADD(proudLockContainerView);
	ADD(quickActionsView);
	ADD(teachableMomentsContainerView);
	ADD(fixedFooterView);
	#undef ADD
	NSMutableArray<CALayer *> *layers = [NSMutableArray new];
	for (UIView *candidate in views) {
		BOOL nested = NO;   // would move twice
		for (UIView *other in views) nested |= other != candidate && [candidate isDescendantOfView:other];
		if (!nested) [layers addObject:candidate.layer];
	}
	return layers;
}

- (void)moveTo:(CGFloat)x duration:(NSTimeInterval)duration completion:(dispatch_block_t)completion {
	CATransform3D target = CATransform3DMakeTranslation(x, 0, 0);
	[CATransaction begin];
	[CATransaction setDisableActions:YES];
	if (completion) [CATransaction setCompletionBlock:completion];
	for (CALayer *layer in self.movingLayers) {
		if (duration > 0) {
			CABasicAnimation *move = [CABasicAnimation animationWithKeyPath:@"sublayerTransform"];
			CALayer *shown = layer.presentationLayer ?: layer;
			move.fromValue = [NSValue valueWithCATransform3D:shown.sublayerTransform];
			move.toValue = [NSValue valueWithCATransform3D:target];
			move.duration = duration;
			move.timingFunction = [CAMediaTimingFunction functionWithName:kCAMediaTimingFunctionEaseOut];
			[layer addAnimation:move forKey:kSlideKey];
		} else {
			[layer removeAnimationForKey:kSlideKey];
		}
		layer.sublayerTransform = target;
	}
	[CATransaction commit];
	_offset = x;

	CGFloat blur = GLDBlurAmount(x, self.view.bounds.size.width);
	if (duration > 0) [UIView animateWithDuration:duration animations:^{ self->_blur.alpha = blur; }];
	else _blur.alpha = blur;
}

- (void)showBlur {
	CSCoverSheetView *view = self.view;
	if (!_blur) {
		_blur = [[UIVisualEffectView alloc] initWithEffect:[UIBlurEffect effectWithStyle:UIBlurEffectStyleDark]];
		_blur.userInteractionEnabled = NO;
	}
	_blur.frame = view.bounds;
	_blur.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
	_blur.alpha = 0;
	UIView *background = [view respondsToSelector:@selector(backgroundView)] ? view.backgroundView : nil;
	if (background && background.superview == view) [view insertSubview:_blur aboveSubview:background];
	else [view insertSubview:_blur atIndex:0];
}

- (void)reset {
	_attempt++;
	_state = GLDIdle;
	if (_offset != 0) [self moveTo:0 duration:0 completion:nil];
	[_blur removeFromSuperview];
}

// The passcode screen covers everything now, so put the lock screen back underneath
// it. Cancel then returns to a normal lock screen.
- (void)resetBehindPasscode {
	CGFloat blur = _blur.alpha;
	[self moveTo:0 duration:0 completion:nil];
	_state = GLDIdle;
	NSUInteger attempt = ++_attempt;
	_blur.alpha = blur;
	[UIView animateWithDuration:0.3 animations:^{ self->_blur.alpha = 0; } completion:^(BOOL finished) {
		if (self->_attempt == attempt) [self->_blur removeFromSuperview];
	}];
}

- (void)slideBack {
	NSUInteger attempt = ++_attempt;
	__weak typeof(self) weakSelf = self;
	[self moveTo:0 duration:0.25 completion:^{
		GLDSlideController *me = weakSelf;
		if (me && me->_attempt == attempt) [me reset];
	}];
	// Take new slides straight away, even while this one is still settling.
	_state = GLDIdle;
}

#pragma mark The slide

- (void)slide:(UIPanGestureRecognizer *)gesture {
	CSCoverSheetView *view = self.view;
	CGFloat width = view.bounds.size.width;
	CGFloat distance = MAX(0, [gesture translationInView:view].x);

	switch (gesture.state) {
		case UIGestureRecognizerStateBegan:
			[self reset];
			_state = GLDSliding;
			[self showBlur];
			[self moveTo:distance duration:0 completion:nil];
			break;
		case UIGestureRecognizerStateChanged:
			if (_state == GLDSliding) [self moveTo:distance duration:0 completion:nil];
			break;
		case UIGestureRecognizerStateEnded:
			if (_state != GLDSliding) break;
			if (GLDShouldUnlock(distance, [gesture velocityInView:view].x, width)) [self unlock];
			else [self slideBack];
			break;
		default:
			if (_state == GLDSliding) [self slideBack];
			break;
	}
}

- (void)after:(NSTimeInterval)delay attempt:(NSUInteger)attempt do:(void (^)(GLDSlideController *me))block {
	__weak typeof(self) weakSelf = self;
	dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(delay * NSEC_PER_SEC)), dispatch_get_main_queue(), ^{
		GLDSlideController *me = weakSelf;
		if (me && me->_attempt == attempt) block(me);
	});
}

#pragma mark Leaving

// Leave everything hidden until the lock screen has gone, or it would flash back.
- (void)lockedChanged:(BOOL)locked {
	_leaving = !locked;
	[self setNeedsRefresh];
}

- (void)coverSheetChanged {
	_leaving = NO;
	[self reset];
	_fadeUntil = 0;
	_slideFailed = NO;
	[self setNeedsRefresh];
}

- (BOOL)shouldFadeOut {
	return _enabled && CACurrentMediaTime() < _fadeUntil;
}

// iOS slides the lock screen up and away. After a slide to the right that looks
// wrong, so it is dismissed without animation behind a picture that fades out.
- (void)fadeOut {
	UIWindowScene *scene = self.view.window.windowScene;
	if (_fadeWindow || !scene) return;
	UIView *picture = [UIScreen.mainScreen snapshotViewAfterScreenUpdates:NO];
	if (!picture) return;
	GLDFadeWindow *window = [[GLDFadeWindow alloc] initWithWindowScene:scene];
	window.windowLevel = UIWindowLevelAlert + 1000;
	window.userInteractionEnabled = NO;
	[window addSubview:picture];
	window.hidden = NO;
	_fadeWindow = window;
	[UIView animateWithDuration:0.3 animations:^{ window.alpha = 0; } completion:^(BOOL finished) {
		window.hidden = YES;
		self->_fadeWindow = nil;
	}];
}

#pragma mark Swipe up, on phones without a Home button

// Decided once, when the finger starts, so iOS never sees half a gesture.
- (BOOL)handlesSwipeUp:(UIPanGestureRecognizer *)gesture {
	UIGestureRecognizerState state = gesture.state;
	if (!_swipeActive) {
		_swipeActive = YES;
		_swipeDone = NO;
		_swipeIsOurs = _enabled && _swipeUp != GLDSwipeUpNormal && !_slideFailed && _gesture.view &&
			self.isLocked && !self.isPasscodeVisible && self.isOnMainPage;
	}
	BOOL ours = _swipeIsOurs;
	BOOL over = state != UIGestureRecognizerStateBegan && state != UIGestureRecognizerStateChanged;
	if (over) _swipeActive = NO;
	if (!ours || _swipeDone || _swipeUp != GLDSwipeUpControlCenter) return ours;
	if (state == UIGestureRecognizerStateCancelled || state == UIGestureRecognizerStateFailed) return ours;
	if ([gesture translationInView:self.view].y < -30) {
		_swipeDone = YES;
		dispatch_async(dispatch_get_main_queue(), ^{ [self openControlCenter]; });
	}
	return ours;
}

- (void)openControlCenter {
	SBControlCenterController *center = [NSClassFromString(@"SBControlCenterController") sharedInstance];
	if ([center respondsToSelector:@selector(isVisible)] && center.isVisible) return;
	if ([center respondsToSelector:@selector(allowShowTransition)] && !center.allowShowTransition) return;
	if ([center respondsToSelector:@selector(presentAnimated:)]) [center presentAnimated:YES];
}

#pragma mark Unlocking

- (void)unlock {
	_state = GLDUnlocking;
	NSUInteger attempt = ++_attempt;
	_fadeUntil = CACurrentMediaTime() + 30;    // long enough to type a passcode
	[self moveTo:self.view.bounds.size.width duration:0.2 completion:nil];

	// Ask iOS to unlock, exactly as its own lock screen does. iOS decides what
	// happens next: straight in, or the passcode first.
	[self after:0.12 attempt:attempt do:^(GLDSlideController *me) {
		SBLockScreenManager *manager = me.manager;
		if ([manager respondsToSelector:@selector(lockScreenViewControllerRequestsUnlock)]) [manager lockScreenViewControllerRequestsUnlock];
		else [me unlockFallback];
	}];
	[self after:0.9 attempt:attempt do:^(GLDSlideController *me) {
		if (!me.isLocked) return;                             // on its way out
		if (me.isPasscodeVisible) { [me resetBehindPasscode]; return; }
		SBLockScreenManager *manager = me.manager;
		if ([manager respondsToSelector:@selector(isUIUnlocking)] && manager.isUIUnlocking) return;
		[me unlockFallback];
	}];
	// Whatever happened, the lock screen never stays pushed aside.
	[self after:2 attempt:attempt do:^(GLDSlideController *me) {
		if (me.isLocked && !me.isPasscodeVisible) {
			me->_slideFailed = YES;
			me->_fadeUntil = 0;
			[me slideBack];
		}
		else [me reset];
	}];
}

- (void)unlockFallback {
	SBLockScreenManager *manager = self.manager;
	if ([manager respondsToSelector:@selector(unlockUIFromSource:withOptions:)]) [manager unlockUIFromSource:17 withOptions:nil];
}

@end
