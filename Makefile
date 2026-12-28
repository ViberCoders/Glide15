export THEOS_PACKAGE_SCHEME = rootless
export TARGET = iphone:clang:15.6:15.0
# arm64 covers A8 to A11 (iPhone 6s to X). Phones from the XS on need an arm64e
# slice that iOS 14 and later accept, and only Xcode's compiler on a Mac makes one.
ifeq ($(shell uname -s),Darwin)
export ARCHS = arm64 arm64e
else
export ARCHS = arm64
endif
export FINALPACKAGE ?= 1
INSTALL_TARGET_PROCESSES = SpringBoard

include $(THEOS)/makefiles/common.mk

SUBPROJECTS += Tweak Prefs

include $(THEOS_MAKE_PATH)/aggregate.mk
