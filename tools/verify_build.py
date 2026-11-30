# -*- coding: utf-8 -*-
"""조립 결과 검산: 새 실행 파일에서 «고친 참조를 따라» 표를 찾아 복호 → 빌더가 넣은 토큰과 같은지"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import exepatch as XP, smt2tree as T, nametab as N, exebank as EB


def lui_lo(ex, lui_pc, lo_pc):
    hi = ex.r32(lui_pc) & 0xFFFF; lo = ex.r32(lo_pc) & 0xFFFF
    return ((hi << 16) + (lo - 0x10000 if lo & 0x8000 else lo)) & 0xFFFFFFFF


def table_at(ex, tr):
    if tr == 0: n = lui_lo(ex, 0x8005800C, 0x80058010); l = lui_lo(ex, 0x80058014, 0x80058018)
    else: n = lui_lo(ex, 0x80057FF4, 0x80057FFC); l = lui_lo(ex, 0x80058000, 0x80058008)
    assert tr != 0 or (lui_lo(ex, 0x80056F10, 0x80056F14) == n and lui_lo(ex, 0x80056F08, 0x80056F0C) == l
                       and ((ex.r32(0x80056F10) & 0xFFFF) << 16) + (ex.r32(0x80056FBC) & 0xFFFF) - (0x10000 if ex.r32(0x80056FBC) & 0x8000 else 0) == n), '이름 역조회 참조 어긋남'
    size = 0x3000
    return T.Table(ex.read(n, size), ex.read(l, size)), n, l


ORIG = open(os.path.join(os.path.dirname(HERE), 'work', 'SLPM_869.24'), 'rb').read()


def run(res, items, banks):
    ex = XP.Exe(res['exe']); new = {loc: nn for loc, t, o, nn in items}; bad = 0
    tabs = {tr: table_at(ex, tr)[0] for tr in (0, 4)}
    # 모드6·7
    for mode, (lp, lo1) in {6: (0x80056B18, 0x80056B1C), 7: (0x80056B50, 0x80056B54)}.items():
        a = lui_lo(ex, lp, lo1); B = ex.b[0x800:]; o = a - XP.BASE
        hdr = struct.unpack_from('<H', B, o)[0]; n = (hdr - 2) // 2
        orig = EB.ExeBank(ORIG, mode); first = {}
        for i, of0 in enumerate(orig.offs): first.setdefault(of0, i)
        for i in range(n):
            of = struct.unpack_from('<H', B, o + 2 + 2 * i)[0]
            toks, q = EB.dec_until_term(tabs[0], B, o + hdr + of)
            if toks != new[f'M{mode}:{first[orig.offs[i]]:04d}']: bad += 1; print('다름', mode, i)
    # 이름 표(제자리)
    B = ex.b[0x800:]
    for nt in N.load_all(ORIG):
        first = {}
        for i, p in enumerate(nt.ptrs): first.setdefault(p, i)
        u16 = lambda a: struct.unpack_from('<H', B, a - XP.BASE)[0]
        for i, e in enumerate(nt.entries):
            if e is None: continue
            if nt.kind == 'sep': p = nt.base + u16(nt.offs_at + 2 * i)
            elif nt.kind == 'self': p = nt.base + u16(nt.base + 2 * i)
            else: p = nt.base + u16(nt.base) + u16(nt.base + 2 * (i + 1))
            toks, q = N.NameTable._dec(tabs[nt.tree], B, p)
            if toks != new[f'N{nt.name}:{first[nt.ptrs[i]]:03d}']: bad += 1; print('이름 다름', nt.name, i) if bad < 5 else None
    # PACKA 묶음
    for fid, s0, e0, mode, raw in banks:
        if fid not in res['packa']: continue
        tr = 4 if mode in (4, 5) else 0
        bk = T.Bank(res['packa'][fid], tabs[tr]); r0 = tabs[tr].root_tok(0)
        for i, m in enumerate(bk.msgs):
            if not T.same(m, new[f'M{fid}:{i:04d}'], r0): bad += 1; print('묶음 다름', fid, i) if bad < 8 else None
    # 새 파일(옮김·나눔) 묶음: vtab/split 으로 메시지 → 파일·지역 번호
    toc_new = None
    for fid, s0, e0, mode, raw in banks:
        if fid in res['packa']: continue
        tr = 4 if mode in (4, 5) else 0; r0 = tabs[tr].root_tok(0)
        m = [k for k in range(6) if res['vtab'][k] != 0 and k == {2104: 0, 2105: 1, 2106: 2, 2107: 3, 2098: 4, 2099: 5}[fid]][0]
        nmsg = len(T.Bank(raw, T.Table.from_exe(ORIG, tr)).msgs); sp = res['split'][m]
        parts = {}
        for v in (m, 8 + m):
            f = res['vtab'][v]
            if v >= 8 and sp == 0xFFFF: continue
            parts[v] = T.Bank(res['newfiles'][f - 2145] + bytes(64), tabs[tr])
        for i in range(nmsg):
            v, loc = (m, i) if i < sp else (8 + m, i - sp)
            if not T.same(parts[v].msgs[loc], new[f'M{fid}:{i:04d}'], r0): bad += 1; print('새 파일 묶음 다름', fid, i) if bad < 8 else None
        if max(len(res['newfiles'][res['vtab'][v] - 2145]) for v in parts) > 32768: bad += 1; print('⛔ 32KB 넘는 새 파일', fid)
    print('검산', '통과' if bad == 0 else f'⛔ {bad}건')
    return bad
