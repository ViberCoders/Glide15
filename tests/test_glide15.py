import sys, math
from emu import *

DYLIB = sys.argv[1]
SUPER = {'UIScrollView': 'UIView', 'UISlider': 'UIControl', 'UIControl': 'UIView', 'CSScrollView': 'UIScrollView'}
def kind(c, k):
    while c:
        if c == k: return True
        c = SUPER.get(c)
    return k == 'NSObject'

class Layer(Obj):
    cls = 'CALayer'
    def __init__(s): s.t = (1., 0, 0, 0, 0, 1., 0, 0, 0, 0, 1., 0, 0., 0, 0, 1.); s.anims = {}
class View(Obj):
    def __init__(s, cls='UIView', frame=(0., 0., 320., 568.), sup=None, **k):
        s.cls = cls; s.frame = frame; s.subs = []; s.sup = None; s.layer = Layer(); s.hidden = False; s.alpha = 1.0; s.p = k; s.gest = []
        if sup: sup.add(s)
    def add(s, v, i=None):
        if v.sup: v.sup.subs.remove(v)
        s.subs.insert(len(s.subs) if i is None else i, v); v.sup = s
class Rec(Obj): pass

class World(Emu):
    """A locked iPhone SE. `gone` lists selectors to pretend iOS 15 does not have."""
    def __init__(s, prefs=None, old=None, passcode=False, gone=(), broken=()):
        super().__init__(DYLIB)
        s.hooks = {}; s.cfstr = {}; s.keep = []; s.prefs = {'com.0utlier.glide15': dict(prefs or {}), 'me.nepeta.slyd': dict(old or {})}
        s.gone = set(gone); s.broken = set(broken); s.passcode = passcode; s.locked = True; s.passvis = False; s.unlocks = []; s.commit = None
        s.sync = False
        v = s.view = View('CSCoverSheetView')
        s.bg = View('SBUIBackgroundView', sup=v); s.scroll = View('CSScrollView', sup=v); s.offset = 0.0
        s.page = View('CSMainPageView', sup=s.scroll); s.list = View('NCNotificationListView', sup=s.page)
        s.cell = View('NCNotificationListCell', sup=s.list); s.short = View('NCNotificationShortLookView', sup=s.cell)
        s.slider = View('MRUNowPlayingVolumeSlider', sup=s.page)
        s.date = View('SBFLockScreenDateView', sup=v); s.footer = View('CSFixedFooterView', sup=v); s.shake = View('CSShakableView', sup=s.footer); s.dots = View('CSPageControl', sup=s.footer)
        s.teach = View('CSTeachableMomentsContainerView', sup=v); s.swipehint = View('UIView', sup=s.teach); s.cc = Rec(); s.cc.cls = 'SBControlCenterController'; s.ccopen = 0; s.ccallowed = 1; s.windows = []
        s.modal = View('CSModalPresentationView', sup=v); s.alarm = View('UIButton', sup=s.modal)
        v.p = dict(scrollView=s.scroll, mainPageView=s.page, dateView=s.date, proudLockContainerView=None, quickActionsView=None,
                   teachableMomentsContainerView=s.teach, fixedFooterView=s.footer, modalPresentationView=s.modal, backgroundView=s.bg)
        s.vc = Rec(); s.vc.cls = 'CSCoverSheetViewController'; s.mgr = Rec(); s.mgr.cls = 'SBLockScreenManager'
        s.pan = Rec(); s.pan.cls = 'UIScrollViewPanGestureRecognizer'; s.pan.view = s.scroll
        s.gesture = s.watcher = None; s.pokes = []; s.tx = s.vx = s.vy = 0.0; s.state = 0
        for i in [x for x in s.b.sections if x.name == '__mod_init_func']:
            for k in range(i.size // 8): s.call(s.r64(BASE + i.virtual_address + 8 * k))
        s.hook('CSCoverSheetViewController', 'viewDidLoad', s.vc)
        s.hook('CSCoverSheetViewController', 'viewWillAppear:', s.vc, 0)
        s.runlater(.01)
    def hook(s, c, sel, me, *a):
        n = len(s.log); s.inhook = True; s.call(s.hooks[(c, sel)], me, 0, *a); s.inhook = False
        assert s.log[n] == f'orig {c} {sel}', 'hook must run the original first'
    inhook = False
    # C functions
    def c(s, n):
        if n == 'CFPreferencesCopyAppValue': return s.box(s.prefs[s.obj(s.x(1))].get(s.obj(s.x(0))))
        if n == 'CFPreferencesSetAppValue':
            v = s.obj(s.x(1)); s.prefs[s.obj(s.x(2))][s.obj(s.x(0))] = v.v if isinstance(v, Bool_) else str(v); return
        if n == 'CACurrentMediaTime': return 1000.0 + s.now
        if n == 'CFNotificationCenterGetDarwinNotifyCenter': return 1
        if n == 'CFNotificationCenterAddObserver': s.changed = s.x(2); return
        raise ObjCError('C ' + n)
    def box(s, v):
        if v is None: return None
        v = Str(v) if isinstance(v, str) else Bool_(int(v)); s.keep.append(v); return v
    # Objective-C messages
    def send(s, o, sel):
        name = o.name if isinstance(o, Class) else getattr(o, 'cls', '?')
        if sel in s.gone and not isinstance(o, Class): raise ObjCError(f'unrecognized selector {name} {sel}')
        r = s.keep_(s._send(o, name, sel)); return r
    def keep_(s, r): s.keep.append(r); return r
    def _send(s, o, name, sel):
        x, d, A = s.x, s.d, lambda i: s.obj(s.x(2 + i))
        if sel in ('respondsToSelector:', 'instancesRespondToSelector:'):
            q = s.cstr(x(2))
            if q in s.gone: return 0
            return 1
        if sel == 'class': return Class(name) if not isinstance(o, Class) else o
        if sel == 'isKindOfClass:':
            k = A(0).name; return int(kind(name, k) or (isinstance(o, (str,)) and k == 'NSString') or (isinstance(o, Bool_) and k == 'NSNumber'))
        if isinstance(o, Class):
            if sel in ('alloc', 'new'):
                if name.startswith('GLDSlide'):
                    p = s.alloc(256); r = Rec(); r.cls = name; s.addr[id(r)] = p; s.objs[p] = r; s.keep.append(r); return r
                if name == 'GLDFadeWindow': r = View(name); s.windows.append(r); return r
                if name in ('GLDShimmerView', 'UIVisualEffectView'): return View(name)
                if name == 'NSMutableArray': r = Rec(); r.cls = name; r.items = []; return r
            if name == 'SBLockScreenManager':
                if s.inhook or sel == 'sharedInstance' and 'sharedInstanceIfExists' not in s.gone: raise ObjCError('manager touched during setup')
                return s.mgr
            if sel == 'arrayWithObjects:count:' : r = Rec(); r.cls = 'NSArray'; r.items = [s.obj(s.r64(x(2) + 8 * i)) for i in range(x(3))]; return r
            if sel == 'dictionaryWithObjects:forKeys:count:': r = Rec(); r.cls = 'NSDictionary'; r.items = [s.obj(s.r64(x(3) + 8 * i)) for i in range(x(4))]; r.map = {k: s.obj(s.r64(x(2) + 8 * i)) for i, k in enumerate(r.items)}; return r
            if sel == 'dictionaryWithContentsOfFile:': return None
            if sel == 'weakObjectsHashTable': r = Rec(); r.cls = 'NSHashTable'; r.items = []; return r
            if sel == 'mainScreen': r = Rec(); r.cls = 'UIScreen'; return r
            if name == 'SBIdleTimerGlobalCoordinator': r = Rec(); r.cls = 'timer'; return r
            if name == 'SBControlCenterController': return s.cc
            if name == 'CATransaction':
                if sel == 'begin': s.comp = None
                if sel == 'setCompletionBlock:': s.comp = s.block(x(2))
                if sel == 'commit' and s.comp: s.later.append((s.now + s.lastdur, s.comp)); s.comp = None
                return
            if sel == 'animationWithKeyPath:': r = Rec(); r.cls = name; assert A(0) == 'sublayerTransform'; return r
            if sel == 'valueWithCATransform3D:': r = Rec(); r.cls = 'NSValue'; r.t = s.doubles(x(2), 16); return r
            if sel in ('functionWithName:', 'effectWithStyle:', 'whiteColor', 'blackColor'): r = Rec(); r.cls = name; r.c = sel; return r
            if sel.startswith('animateWithDuration:animations:'):
                if sel.endswith('completion:'): s.later.append((s.now + d(0), s.block(x(3))))
                b = x(2); s.uc.reg_write(UC_ARM64_REG_PC, s.r64(b + 16)); return Ptr(b)
        if isinstance(o, str):
            if sel == 'length': return len(o)
            if sel == 'isEqualToString:': return int(o == A(0))
            if sel == 'containsString:': return int(str(A(0)) in o)
        if isinstance(o, Bool_) and sel in ('boolValue', 'integerValue'): return o.v
        if name in ('NSArray', 'NSMutableArray', 'NSDictionary'):
            if sel == 'addObject:': o.items.append(A(0)); return
            if sel == 'objectForKeyedSubscript:': return o.map[A(0)]
            if sel == 'countByEnumeratingWithState:objects:count:':
                st = x(2); i = s.r64(st)
                n = min(len(o.items) - i, x(4))
                if n <= 0: return 0
                for k in range(n): s.w64(x(3) + 8 * k, s.ref(o.items[i + k]) if not (isinstance(o.items[i + k], str) and type(o.items[i+k]) is str) else [a for a, v in s.cfstr.items() if v == o.items[i + k]][0])
                s.w64(st, i + n); s.w64(st + 8, x(3)); s.w64(st + 16, st + 24); return n
        if name == 'NSHashTable':
            if sel == 'addObject:': o.items.append(A(0)) if A(0) not in o.items else 0; return
            if sel == 'containsObject:': return int(A(0) in o.items)
            if sel == 'removeObject:': o.items.remove(A(0)); return
        if name == 'UIScreen': assert sel == 'snapshotViewAfterScreenUpdates:'; return View('UISnapshot')
        if o is s.cc:
            if sel == 'isVisible': return int(s.ccopen > 0)
            if sel == 'allowShowTransition': return s.ccallowed
            if sel == 'presentAnimated:': s.ccopen += 1; return
        if name == 'swipe':
            if sel == 'state': return o.state
            if sel == 'translationInView:': return (0.0, float(o.y))
        if o is s.mgr:
            if sel == 'isUILocked': return int(s.locked)
            if sel == 'isUIUnlocking': return 0
            if sel == '_isPasscodeVisible': return int(s.passvis)
            if sel in ('lockScreenViewControllerRequestsUnlock', 'unlockUIFromSource:withOptions:'):
                s.unlocks.append(sel)
                if sel not in s.broken:
                    if s.passcode: s.passvis = True
                    else: s.locked = False
                return 1
        if o is s.vc:
            if sel in ('viewIfLoaded', 'view'): return s.view
            if sel == 'isPasscodeLockVisible': return int(s.passvis)
            if sel == 'legibilitySettings': r = Rec(); r.cls = '_UILegibilitySettings'; return r
        if sel == 'primaryColor': s.pc = getattr(s, 'pc', Rec()); return s.pc
        if sel == 'isEqual:': return int(o is A(0))
        if name == 'timer':
            assert sel in ('resetIdleTimerForReason:', 'resetIdleTimer'); s.pokes.append(round(s.now, 1)); return
        if name == 'GLDSlideTouchWatcher':
            if sel == 'initWithTarget:action:': s.watcher = o; o.view = None; o.on = 1; o.set = {}; return o
            if sel == 'setEnabled:': o.on = x(2) & 1; return
            if sel == 'view': return o.view
            if sel.startswith('set'): o.set[sel] = x(2) & 0xff; return
        if name == 'NSSet': return 1
        if name == 'GLDSlideGesture':
            if sel == 'initWithTarget:action:': o.sel = s.cstr(x(3)); s.gesture = o; o.view = None; o.on = 1; return o
            if sel == 'setDelegate:': s.ctl = A(0); return
            if sel in ('setMaximumNumberOfTouches:',): return
            if sel == 'setEnabled:': o.on = x(2) & 1; return
            if sel == 'view': return o.view
            if sel == 'state': return s.state
            if sel == 'translationInView:': return (s.tx, 0.0)
            if sel == 'velocityInView:': return (s.vx, s.vy)
        if o is s.pan and sel == 'view': return s.scroll
        if name == 'touch' and sel == 'view': return o.view
        if name == 'CABasicAnimation':
            if sel == 'setDuration:': o.dur = s.lastdur = d(0); return
            if sel == 'setToValue:': o.to = A(0).t[12]; return
            if sel.startswith('set'): return
        if isinstance(o, Layer):
            if sel == 'presentationLayer': return o
            if sel == 'sublayerTransform': return o.t
            if sel == 'setSublayerTransform:': o.t = s.doubles(x(2), 16); return
            if sel == 'addAnimation:forKey:': return
            if sel == 'removeAnimationForKey:': return
        if isinstance(o, View):
            if sel == '_indexOfMainPage': return 0
            if sel in o.p: return o.p[sel]
            if sel == 'pageControl': return s.dots
            if sel == 'callToActionLabelContainerView': return s.swipehint
            if sel in ('window', 'windowScene', 'initWithWindowScene:'): return o
            if sel == 'setWindowLevel:': return
            if sel == 'addSubview:': o.add(A(0)); return
            if sel == 'callToActionShakeView': return s.shake
            if sel == 'bounds': return o.frame
            if sel == 'contentOffset': return (s.offset, 0.0)
            if sel == 'panGestureRecognizer': return s.pan
            if sel == 'superview': return o.sup
            if sel == 'layer': return o.layer
            if sel == 'alpha': return float(o.alpha)
            if sel == 'setAlpha:': o.alpha = d(0); return
            if sel == 'setFrame:': o.frame = tuple(d(i) for i in range(4)); return
            if sel == 'setHidden:': o.hidden = bool(x(2) & 1); return
            if sel == 'initWithEffect:': return o
            if sel in ('setUserInteractionEnabled:', 'setAutoresizingMask:'): return
            if sel == 'addGestureRecognizer:': o.gest.append(A(0)); A(0).view = o; return
            if sel == 'removeGestureRecognizer:': return
            if sel == 'insertSubview:atIndex:': o.add(A(0), x(3)); return
            if sel == 'insertSubview:aboveSubview:': o.add(A(0), o.subs.index(A(1)) + 1); return
            if sel == 'removeFromSuperview':
                if o.sup: o.sup.subs.remove(o); o.sup = None
                return
            if sel == 'isDescendantOfView:':
                v = o
                while v and v is not A(0): v = v.sup
                return int(v is not None)
            if sel == 'setText:chevron:color:': o.text = (str(A(0)), bool(x(3) & 1), A(2)); return
        raise ObjCError(f'unrecognized selector -[{name} {sel}]')
    lastdur = 0.0
    def dismiss(s, gesture=0):      # what iOS does after unlocking; returns the animated flags it ends up with
        s.call(s.hooks[('SBCoverSheetPresentationManager', 'setCoverSheetPresented:animated:options:withCompletion:')], s.mgr, 0, 0, 1, 0, 0); a = s.origargs[1] & 1
        s.call(s.hooks[('SBCoverSheetSlidingViewController', 'setPresented:forUserGesture:animated:withCompletion:')], s.mgr, 0, 0, gesture, 1, 0); return a, s.origargs[2] & 1
    def finger(s, what):
        t = Rec(); t.cls = 'NSSet'; s.keep.append(t)
        if s.watcher.on: s.call(s.imp[('GLDSlideTouchWatcher', False, f'touches{what}:withEvent:')], s.watcher, 0, t, 0)
    def swipeup(s, *steps):         # returns how many events reached iOS
        n = len(s.log); g = Rec(); g.cls = 'swipe'; s.keep.append(g)
        for g.state, g.y in steps or ((1, -5), (2, -25), (2, -60), (2, -200), (3, -300)):
            s.call(s.hooks[('SBCoverSheetSlidingViewController', '_handleDismissGesture:')], s.mgr, 0, g); s.runlater(.01)
        return len(s.log) - n
    # finger
    def cm(s, sel, *a): return s.call(s.imp[('GLDSlideController', False, sel)], s.ctl, 0, *a) & 1
    def receives(s, v):
        t = Rec(); t.cls = 'touch'; t.view = v; s.keep.append(t)
        return s.gesture.on and s.cm('gestureRecognizer:shouldReceiveTouch:', s.gesture, t)
    def begins(s, vx, vy=0.0): s.vx, s.vy = float(vx), float(vy); return s.cm('gestureRecognizerShouldBegin:', s.gesture)
    def drag(s, to, v, on=None, end=3):
        if not s.receives(on or s.list) or not s.begins(300, 20): return False
        for st, t in ((1, 10), (2, to / 2), (2, to)): s.state, s.tx = st, float(t); s.cm('slide:', s.gesture)
        s.seen = (s.shift(), s.blur().alpha if s.blur() else None)
        s.state, s.vx = end, float(v); s.cm('slide:', s.gesture); return True
    def shift(s): return s.page.layer.t[12], s.date.layer.t[12], s.footer.layer.t[12]
    def blur(s): return next((v for v in s.view.subs if v.cls == 'UIVisualEffectView'), None)
    def label(s): return next((v for v in s.page.subs if v.cls == 'GLDShimmerView' and not v.hidden), None)
    def clean(s): return s.shift() == (0, 0, 0) and not s.blur()

tests = []
def test(f): tests.append(f); return f
R, F = 'lockScreenViewControllerRequestsUnlock', 'unlockUIFromSource:withOptions:'

@test
def slide_unlocks_without_passcode():
    w = World(); assert w.drag(200, 100); assert w.seen[0] == (200, 200, 200) and .5 < w.seen[1] < 1
    assert w.view.subs.index(w.blur()) == 1, 'blur sits behind the clock and notifications'
    assert w.unlocks == []; w.runlater(.2); assert w.unlocks == [R] and w.shift()[0] == 320
    w.hook('CSCoverSheetViewController', 'viewDidDisappear:', w.vc, 0); assert w.clean()
    w.runlater(5); assert w.unlocks == [R] and w.clean()
@test
def quick_flick_unlocks(): w = World(); w.drag(70, 900); w.runlater(1); assert w.unlocks == [R]
@test
def passcode_then_cancel_then_again():
    w = World(passcode=True); w.drag(220, 50); w.runlater(.3); assert w.passvis; w.runlater(1); assert w.clean()
    assert not w.receives(w.list), 'no slide over the passcode'
    w.passvis = False; w.runlater(2); assert w.clean(); assert w.drag(220, 50); w.runlater(.3); assert w.passvis and w.unlocks == [R, R]
@test
def short_slide_springs_back():
    w = World(); w.drag(80, 0); w.runlater(3); assert w.unlocks == [] and w.locked and w.clean()
@test
def pulling_back_cancels(): w = World(); w.drag(250, -600); w.runlater(3); assert w.unlocks == [] and w.clean()
@test
def interrupted_slide_restores(): w = World(); w.drag(250, 500, end=4); w.runlater(3); assert w.unlocks == [] and w.clean()
@test
def new_slide_while_springing_back():
    w = World(); w.drag(80, 0); w.runlater(.05); assert w.drag(220, 100); w.runlater(1); assert w.unlocks == [R]
@test
def camera_scrolling_and_control_center_are_stock():
    w = World(); assert not w.begins(-300); assert not w.begins(10, -400); assert not w.begins(10, 400); assert not w.begins(200, 190)
@test
def paging_waits_for_the_slide():
    w = World(); assert w.cm('gestureRecognizer:shouldBeRequiredToFailByGestureRecognizer:', w.gesture, w.pan)
@test
def notifications_sliders_and_alarms_keep_their_touches():
    w = World(); assert not w.receives(w.short) and not w.receives(w.cell) and not w.receives(w.slider) and not w.receives(w.alarm) and w.receives(w.list) and w.receives(w.date)
@test
def nothing_on_camera_page(): w = World(); w.offset = 320.0; assert not w.receives(w.scroll)
@test
def nothing_in_notification_center(): w = World(); w.locked = False; assert not w.receives(w.list)
@test
def disabled_is_stock():
    w = World({'Enabled': 0, 'Text': 'hi'}); assert not w.receives(w.list) and not w.label() and not w.shake.hidden
@test
def default_is_a_clean_screen(): w = World(); assert not w.label() and w.shake.hidden and w.swipehint.hidden and w.dots.hidden and not w.teach.hidden
@test
def text_and_chevron_when_added():
    w = World(); w.prefs['com.0utlier.glide15'].update(Text='slide to unlock', ShowChevron=1); w.call(w.changed); w.runlater(.01)
    assert w.label().text[:2] == ('slide to unlock', True) and w.shake.hidden and w.swipehint.hidden
    w.locked = False; w.hook('SBLockScreenManager', '_setUILocked:', w.mgr, 0); w.runlater(.01); assert w.label() and w.shake.hidden, 'no flash while leaving'
    w.hook('CSCoverSheetViewController', 'viewDidDisappear:', w.vc, 0); w.runlater(.01); assert not w.label() and not w.shake.hidden
@test
def hints_and_dots_can_stay():
    w = World({'HideHomeHint': 0, 'HidePageDots': 0}); assert not (w.shake.hidden or w.swipehint.hidden or w.dots.hidden)
@test
def hidden_things_return_in_notification_center():
    w = World(); w.locked = False; w.hook('CSCoverSheetView', 'layoutSubviews', w.view); w.runlater(.01); assert not (w.shake.hidden or w.swipehint.hidden or w.dots.hidden)
@test
def touches_keep_the_display_on():
    w = World(); assert w.pokes == []; w.finger('Began'); w.runlater(5); w.finger('Ended'); t = round(w.now, 1)
    assert w.pokes == [0, 2, 4, t], w.pokes; w.runlater(60); assert w.pokes[-1] == t, 'timer runs normally after release'
    for i in range(30): w.finger('Began'); w.runlater(.3); w.finger('Ended'); t = round(w.now, 1); assert w.pokes[-1] == t; w.runlater(4)
    w.finger('Began'); w.finger('Cancelled'); n = len(w.pokes); w.runlater(30); assert len(w.pokes) == n
@test
def touch_watcher_never_interferes():
    w = World(); assert w.watcher.set['setCancelsTouchesInView:'] == 0 and w.watcher.set['setDelaysTouchesEnded:'] == 0
    for q in ('canPreventGestureRecognizer:', 'canBePreventedByGestureRecognizer:'): assert not w.call(w.imp[('GLDSlideTouchWatcher', False, q)], w.watcher, 0, w.pan) & 1
@test
def display_timer_is_stock_when_unlocked_disabled_or_typing_passcode():
    w = World(); w.locked = False; w.finger('Began'); w.finger('Ended'); w.locked = w.passvis = True; w.finger('Began'); w.finger('Ended'); assert w.pokes == []
    w = World({'Enabled': 0}); w.finger('Began'); w.finger('Ended'); assert w.pokes == []
@test
def one_version_number_everywhere():
    import os, plistlib; r = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
    v = plistlib.load(open(r + '/Prefs/Resources/Info.plist', 'rb'))['CFBundleShortVersionString']; assert f'Version: {v}\n' in open(r + '/control').read()
@test
def slide_fades_instead_of_sliding_up():
    w = World(); w.drag(200, 100); w.runlater(.2); assert w.dismiss() == (0, 0) and len(w.windows) == 1 and w.windows[0].alpha == 0 and not w.windows[0].hidden
    w.hook('CSCoverSheetViewController', 'viewDidDisappear:', w.vc, 0); w.runlater(1); assert w.windows[0].hidden; assert w.dismiss() == (1, 1) and len(w.windows) == 1
@test
def slide_then_passcode_fades_too():
    w = World(passcode=True); w.drag(200, 100); w.runlater(8); w.passvis = w.locked = False; assert w.dismiss() == (0, 0) and len(w.windows) == 1
@test
def home_button_unlock_keeps_stock_animation(): w = World(); assert w.dismiss() == (1, 1) and not w.windows
@test
def swipe_up_opens_control_center_once(): w = World(); assert w.swipeup() == 0 and w.ccopen == 1 and w.unlocks == []
@test
def tiny_or_cancelled_swipe_up_does_nothing(): w = World(); assert w.swipeup((1, -5), (2, -20), (3, -20)) == 0 and w.swipeup((1, -5), (4, -90)) == 0 and w.ccopen == 0
@test
def swipe_up_none(): w = World({'SwipeUp': 1}); assert w.swipeup() == 0 and w.ccopen == 0
@test
def swipe_up_normal(): w = World({'SwipeUp': 0}); assert w.swipeup() == 5 and w.ccopen == 0
@test
def swipe_up_is_stock_everywhere_else():
    w = World(); w.locked = False; assert w.swipeup() == 5; w.locked = True; w.passvis = True; assert w.swipeup() == 5; w.passvis = False; w.offset = 320.0; assert w.swipeup() == 5
    w = World({'Enabled': 0}); assert w.swipeup() == 5 and w.ccopen == 0
@test
def swipe_up_respects_control_center_lock_setting(): w = World(); w.ccallowed = 0; w.swipeup(); assert w.ccopen == 0
@test
def swipe_up_returns_to_normal_if_sliding_fails(): w = World(broken=[R, F]); w.drag(220, 0); w.runlater(4); assert w.swipeup() == 5
@test
def old_slyd_settings_carry_over():
    w = World(old={'Text': 'hey', 'ShowChevron': 0, 'Appearance': 1, 'DisableHome': 1, 'DisableSwipe': 1, 'Enabled': 0})
    p = w.prefs['com.0utlier.glide15']; assert p == {'Text': 'hey', 'ShowChevron': 0, 'Appearance': 1, 'Migrated': 1}, p
    assert w.label().text[0] == 'hey' and w.label().text[2].c == 'whiteColor'
@test
def migration_runs_once():
    w = World({'Migrated': 1}, old={'Text': 'hey'}); assert not w.label()
@test
def ignored_unlock_tries_second_way(): w = World(broken=[R]); w.drag(220, 0); w.runlater(3); assert w.unlocks == [R, F] and not w.locked
@test
def refused_unlock_gives_lock_screen_back(): w = World(broken=[R, F]); w.drag(220, 0); w.runlater(4); assert w.locked and w.clean() and w.receives(w.list)
@test
def survives_missing_private_methods():
    every = [R, F, 'isUIUnlocking', '_isPasscodeVisible', 'isPasscodeLockVisible', 'legibilitySettings', 'sharedInstanceIfExists', '_setUILocked:',
             'callToActionShakeView', '_indexOfMainPage', 'scrollView', 'mainPageView', 'dateView', 'fixedFooterView', 'modalPresentationView', 'backgroundView',
             'proudLockContainerView', 'quickActionsView', 'teachableMomentsContainerView', 'pageControl', 'callToActionLabelContainerView', 'allowShowTransition', 'isVisible', 'presentAnimated:', 'resetIdleTimerForReason:', 'resetIdleTimer',
             'setPresented:forUserGesture:animated:withCompletion:', 'setCoverSheetPresented:animated:options:withCompletion:', '_handleDismissGesture:']
    for g in [[e] for e in every] + [every]:
        w = World({'Text': 'x'}, gone=g); w.finger('Began'); w.drag(220, 0); w.finger('Ended'); w.runlater(4); assert not w.blur() and w.shift() == (0, 0, 0), g
    w = World(gone=['isUILocked']); assert not w.receives(w.list)
@test
def never_hooks_home_button_or_passcode():
    w = World(); assert set(w.hooks) == {('CSCoverSheetViewController', 'viewDidLoad'), ('CSCoverSheetViewController', 'viewWillAppear:'), ('CSCoverSheetViewController', 'viewDidDisappear:'),
        ('CSCoverSheetView', 'layoutSubviews'), ('CSFixedFooterView', 'layoutSubviews'), ('CSTeachableMomentsContainerView', 'layoutSubviews'),
        ('SBCoverSheetPresentationManager', 'setCoverSheetPresented:animated:options:withCompletion:'), ('SBCoverSheetSlidingViewController', 'setPresented:forUserGesture:animated:withCompletion:'), ('SBCoverSheetSlidingViewController', '_handleDismissGesture:'), ('SBLockScreenManager', '_setUILocked:')}

bad = 0
for t in tests:
    try: t(); print('ok  ', t.__name__.replace('_', ' '))
    except Exception as e: bad += 1; print('FAIL', t.__name__, type(e).__name__, e)
print(f'{len(tests) - bad} of {len(tests)} passed'); sys.exit(bad > 0)
