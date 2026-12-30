#import <Preferences/PSListController.h>
#import <Preferences/PSSpecifier.h>
#import <spawn.h>
#import <unistd.h>
#import "../GLDShared.h"
#import "../GLDShimmerView.h"

extern char **environ;

@interface GLDRootListController : PSListController
@end

@implementation GLDRootListController

- (NSArray *)specifiers {
	if (!_specifiers) {
		_specifiers = [self loadSpecifiersFromPlistName:@"Root" target:self];
		NSString *version = [[NSBundle bundleForClass:self.class] objectForInfoDictionaryKey:@"CFBundleShortVersionString"];
		for (PSSpecifier *specifier in _specifiers) {
			if (![specifier.identifier isEqualToString:@"About"]) continue;
			[specifier setProperty:[NSString stringWithFormat:@"Inspired by Nepeta\nVersion %@", version] forKey:@"footerText"];
		}
	}
	return _specifiers;
}

- (void)viewDidLoad {
	[super viewDidLoad];
	self.navigationItem.titleView = [self titleWithIcon];

	// The shining "slide to unlock" that Slyd had at the top of its page.
	GLDShimmerView *header = [[GLDShimmerView alloc] initWithFrame:CGRectMake(0, 0, self.view.bounds.size.width, 110)];
	header.autoresizingMask = UIViewAutoresizingFlexibleWidth;
	[header setText:@"slide to unlock" chevron:YES color:UIColor.labelColor];
	self.table.tableHeaderView = header;
	self.table.keyboardDismissMode = UIScrollViewKeyboardDismissModeOnDrag;
}

- (UIView *)titleWithIcon {
	UIImage *image = [UIImage imageNamed:@"icon" inBundle:[NSBundle bundleForClass:self.class] compatibleWithTraitCollection:nil];
	UIImageView *icon = [[UIImageView alloc] initWithImage:image];
	icon.contentMode = UIViewContentModeScaleAspectFit;
	[icon.widthAnchor constraintEqualToConstant:26].active = YES;
	[icon.heightAnchor constraintEqualToConstant:26].active = YES;

	UILabel *name = [UILabel new];
	name.text = @"Glide15";
	name.font = [UIFont systemFontOfSize:17 weight:UIFontWeightSemibold];

	UIStackView *title = [[UIStackView alloc] initWithArrangedSubviews:@[icon, name]];
	title.spacing = 8;
	title.alignment = UIStackViewAlignmentCenter;
	return title;
}

- (id)readPreferenceValue:(PSSpecifier *)specifier {
	NSString *key = [specifier propertyForKey:@"key"];
	if (!key) return nil;
	CFPreferencesAppSynchronize(GLD_DOMAIN);
	id value = CFBridgingRelease(CFPreferencesCopyAppValue((__bridge CFStringRef)key, GLD_DOMAIN));
	return value ?: [specifier propertyForKey:@"default"];
}

- (void)setPreferenceValue:(id)value specifier:(PSSpecifier *)specifier {
	NSString *key = [specifier propertyForKey:@"key"];
	if (!key) return;
	CFPreferencesSetAppValue((__bridge CFStringRef)key, (__bridge CFPropertyListRef)value, GLD_DOMAIN);
	CFPreferencesAppSynchronize(GLD_DOMAIN);
	CFNotificationCenterPostNotification(CFNotificationCenterGetDarwinNotifyCenter(), GLD_CHANGED, NULL, NULL, YES);
}

- (void)_returnKeyPressed:(id)sender {
	[self.view endEditing:YES];
}

- (void)resetPrefs:(id)sender {
	for (NSString *key in @[@"Enabled", @"Appearance", @"ShowChevron", @"HideHomeHint", @"HidePageDots", @"SwipeUp", @"Text"]) {
		CFPreferencesSetAppValue((__bridge CFStringRef)key, NULL, GLD_DOMAIN);
	}
	CFPreferencesAppSynchronize(GLD_DOMAIN);
	[self respring:sender];
}

- (void)respring:(id)sender {
	[self.view endEditing:YES];
	const char *sbreload[] = {"/var/jb/usr/bin/sbreload", NULL};
	const char *killall[] = {"/var/jb/usr/bin/killall", "-9", "SpringBoard", NULL};
	const char **command = access(sbreload[0], X_OK) == 0 ? sbreload : killall;
	pid_t pid;
	posix_spawn(&pid, command[0], NULL, NULL, (char *const *)command, environ);
}

@end
