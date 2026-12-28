// Shared between the tweak and its settings page.
#import <Foundation/Foundation.h>

#define GLD_DOMAIN     CFSTR("com.0utlier.glide15")
#define GLD_OLD_DOMAIN CFSTR("me.nepeta.slyd")            // Slyd and Slyd13
#define GLD_CHANGED    CFSTR("com.0utlier.glide15/ReloadPrefs")

typedef NS_ENUM(NSInteger, GLDSwipeUp) {
	GLDSwipeUpNormal = 0,          // unlock, as iOS does
	GLDSwipeUpNone = 1,
	GLDSwipeUpControlCenter = 2,   // default
};

typedef NS_ENUM(NSInteger, GLDAppearance) {
	GLDAppearanceAutomatic = 0,   // follow the clock's colour
	GLDAppearanceLight = 1,       // white text
	GLDAppearanceDark = 2,        // black text
};
