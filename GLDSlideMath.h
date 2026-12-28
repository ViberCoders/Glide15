// The decisions behind the slide, in plain C so they can be tested on any computer.
#pragma once
#include <math.h>
#include <stdbool.h>

// Only a mostly horizontal, left to right movement starts a slide. Everything
// else (the camera swipe, scrolling, Control Center) is left to iOS.
static inline bool GLDShouldBegin(double dx, double dy) {
	return dx > 0 && dx > fabs(dy) * 1.2;
}

// Unlock when the finger is past halfway, or a quick flick would carry it there.
static inline bool GLDShouldUnlock(double distance, double velocity, double width) {
	if (width <= 0 || distance < 30) return false;
	if (velocity < -150) return false;            // pulled back: changed their mind
	return distance + velocity * 0.18 >= width * 0.5;
}

// The background blurs quickly at first, then settles.
static inline double GLDBlurAmount(double distance, double width) {
	if (width <= 0) return 0;
	double p = fmin(fmax(distance / width, 0), 1);
	return 1 - (1 - p) * (1 - p);
}
