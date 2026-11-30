# -*- coding: utf-8 -*-
"""조사 훅·묶음 훅을 unicorn 으로 돌려 보기 (조립 결과 exe 로)"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_MODE_LITTLE_ENDIAN
from unicorn.mips_const import *
import krcodec as K, assemble as AS

R = {'a0': UC_MIPS_REG_A0, 'a1': UC_MIPS_REG_A1, 't0': UC_MIPS_REG_T0, 'sp': UC_MIPS_REG_SP, 'ra': UC_MIPS_REG_RA, 's1': UC_MIPS_REG_S1, 'v0': UC_MIPS_REG_V0}


def machine(exe):
    mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 + UC_MODE_LITTLE_ENDIAN)
    mu.mem_map(0x00000000, 0x200000)                    # kseg0 → 물리 주소(하위 29비트)
    mu.mem_write(0x00010000, exe[0x800:0x800 + 0x1F0000 - 0x10000])
    return mu


def W(mu, a, d): mu.mem_write(a & 0x1FFFFFFF, d)
def Rd(mu, a, n): return bytes(mu.mem_read(a & 0x1FFFFFFF, n))


def sj(s):
    b = bytearray()
    for ch in s:
        c = K.enc_char(ch) if not (0xE000 <= ord(ch) < 0xE005) else AS.MARK0 + ord(ch) - 0xE000
        b += bytes([c >> 8, c & 0xFF]) if c > 0xFF else bytes([c])
    return bytes(b) + b'\0'


def unsj(b):
    out = ''; i = 0
    while i < len(b) and b[i]:
        if b[i] >= 0x81: c = (b[i] << 8) | b[i + 1]; i += 2; out += K.dec_code(c)
        else: out += chr(b[i]); i += 1
    return out


def call_print(mu, s):
    buf = 0x80190000; W(mu, buf, sj(s) + b'\0' * 8)
    mu.reg_write(R['a0'], buf); mu.reg_write(R['sp'], 0x801FF000)
    mu.emu_start(0x80058244, 0x8005824C, count=2000)
    return unsj(Rd(mu, buf, 16))


def test_josa(exe):
    mu = machine(exe); bad = 0
    cases = [('케르베로스', '\ue000', '는'), ('픽시', '\ue001', '가'), ('아수라', '\ue002', '를'), ('제트', '\ue003', '와'),
             ('곰', '\ue000', '은'), ('술', '\ue004', ''), ('밥', '\ue004', '으'), ('비', '\ue004', ''), ('사람', '\ue002', '을'),
             ('３', '\ue000', '은'), ('２', '\ue001', '가'), ('ＥＸＰ', '\ue002', '를'), ('물', '\ue003', '과')]
    for name, mk, want in cases:
        call_print(mu, name); got = call_print(mu, mk)
        ok = got == want; bad += not ok
        print(f'  {name}+{AS.JOSA[ord(mk)-0xE000]} → {got!r} {"OK" if ok else "⛔ 기대 " + repr(want)}')
    # 문장 가운데 표식(통째로 그리는 문장 — 2026-11-29 «호크은»)
    for src, want in (('호크　어떻게', '호크는　어떻게'), ('곰　크다', '곰은　크다'), ('비로', '비로'),
                      ('밥로', '밥으로'), ('술로　곰', '술로　곰을'), ('픽시　나왔다', '픽시가　나왔다'),
                      ('３', '３은')):
        call_print(mu, '가'); got = call_print(mu, src)
        ok = got == want; bad += not ok
        print(f'  문장 {src!r} → {got!r} {"OK" if ok else "⛔ 기대 " + repr(want)}')
    return bad


def test_font10(exe):
    """10×10 글자 위치 훅(0x800484AC): 10×10 층 한글 → 갈무리9 묶음 글자, 가나·12×12 층 → 원래 공식"""
    mu = machine(exe); bad = 0
    layer, cbuf, out, stop = 0x80190100, 0x80190200, 0x80190280, 0x80190300
    W(mu, stop, struct.pack('<II', 0x1000FFFF, 0))                    # b . (멈춤 자리)
    def bits(desc, boff, bit, w, h):
        data = struct.unpack('<I', Rd(mu, desc + 0xC, 4))[0] + boff; raw = Rd(mu, data, (w * h + 7) // 8 + 2)
        return [[raw[(bit + r * w + c) >> 3] >> (7 - ((bit + r * w + c) & 7)) & 1 for c in range(w)] for r in range(h)]
    def orig(desc, ch):
        w, h = struct.unpack('<2h', Rd(mu, desc, 4)); c = K.enc_char(ch); lead, tr = c >> 8, c & 0xFF
        idx = (lead - 0x81) * 189 + (tr - 0x40) if lead < 0xA0 else (lead - 0xC1) * 189 + (tr - 0x40)
        b = idx * w * h; return b >> 3, b & 7
    for desc in (0x800F81C8, 0x800F8204, 0x800F8218):
        w, h = struct.unpack('<2h', Rd(mu, desc, 4))
        for ch in ('호', '크', 'ア', '꿈'):
            W(mu, layer, struct.pack('<I', desc)); W(mu, cbuf, sj(ch))
            mu.reg_write(R['a0'], out); mu.reg_write(R['a1'], layer); mu.reg_write(UC_MIPS_REG_A2, cbuf)
            mu.reg_write(R['ra'], stop); mu.reg_write(R['sp'], 0x801FF000)
            mu.emu_start(AS.GLYPH_IDX, stop, count=3000)
            boff, bit = struct.unpack('<2I', Rd(mu, out, 8))
            if w == 10 and ch != 'ア':
                g = bits(desc, boff, bit, 10, 10)
                try: want = AS.glyph10(ch)
                except KeyError: want = None
                ok = g == want or (want is not None and not any(map(any, g)))      # 묶음에 없으면 빈 글자
                note = '묶음 글자' if g == want else '빈 글자(묶음에 없음)'
            else:
                ok = (boff, bit) == orig(desc, ch); note = '원래 공식'
            bad += not ok
            print(f'  10×10 훅 {desc:08X} {ch} → {note} {"OK" if ok else "⛔"}')
    return bad


def test_bank(exe, vtab, split):
    """묶음 훅: 로더(0x80021D28)·대기 함수는 가짜로, 캐시·0x1450·0x1452·읽은 파일 번호 확인"""
    mu = machine(exe); calls = []
    def stub(addr, ret_cb=None):
        W(mu, addr, struct.pack('<II', 0x03E00008, 0))      # jr ra; nop
    for a in (0x80021D28, 0x801FAE10, 0x800CCA98): stub(a)
    from unicorn import UC_HOOK_CODE
    def hk(uc, addr, size, ud):
        if addr == 0x80021D28: calls.append(uc.reg_read(UC_MIPS_REG_A0)); W(uc, (0x8020 << 16) - 0x2528, b'\1\0\0\0')
    mu.hook_add(UC_HOOK_CODE, hk, begin=0x80021D28, end=0x80021D28)
    W(mu, 0x801D16D0, struct.pack('<I', 0x801BBE28)); W(mu, 0x801BBE28, struct.pack('<H', 0x10))
    bad = 0
    for mode in range(6):
        for num in ([0, 5] + ([split[mode] - 1, split[mode], split[mode] + 3] if split[mode] != 0xFFFF else [])):
            W(mu, 0x801FDEFA, b'\xfe'); calls.clear()
            mu.reg_write(UC_MIPS_REG_T0, (mode << 12) | num); mu.reg_write(R['sp'], 0x801FF000)
            for r in (UC_MIPS_REG_S4, UC_MIPS_REG_S5, UC_MIPS_REG_S6): mu.reg_write(r, 0x801D0000)
            mu.emu_start(0x80056A74, 0x80056B08, count=5000)
            cache = Rd(mu, 0x801FDEFA, 1)[0]; m = struct.unpack('<H', Rd(mu, 0x801D1450, 2))[0]; loc = struct.unpack('<H', Rd(mu, 0x801D1452, 2))[0]
            sp_ = split[mode]; v = mode if num < sp_ else 8 + mode; wl = num if num < sp_ else num - sp_
            ok = calls == [vtab[v]] and cache == v and m == mode and loc == wl
            bad += not ok
            print(f'  모드{mode} 번호{num} → 파일 {calls} 캐시 {cache} 모드 {m} 지역 {loc} {"OK" if ok else "⛔"}')
    return bad
