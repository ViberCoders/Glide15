"""A tiny arm64 + Objective-C runtime stand-in that runs the real, compiled Glide15.dylib.

UIKit and SpringBoard are Python mocks, so this checks Glide15's own logic and the
calls it makes. It cannot prove how the real iOS classes react."""
import struct, lief
from unicorn import *
from unicorn.arm64_const import *

BASE, HEAP, STUB, STACK = 0x100000000, 0x200000000, 0x300000000, 0x400000000
X = [UC_ARM64_REG_X0 + i for i in range(29)]
D = [UC_ARM64_REG_D0 + i for i in range(8)]
LR = UC_ARM64_REG_X30

class ObjCError(Exception): pass

class Obj:                       # any mocked object; methods are python methods named sel.replace(':','_')
    cls = 'NSObject'; bases = ()
    missing = ()                 # selectors this iOS "does not have"
    def __repr__(self): return f'<{self.cls}>'

class Emu:
    def __init__(s, path):
        s.uc = uc = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        s.b = b = lief.parse(path)
        b = s.b = b.at(0) if hasattr(b, 'at') else b
        raw = open(path, 'rb').read()
        uc.mem_map(BASE, 0x100000); uc.mem_map(HEAP, 0x1000000); uc.mem_map(STUB, 0x10000); uc.mem_map(STACK, 0x100000)
        for g in b.segments:
            if g.file_size: uc.mem_write(BASE + g.virtual_address, raw[g.file_offset:g.file_offset + g.file_size])
        s.brk = HEAP + 0x1000; s.objs = {}; s.addr = {}; s.classes = {}; s.names = {}; s.later = []; s.now = 0.0; s.log = []
        s.funcs = {}; s.nstub = 1
        for r in b.dyld_info.bindings if hasattr(b.dyld_info, 'bindings') else b.bindings:
            if r.address and r.symbol: s.w64(BASE + r.address, s.symbol(r.symbol.name))
        for r in b.relocations:
            if type(r).__name__ == 'RelocationDyld':
                v = s.r64(BASE + r.address)
                if v < 0x100000: s.w64(BASE + r.address, v + BASE)
        s.imageclasses()
        uc.hook_add(UC_HOOK_CODE, s.onstub, begin=STUB, end=STUB + 0xffff)
        uc.reg_write(UC_ARM64_REG_CPACR_EL1, 3 << 20)
    # memory
    def r64(s, a): return struct.unpack('<Q', bytes(s.uc.mem_read(a, 8)))[0]
    def r32(s, a): return struct.unpack('<I', bytes(s.uc.mem_read(a, 4)))[0]
    def w64(s, a, v): s.uc.mem_write(a, struct.pack('<Q', v & (2**64 - 1)))
    def cstr(s, a):
        out = b''
        while True:
            c = bytes(s.uc.mem_read(a, 1))
            if c == b'\0': return out.decode()
            out += c; a += 1
    def alloc(s, n): p = s.brk; s.brk += (n + 31) & ~15; return p
    def doubles(s, a, n): return struct.unpack(f'<{n}d', bytes(s.uc.mem_read(a, 8 * n)))
    # objects
    def ref(s, o):
        if o is None: return 0
        if isinstance(o, bool): return int(o)
        if isinstance(o, Ptr): return o.a
        if id(o) not in s.addr:
            p = s.alloc(64); s.addr[id(o)] = p; s.objs[p] = o
        return s.addr[id(o)]
    def obj(s, a):
        if a == 0: return None
        if a in s.objs: return s.objs[a]
        if a in s.cfstr: return s.cfstr[a]
        if BASE <= a < BASE + 0x100000 and s.r64(a) == s.classes.get('__CFConstantStringClassReference'):
            v = s.cstr(s.r64(a + 16)); s.cfstr[a] = v; return v
        return Ptr(a)
    cfstr = {}
    def symbol(s, n):
        if n.startswith('_OBJC_CLASS_$_') or n.startswith('_OBJC_METACLASS_$_'): return s.classptr(n.split('$_')[1])
        if n == '___CFConstantStringClassReference': return s.classptr(n[1:])
        if n in s.classes: return s.classes[n]
        if n[1:] in ('NSFontAttributeName', 'NSForegroundColorAttributeName', 'kCAMediaTimingFunctionEaseOut', 'kCFBooleanTrue', '__stack_chk_guard'):
            p = s.alloc(16); s.w64(p, s.ref(True_ if 'Boolean' in n else Str(n[1:]))); s.classes[n] = p; return p
        if n in s.names: return s.names[n]
        a = STUB + 4 * s.nstub; s.nstub += 1
        s.uc.mem_write(a, struct.pack('<I', 0xd65f03c0)); s.names[n] = a; s.funcs[a] = n; return a
    def classptr(s, n):
        if n not in s.classes:
            p = s.alloc(64); s.classes[n] = p; s.objs[p] = Class(n)
        return s.classes[n]
    def imageclasses(s):
        s.imp = {}; s.sup = {}
        sec = [x for x in s.b.sections if x.name == '__objc_classlist'][0]
        for i in range(sec.size // 8):
            c = s.r64(BASE + sec.virtual_address + 8 * i)
            ro = s.r64(c + 32) & ~7; name = s.cstr(s.r64(ro + 24))
            s.classes[name] = c; s.objs[c] = Class(name); s.sup[name] = s.objs.get(s.r64(c + 8), Class('NSObject')).name
            for meta, k in ((False, c), (True, s.r64(c))):
                ml = s.r64((s.r64(k + 32) & ~7) + 32)
                if not ml: continue
                flag, cnt = s.r32(ml), s.r32(ml + 4); p = ml + 8
                for _ in range(cnt):
                    if flag & 0x80000000:
                        nr, tr, ir = struct.unpack('<iii', bytes(s.uc.mem_read(p, 12)))
                        sel = s.cstr(s.r64(p + nr)); imp = p + 8 + ir; p += 12
                    else: sel = s.cstr(s.r64(p)); imp = s.r64(p + 16); p += 24
                    s.imp[(name, meta, sel)] = imp
    # calling
    def call(s, a, *args, d=()):
        uc = s.uc; uc.reg_write(UC_ARM64_REG_SP, STACK + 0xf0000); uc.reg_write(LR, STUB)
        for i, v in enumerate(args): uc.reg_write(X[i], (v if type(v) is int else s.ref(v)) & (2**64 - 1))
        for i, v in enumerate(d): uc.reg_write(D[i], struct.unpack('<Q', struct.pack('<d', v))[0])
        s.err = None
        try: uc.emu_start(a, STUB, count=3_000_000)
        except UcError as e:
            if not s.err: raise ObjCError(f'{e} at {uc.reg_read(UC_ARM64_REG_PC) - BASE:#x}')
        if s.err: raise s.err
        assert uc.reg_read(UC_ARM64_REG_PC) == STUB, 'did not return'
        return uc.reg_read(X[0])
    def ret(s, v):
        if v is None: v = 0
        if isinstance(v, float): v = (v,)
        if isinstance(v, tuple):
            if len(v) == 16: s.uc.mem_write(s.uc.reg_read(X[8]), struct.pack('<16d', *v)); return
            for i, x in enumerate(v): s.uc.reg_write(D[i], struct.unpack('<Q', struct.pack('<d', x))[0])
            return
        s.uc.reg_write(X[0], (v if type(v) is int else s.ref(v)) & (2**64 - 1))
    def block(s, p):                      # Block_copy for a block that only holds plain values
        if BASE <= p < BASE + 0x100000: return p
        n = s.r64(s.r64(p + 24) + 8); q = s.alloc(n); s.uc.mem_write(q, bytes(s.uc.mem_read(p, n))); return q
    def jump(s, b): s.uc.reg_write(X[0], b); s.uc.reg_write(UC_ARM64_REG_PC, s.r64(b + 16))
    def runlater(s, t=0.0):
        end = s.now + t
        while True:
            due = [x for x in s.later if x[0] <= end + 1e-9]
            if not due: break
            n = min(due, key=lambda x: x[0]); s.later.remove(n); s.now = max(s.now, n[0])
            if callable(n[1]): n[1]()
            else: s.call(s.r64(n[1] + 16), n[1], 1)
        s.now = end
    def onstub(s, uc, a, size, _):
        if a == STUB: return
        try: s.dispatch(s.funcs[a])
        except Exception as e: s.err = e; uc.emu_stop()
    def x(s, i): return s.uc.reg_read(X[i])
    def d(s, i): return struct.unpack('<d', struct.pack('<Q', s.uc.reg_read(D[i])))[0]
    def dispatch(s, n):
        n = n[1:]; x = s.x
        if n == 'objc_msgSend': return s.msg(x(0), s.cstr(x(1)))
        if n == 'objc_msgSendSuper2': return s.ret(0)
        if n in ('objc_retain', 'objc_autorelease', 'objc_retainAutorelease', 'objc_retainAutoreleasedReturnValue', 'objc_autoreleaseReturnValue', 'objc_retainAutoreleaseReturnValue', 'objc_release', 'objc_autoreleasePoolPop', 'objc_autoreleasePoolPush', 'objc_destroyWeak', '__stack_chk_fail', 'CFPreferencesAppSynchronize'):
            assert n != '__stack_chk_fail'; return
        if n in ('objc_storeStrong', 'objc_storeWeak', 'objc_initWeak'): s.w64(x(0), x(1)); return s.ret(x(1))
        if n == 'objc_copyWeak': return s.w64(x(0), s.r64(x(1)))
        if n == 'objc_loadWeakRetained': return s.ret(s.r64(x(0)))
        if n == 'objc_alloc': return s.msg(x(0), 'alloc')
        if n == 'objc_getClass': return s.ret(s.classptr(s.cstr(x(0))))
        if n == 'NSClassFromString': return s.ret(s.classptr(s.obj(x(0))))
        if n == 'NSStringFromClass': return s.ret(Str(s.obj(x(0)).name))
        if n == 'dispatch_once':
            if s.r64(x(0)): return
            s.w64(x(0), 2**64 - 1); return s.jump(x(1))
        if n == 'dispatch_time': return s.ret(int(s.now * 1e9) + x(1))
        if n == 'dispatch_async': s.later.append((s.now, s.block(x(1)))); return
        if n == 'dispatch_after': s.later.append((x(0) / 1e9, s.block(x(2)))); return
        if n == 'CATransform3DMakeTranslation': return s.ret((1., 0, 0, 0, 0, 1., 0, 0, 0, 0, 1., 0, s.d(0), s.d(1), s.d(2), 1.))
        if n == 'MSHookMessageEx':
            c, sel = s.obj(x(0)).name, s.cstr(x(1)); s.hooks[(c, sel)] = x(2)
            s.w64(x(3), s.symbol(f'_orig {c} {sel}')); return
        if n.startswith('orig '): s.log.append(n); s.origargs = [x(2 + i) for i in range(4)]; return s.ret(0)
        return s.ret(s.c(n))
    hooks = {}
    def msg(s, a, sel):
        if a == 0: s.uc.reg_write(X[0], 0); [s.uc.reg_write(D[i], 0) for i in range(4)]; return
        o = s.obj(a)
        meta = isinstance(o, Class); name = o.name if meta else getattr(o, 'cls', None)
        if (name, meta, sel) in s.imp and not (name == 'GLDShimmerView'):
            s.uc.reg_write(UC_ARM64_REG_PC, s.imp[(name, meta, sel)]); return
        s.ret(s.send(o, sel))
    def args(s, k): return [s.obj(s.x(2 + i)) for i in range(k)]

class Ptr:
    cls = '?'
    def __init__(s, a): s.a = a
class Str(str): cls = 'NSString'
class Class:
    cls = 'Class'
    def __init__(s, n): s.name = n
class Bool_:
    cls = 'NSNumber'
    def __init__(s, v): s.v = v
True_ = Bool_(1)
