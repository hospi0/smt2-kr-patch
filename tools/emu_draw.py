# 글자 그리기 흉내(2026-11-30): python tools/emu_draw.py <새 이미지> <SJIS hex> <층 주소> <입구 80048968|80048048> <ram.bin> [--delay]  · BASEIMG=<스테이트를 만든 빌드 이미지> 면 그 빌드 기준으로 차이만 덮음 · --delay = R3000 로드 지연 흉내
import sys,struct; sys.path.insert(0,'tools'); sys.stdout.reconfigure(encoding='utf-8')
import iso, numpy as np
sys.argv=[a for a in sys.argv if a!='--delay'] if False else sys.argv
ARGS=[a for a in sys.argv if a!='--delay']
ENTRY=int(ARGS[4],16) if len(ARGS)>4 else 0x80048968
from unicorn import *
from unicorn.mips_const import *
import os
E0=iso.Iso(os.environ['BASEIMG']).read_file('/SLPM_869.24') if os.environ.get('BASEIMG') else open('work/SLPM_869.24','rb').read(); E1=iso.Iso(sys.argv[1]).read_file('/SLPM_869.24')
ram=bytearray(open(''+(ARGS[5] if len(ARGS)>5 else 'work/mem/party2/ram.bin')+'','rb').read()); B=0x80010000-0x800
for o in range(0x800, min(len(E0),0x801E40F8-B)):
    if E0[o]!=E1[o]: ram[o+B-0x80000000]=E1[o]
mu=Uc(UC_ARCH_MIPS,UC_MODE_MIPS32+UC_MODE_LITTLE_ENDIAN); mu.mem_map(0,0x200000); mu.mem_write(0,bytes(ram))
mu.mem_map(0x1FC00000,0x80000); mu.mem_map(0x1F800000,0x1000)
mu.mem_write(0x1FC03418,struct.pack('<II',0x03E00008,0))
def bios(uc,addr,size,ud):
    a0,a1,a2=[uc.reg_read(r) for r in (UC_MIPS_REG_A0,UC_MIPS_REG_A1,UC_MIPS_REG_A2)]
    d=bytes(uc.mem_read(a1&0x1FFFFFFF,a2)); uc.mem_write(a0&0x1FFFFFFF,d); uc.reg_write(UC_MIPS_REG_V0,a0)
mu.hook_add(UC_HOOK_CODE,bios,begin=0xBFC03418,end=0xBFC03418)
REGS=[UC_MIPS_REG_0+i for i in range(32)]
st={'pend':None,'rest':None}
def ld(uc,addr,size,ud):
    if st['rest']:
        r,O,V=st['rest']; st['rest']=None
        if uc.reg_read(REGS[r])==O: uc.reg_write(REGS[r],V)
    if st['pend']:
        r,O=st['pend']; st['pend']=None
        V=uc.reg_read(REGS[r])
        if V!=O: uc.reg_write(REGS[r],O); st['rest']=(r,O,V)
    try: w=int.from_bytes(uc.mem_read(addr&0x1FFFFFFF,4),'little')
    except Exception: return
    if 0x20<=w>>26<=0x26 and (w>>16)&31: r=(w>>16)&31; st['pend']=(r,uc.reg_read(REGS[r]))
if '--delay' in sys.argv: mu.hook_add(UC_HOOK_CODE,ld)
def idx(uc,addr,size,ud):
    a2=uc.reg_read(UC_MIPS_REG_A2); print('  0x800484AC 글자', bytes(uc.mem_read(a2&0x1FFFFFFF,2)).hex())
mu.hook_add(UC_HOOK_CODE,idx,begin=0x800484AC,end=0x800484AC)
rd=lambda a,n: bytes(mu.mem_read(a&0x1FFFFFFF,n))
layer=int(sys.argv[3],16) if len(sys.argv)>3 else 0x800F3974; L=[struct.unpack_from('<I',rd(layer,0x30),4*i)[0] for i in range(12)]
buf=L[9]; w,h=L[6]&0xffff, L[6]>>16; mu.mem_write(buf&0x1FFFFFFF,bytes(w*h//2))
mu.mem_write((layer+0x20)&0x1FFFFFFF, struct.pack('<HH',0,0))
s=bytes.fromhex(sys.argv[2])+b'\0'; sb=0x80190000; mu.mem_write(sb&0x1FFFFFFF,s)
stop=0x80190100; mu.mem_write(stop&0x1FFFFFFF,struct.pack('<II',0x1000FFFF,0))
for k in range(len(s)//2):
    mu.mem_write((layer+0xC)&0x1FFFFFFF, struct.pack('<I',sb+2*k))
    mu.reg_write(UC_MIPS_REG_A0,layer); mu.reg_write(UC_MIPS_REG_A1,sb+2*k); mu.reg_write(UC_MIPS_REG_RA,stop); mu.reg_write(UC_MIPS_REG_SP,0x801FF000)
    try: mu.emu_start(ENTRY,stop,count=500000)
    except UcError as e: print('err',e,hex(mu.reg_read(UC_MIPS_REG_PC)))
px=np.frombuffer(rd(buf,w*h//2),np.uint8); img=np.zeros((h,w),np.uint8); img[:,0::2]=(px&15).reshape(h,w//2); img[:,1::2]=(px>>4).reshape(h,w//2)
for r in img[:12]: print(''.join('#' if v else '.' for v in r[:32]))
