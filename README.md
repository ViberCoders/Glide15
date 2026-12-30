<p align="center"><img src="Prefs/Resources/icon-large.png" width="96" alt="Glide15 icon"></p>

<h1 align="center">Glide15</h1>

Slide to unlock for iOS 15 on rootless jailbreaks (Dopamine). Swipe left to right on the lock screen, the iOS 9 way.

Nothing else changes: the Home button and Touch ID still unlock, the camera still opens from the right, and notifications and Control Center behave as they do on stock iOS 15. It replaces the left to right swipe that used to open Today View, and on phones without a Home button you choose what swiping up does.

Touching the lock screen also keeps it awake: the display timer starts over each time you let go, even on phones without tap to wake.

Inspired by [Slyd](https://github.com/s8ngyu/Slyd) by Nepeta.

## Settings

| Setting | Default |
| --- | --- |
| Enabled | On |
| Appearance (text colour) | Automatic |
| Show the chevron | Off |
| Hide unlock hint ("Press home" / "Swipe up") | On |
| Hide page dots and camera | On |
| Swipe up (no Home button): Normal, None, Control Center | Control Center |
| Text | Empty |

Everything applies straight away. Look settings from Slyd or Slyd13 carry over the first time Glide15 runs.

## Build

With [Theos](https://theos.dev) and the iPhoneOS15.6 SDK:

    make package

Linux builds arm64 only (iPhone 6s to iPhone X). A Mac with Xcode also builds arm64e, for the iPhone XS and later. The arm64e build is untested.

## Test without a phone

    pip install unicorn lief
    python3 tests/test_glide15.py .theos/obj/Glide15.dylib

This runs the compiled arm64 dylib in an emulator against a mock lock screen.

## How it works

Slyd watched the lock screen scroll to Today View, which was a page to the left of the main one. On iOS 14 and later that page is gone, so Glide15 adds its own swipe gesture instead, moves the lock screen with your finger, then asks `SBLockScreenManager` to unlock.

iOS normally slides the lock screen up after unlocking. After a slide, Glide15 dismisses it without animation and fades a snapshot out instead.

The Home button, biometrics and passcode are never blocked. If iOS ever ignores a slide, swipe up goes back to normal so there is always a way in, and the lock screen is always put back within about two seconds if iOS does not unlock.

## License

MIT. See LICENSE.
