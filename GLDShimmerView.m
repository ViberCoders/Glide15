#import "GLDShimmerView.h"

static NSString *const kShine = @"GLDShine";

@implementation GLDShimmerView {
	UILabel *_label;
	CAGradientLayer *_shine;
}

- (instancetype)initWithFrame:(CGRect)frame {
	if ((self = [super initWithFrame:frame])) {
		self.userInteractionEnabled = NO;

		_label = [UILabel new];
		_label.textAlignment = NSTextAlignmentCenter;
		_label.adjustsFontSizeToFitWidth = YES;
		_label.minimumScaleFactor = 0.5;
		[self addSubview:_label];

		// The gradient is a mask: the text is dim except where the bright band is.
		id dim = (id)[UIColor colorWithWhite:0 alpha:0.45].CGColor;
		id lit = (id)[UIColor colorWithWhite:0 alpha:1].CGColor;
		_shine = [CAGradientLayer layer];
		_shine.colors = @[dim, lit, dim];
		_shine.startPoint = CGPointMake(0, 0.5);
		_shine.endPoint = CGPointMake(1, 0.5);
		_shine.locations = @[@(-0.4), @(-0.2), @0];
		_label.layer.mask = _shine;
	}
	return self;
}

- (void)setText:(NSString *)text chevron:(BOOL)chevron color:(UIColor *)color {
	UIFont *font = [UIFont systemFontOfSize:25 weight:UIFontWeightLight];
	NSMutableAttributedString *string = [NSMutableAttributedString new];
	if (chevron) {
		UIImageSymbolConfiguration *size = [UIImageSymbolConfiguration configurationWithPointSize:20 weight:UIImageSymbolWeightLight];
		NSTextAttachment *arrow = [NSTextAttachment new];
		arrow.image = [[UIImage systemImageNamed:@"chevron.right" withConfiguration:size] imageWithRenderingMode:UIImageRenderingModeAlwaysTemplate];
		[string appendAttributedString:[NSAttributedString attributedStringWithAttachment:arrow]];
		if (text.length) [string appendAttributedString:[[NSAttributedString alloc] initWithString:@"  "]];
	}
	if (text.length) [string appendAttributedString:[[NSAttributedString alloc] initWithString:text]];
	[string addAttributes:@{NSFontAttributeName: font, NSForegroundColorAttributeName: color ?: UIColor.whiteColor}
	                range:NSMakeRange(0, string.length)];
	_label.attributedText = string;
	[self setNeedsLayout];
}

- (void)layoutSubviews {
	[super layoutSubviews];
	_label.frame = CGRectInset(self.bounds, 20, 0);
	[CATransaction begin];
	[CATransaction setDisableActions:YES];
	_shine.frame = _label.bounds;
	[CATransaction commit];
	[self animate];
}

- (void)didMoveToWindow {
	[super didMoveToWindow];
	[self animate];
}

- (void)animate {
	if (!self.window || self.hidden) {
		[_shine removeAnimationForKey:kShine];
		return;
	}
	if ([_shine animationForKey:kShine]) return;
	CABasicAnimation *move = [CABasicAnimation animationWithKeyPath:@"locations"];
	move.fromValue = @[@(-0.4), @(-0.2), @0];
	move.toValue = @[@1, @(1.2), @(1.4)];
	move.duration = 2.5;
	move.repeatCount = HUGE_VALF;
	move.removedOnCompletion = NO;
	[_shine addAnimation:move forKey:kShine];
}

- (void)setHidden:(BOOL)hidden {
	[super setHidden:hidden];
	[self animate];
}

@end
