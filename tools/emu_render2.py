# 둘째 글자 렌더러(0x8004C5AC, 그림자 두 색 — 파티 패널 이름) 흉내·로드 지연 포함: BASEIMG=<스테이트 빌드 이미지> python tools/emu_render2.py <새 이미지|ORIG> <ram.bin> <글꼴 0~3> <SJIS hex>
import sys, struct, os
sys.path.insert(0, 'tools'); sys.stdout.reconfigure(encoding='utf-8')
import iso, numpy as np
from unicorn import *
from unicorn.mips_const import *
E1 = iso.Iso(sys.argv[1]).read_file('/SLPM_869.24') if sys.argv[1] != 'ORIG' else open('work/SLPM_869.24', 'rb').read()
E0 = iso.Iso(os.environ['BASEIMG']).read_file('/SLPM_869.24')
ram = bytearray(open(sys.argv[2], 'rb').read()); B = 0x80010000 - 0x800
for o in range(0x800, len(E0)):
    if E0[o] != E1[o]: ram[o + B - 0x80000000] = E1[o]
mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 + UC_MODE_LITTLE_ENDIAN); mu.mem_map(0, 0x200000); mu.mem_write(0, bytes(ram))
REGS = [UC_MIPS_REG_0 + i for i in range(32)]; st = {'p': None, 'r': None}
def ld(uc, addr, size, ud):
    if st['r']:
        r, O, V = st['r']; st['r'] = None
        if uc.reg_read(REGS[r]) == O: uc.reg_write(REGS[r], V)
    if st['p']:
        r, O = st['p']; st['p'] = None; V = uc.reg_read(REGS[r])
        if V != O: uc.reg_write(REGS[r], O); st['r'] = (r, O, V)
    w = int.from_bytes(uc.mem_read(addr & 0x1FFFFFFF, 4), 'little')
    if 0x20 <= w >> 26 <= 0x26 and (w >> 16) & 31: r = (w >> 16) & 31; st['p'] = (r, uc.reg_read(REGS[r]))
mu.hook_add(UC_HOOK_CODE, ld)
seen=set()
def dbg(uc,addr,size,ud):
    if addr in seen: return
    seen.add(addr); print('  ', hex(addr), 'v0',hex(uc.reg_read(UC_MIPS_REG_V0)),'s4',hex(uc.reg_read(UC_MIPS_REG_S4)),'s1',hex(uc.reg_read(UC_MIPS_REG_S1)),'t3',hex(uc.reg_read(UC_MIPS_REG_T3)))
if os.environ.get('DBG'):
    for a_ in (0x8004C60C,0x8004C674,0x8004C6B4): mu.hook_add(UC_HOOK_CODE, dbg, begin=a_, end=a_)
font = int(sys.argv[3]); text = bytes.fromhex(sys.argv[4]) + b'\0\0'
ctx = 0x80190000; buf = 0x80191000; W = 16  # u16 단위 폭(64px)
mu.mem_write(buf & 0x1FFFFFFF, bytes(W * 2 * 16))
c = bytearray(0x20); struct.pack_into('<I', c, 4, buf); c[8] = font; c[9] = 1; struct.pack_into('<HH', c, 0xA, 0, 0); struct.pack_into('<H', c, 0x16, W)
mu.mem_write(ctx & 0x1FFFFFFF, bytes(c)); mu.mem_write(0x190100, text)
stop = 0x80190300; mu.mem_write(0x190300, struct.pack('<II', 0x1000FFFF, 0))
if os.environ.get('WHOLE'):
    mu.reg_write(UC_MIPS_REG_A0, ctx); mu.reg_write(UC_MIPS_REG_A1, 0x80190100); mu.reg_write(UC_MIPS_REG_RA, stop); mu.reg_write(UC_MIPS_REG_SP, 0x801FF000)
    try: mu.emu_start(0x8004C7C0, stop, count=2000000)
    except UcError as e: print('err', e, hex(mu.reg_read(UC_MIPS_REG_PC)))
    text = b''
for k in range(0, max(0, len(text) - 2), 2):
    if text[k] == 0: break
    mu.reg_write(UC_MIPS_REG_A0, ctx); mu.reg_write(UC_MIPS_REG_A1, 0x80190100 + k); mu.reg_write(UC_MIPS_REG_RA, stop); mu.reg_write(UC_MIPS_REG_SP, 0x801FF000)
    try: mu.emu_start(0x8004C5AC, stop, count=500000)
    except UcError as e: print('err', e, hex(mu.reg_read(UC_MIPS_REG_PC)))
px = np.frombuffer(bytes(mu.mem_read(buf & 0x1FFFFFFF, W * 2 * 14)), np.uint8)
img = np.empty(px.size * 2, np.uint8); img[0::2] = px & 15; img[1::2] = px >> 4; img = img.reshape(14, W * 4)
for r in img: print(''.join('%x' % v if v else '.' for v in r[:40]))
