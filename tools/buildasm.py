# -*- coding: utf-8 -*-
r"""build.py 의 조립 단계 (2026-11-29, docs §17) — assemble_all(exe, banks, items, trees, ko)
→ dict(exe=bytes, packa={내 tab 번호: bytes(제자리, 원래 섹터 크기)}, newfiles=[bytes…](로더 번호 2145~), overlays={'BIN/X.BIN': bytes}, log=[…])"""
import os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import exepatch as XP
import assemble as AS
import krcodec as K
import smt2tree as T
import nametab as N
import exebank as EB

FMT = re.compile(r'%[-0-9]*[sdxXcu]')


NAME_BOARD = 0x800EAF64                 # 이름 입력판 표: 줄 r 칸 c = +28r+2c (SJIS), 칸 0~9 가나 · 10~12 영숫자 · 13 끝
NB_CHO = 'ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ'; NB_VOW = 'ㅏㅣㅜㅡㅔㅗㅓㅕㅛㅠ'
NB_SKIP = set('뎌됴듀뵤텨툐퓨쵸')        # 작은 글꼴 빈자리 모자람(160 B) → 거의 안 쓰는 음절은 빈칸


def name_board_row(r):
    """줄 r 의 칸 0~9: 0~13 줄 = 자음 × 모음 10칸, 14·15 줄 = 빈칸. (영숫자 칸 10~12 는 원본 그대로 — 단 14줄 칸 10 «ヴ» 는 빈칸)"""
    ci = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ'.index; vi = 'ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ'.index
    if r < 14: cells = [chr(0xAC00 + (ci(NB_CHO[r]) * 21 + vi(v)) * 28) for v in NB_VOW]
    if r < 14: cells = ['　' if ch in NB_SKIP else ch for ch in cells]
    else: cells = ['　'] * 10
    return cells + (['　'] if r == 14 else [])


def name_board_syllables():
    return [ch for r in range(14) for ch in name_board_row(r) if ch != '　']


def sys_bytes(s, normalize):
    """시스템 문장 한 줄 → SJIS 바이트(서식 %s 는 반각 그대로)"""
    out = bytearray(); k = 0
    for m in FMT.finditer(s):
        out += _sys_chars(normalize(s[k:m.start()])); out += m.group(0).encode('ascii'); k = m.end()
    out += _sys_chars(normalize(s[k:]))
    return bytes(out)


def _sys_chars(s):
    b = bytearray()
    for ch in s:
        c = K.enc_char(ch)
        if c > 0xFF and not (0x8140 <= c <= 0x9872): raise ValueError(f'글꼴 밖 글자 {ch!r}')
        b += bytes([c]) if c <= 0xFF else bytes([c >> 8, c & 0xFF])
    return bytes(b)


def assemble_all(exe0, banks, items, trees, ko, normalize):
    ex = XP.Exe(exe0); pool = XP.Pool(); log = []
    new = {loc: n for loc, t, o, n in items}
    pairs = XP.lui_pairs(XP.Exe(exe0))
    # 글꼴: 한글 2,350 + 조사 표식 5칸(대체 그림 = 받침 있는 꼴)
    K.patch_font(ex.b)
    for k, ch in enumerate(AS.josa_glyph_text()): K.write_glyph(ex.b, AS.MARK0 + k, K.glyph12(ch))
    import kpunct                                    # 한국식 말줄임: «…»(0x8163) = 원본 «．»(0x8144) 점을 바닥선에 셋 (행 0 은 원본 그대로 — 이웃 비트)
    g = kpunct.ellipsis_glyph(K.read_glyph(exe0, 0x8144)).tolist(); g[0] = K.read_glyph(exe0, 0x8163)[0]
    K.write_glyph(ex.b, 0x8163, g)
    p0 = XP.BASE + AS.slot_byte(AS.POOL_FIRST) - 0x800; p1 = XP.BASE + AS.slot_byte(0x9940, end=True) - 0x800
    pool.add(p0, p1, '글꼴 꼬리'); log.append(f'풀 글꼴 꼬리 {p0:08X}~{p1:08X} ({p1 - p0} B)')
    # 트리
    for tr in (0, 4):
        nodeA, leafA, cap = T.TREES[tr]; t = trees[tr]; n = len(t.node)
        if n <= cap:
            ex.write(nodeA, t.node); ex.write(leafA, t.leaf); log.append(f'트리{tr} 제자리 {n}/{cap} B')
        else:
            na = pool.alloc(n, 4, f'트리{tr} 노드'); la = pool.alloc(n, 4, f'트리{tr} 잎')
            ex.write(na, t.node); ex.write(la, t.leaf)
            h1 = XP.relocate(ex, pairs, nodeA, cap, na); h2 = XP.relocate(ex, pairs, leafA, cap, la)
            # ★옛 트리0 노드 첫 4바이트(0x80117EC4 = 0x8000·0xC003)는 원본 모드 표(0x80117CC8)를 캐시 0xFE·0xFF 로 읽을 때
            #   나오는 «로더가 무시하는 번호» — 덮으면 엉뚱한 파일을 대사 버퍼에 싣는다 → 빈 자리에서 뺌(2026-11-29)
            keep = 4 if nodeA == AS.MODETAB + 2 * 0xFE else 0
            pool.add(nodeA + keep, nodeA + cap, f'옛 트리{tr} 노드'); pool.add(leafA, leafA + cap, f'옛 트리{tr} 잎')
            log.append(f'트리{tr} 옮김 {n} B → 노드 {na:08X} 잎 {la:08X} (참조 {[hex(x[1]) for x in h1]} {[hex(x[1]) for x in h2]})')
    code0 = trees[0].codes()
    # 이름 표(제자리)
    for nt in N.load_all(exe0):
        code = trees[nt.tree].codes()
        ents = [None if e is None else new[f'N{nt.name}:{i:03d}'] for i, e in enumerate(nt.entries)]
        head, body = AS.enc_nametable(code, nt, ents, nt.base)
        if nt.kind == 'sep':
            if len(body) > nt.end - nt.base: raise SystemExit(f'⛔ 이름 표 {nt.name} 넘침 {len(body)} > {nt.end - nt.base}')
            ex.write(nt.offs_at, head); ex.write(nt.base, body + bytes(nt.end - nt.base - len(body)))
        else:
            if nt.kind == 'self': assert struct.unpack_from('<H', head, 0)[0] == len(head)
            if len(head) + len(body) > nt.end - nt.base: raise SystemExit(f'⛔ 이름 표 {nt.name} 넘침 {len(head) + len(body)} > {nt.end - nt.base}')
            ex.write(nt.base, head + body + bytes(nt.end - nt.base - len(head) - len(body)))
    log.append('이름 표 10개 제자리')
    # 실행 파일 묶음 6·7
    for bk in EB.load_all(exe0):
        msgs = [new[f'M{bk.mode}:{i:04d}'] for i in range(len(bk.msgs))]
        blob = AS.enc_exebank(code0, bk, msgs); cap = bk.cap_end - bk.start
        if len(blob) <= cap: ex.write(bk.start, blob + bytes(cap - len(blob))); log.append(f'모드{bk.mode} 제자리 {len(blob)}/{cap}')
        else:
            na = pool.alloc(len(blob), 4, f'모드{bk.mode} 묶음'); ex.write(na, blob)
            h = XP.relocate(ex, pairs, bk.start, cap, na); pool.add(bk.start, bk.cap_end, f'옛 모드{bk.mode}')
            log.append(f'모드{bk.mode} 옮김 {len(blob)} B → {na:08X} (참조 {[hex(x[1]) for x in h]})')
    # PACKA 대사 묶음
    tabs_old = {0: T.Table.from_exe(exe0, 0), 4: T.Table.from_exe(exe0, 4)}
    modetab = [ex.r16(AS.MODETAB + 2 * m) for m in range(6)]          # 로더 번호(= 내 tab 번호 − 1)
    packa = {}; newfiles = []; split = [0xFFFF] * 8; subv = [0] * 8
    # ★VTAB = 원래 모드 표 «256칸 전부»의 원본 값(2026-11-29 첫 대사 깨짐): 캐시 바이트가 0xFE·0xFF(무효)일 때
    #   원본은 표 밖(0x80117EC4 트리0 노드 = 0x8000·0xC003)을 읽어 로더가 아무것도 안 싣는데, 16칸 VTAB 은 그 자리에서
    #   다른 자료(22085…)를 읽어 PACKA 목차 밖 섹터를 묶음 버퍼에 실었다 → 어떤 캐시 값이든 원본과 같은 번호가 되게 원본 바이트 복사.
    E0B = 0x80010000 - 0x800
    vtab = [struct.unpack_from('<H', exe0, AS.MODETAB + 2 * i - E0B)[0] for i in range(256)]
    assert vtab[:6] == modetab and vtab[0xFE:] == [0x8000, 0xC003], (vtab[:6], vtab[0xFE:])
    for fid, s0, e0, mode, raw in banks:
        tr = 4 if mode in (4, 5) else 0; t = trees[tr]; code = t.codes(); r0 = t.root_tok(0)
        nmsg = len(T.Bank(raw, tabs_old[tr]).msgs)
        msgs = [new[f'M{fid}:{i:04d}'] for i in range(nmsg)]
        whole = AS.enc_bank(code, r0, msgs)
        m = next(k for k in range(6) if modetab[k] + 1 == fid)
        if len(whole) <= min(AS.BANK_MAX, (e0 - s0) * 2048):
            packa[fid] = whole + bytes((e0 - s0) * 2048 - len(whole)); log.append(f'#{fid}(모드{m}) 제자리 {len(whole)} B'); continue
        if len(whole) <= AS.BANK_MAX:
            vtab[m] = 2145 + len(newfiles); newfiles.append(whole); log.append(f'#{fid}(모드{m}) 새 파일 {vtab[m]} ({len(whole)} B)'); continue
        lo, hi = 1, nmsg - 1                                       # 앞쪽이 32KB 안에 드는 가장 큰 지점
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if len(AS.enc_bank(code, r0, msgs[:mid])) <= AS.BANK_MAX: lo = mid
            else: hi = mid - 1
        A = AS.enc_bank(code, r0, msgs[:lo]); Bb = AS.enc_bank(code, r0, msgs[lo:])
        if len(Bb) > AS.BANK_MAX: raise SystemExit(f'⛔ #{fid} 셋으로 나눠야 함')
        vtab[m] = 2145 + len(newfiles); newfiles.append(A)
        split[m] = lo; subv[m] = 8 + m; vtab[8 + m] = 2145 + len(newfiles); newfiles.append(Bb)
        log.append(f'#{fid}(모드{m}) 나눔 {lo}번 앞 {len(A)} B · 뒤 {len(Bb)} B → 파일 {vtab[m]}·{vtab[8 + m]}')
    # 묶음 훅 + VTAB — ★나누기·새 파일이 있을 때만(2026-11-29 첫 대사 깨짐 격리: 필요 없으면 원본 로드 코드 그대로 = PoC 와 같은 경로)
    bankhook = any(x != 0xFFFF for x in split) or vtab[:6] != modetab
    if not bankhook:
        log.append('묶음 훅 안 넣음(나누기·새 파일 없음 — 원본 로드 코드 그대로)')
    else:
      tab_at = pool.alloc(256 * 2 + 8 * 2 + 8, 4, 'VTAB·SPLIT')
      ex.write(tab_at, struct.pack('<256H', *vtab)); split_at = tab_at + 512
      ex.write(split_at, struct.pack('<8H', *split) + bytes(subv))
      cave = pool.alloc(4 * 64, 4, '묶음 훅'); code_b = AS.asm_bankload(cave, split_at, tab_at); assert len(code_b) <= 4 * 64, len(code_b); ex.write(cave, code_b)
      a = XP.Asm(0x80056A74); a.j(cave); a.nop(); ex.write(0x80056A74, a.bytes())
      hi_, lo_ = XP.hi_lo(tab_at)
      ex.w32(0x80051E44, (ex.r32(0x80051E44) & 0xFFFF0000) | hi_); ex.w32(0x80051E48, (ex.r32(0x80051E48) & 0xFFFF0000) | lo_)
      log.append(f'묶음 훅 {cave:08X} ({len(code_b)} B) · VTAB {tab_at:08X} {vtab[:6]} 뒤쪽 {vtab[8:14]} · 나누기 {split[:6]}')
    # 목차(새 파일 있을 때만 옮김)
    if newfiles:
        toc = [ex.r16(AS.TOC_OLD + 2 * i) for i in range(AS.TOC_N)]
        end = toc[-1]
        for f in newfiles: end += (len(f) + 2047) // 2048; toc.append(end)
        na = pool.alloc(2 * len(toc), 4, '목차'); ex.write(na, struct.pack('<%dH' % len(toc), *toc))
        h = XP.relocate(ex, pairs, AS.TOC_OLD, 2 * AS.TOC_N, na)
        assert [x[1] for x in h] == [0x80021B90], h
        log.append(f'목차 옮김 → {na:08X} ({len(toc)}칸, PACKA 끝 섹터 {end})')
    # 조사 훅
    flag = pool.alloc(4, 4, '조사 깃발'); ex.write(flag, bytes(4))
    jt = []
    for yes, no in AS.JOSA:
        for f in (0, 1, 2):                                       # 깃발 0=받침 없음 1=있음 2=ㄹ
            ch = no if f == 0 else ('' if (yes == '으' and f == 2) else yes)
            jt.append(K.SLOT[ch] if ch else 0)
    jt_at = pool.alloc(len(jt) * 2, 4, '조사 표'); ex.write(jt_at, struct.pack('<%dH' % len(jt), *jt))
    bm = AS.josa_bitmap(); bm_at = pool.alloc(len(bm), 4, '받침 표'); ex.write(bm_at, bm)
    dg_at = pool.alloc(10, 4, '숫자 받침'); ex.write(dg_at, bytes(AS.DIGIT_FLAG))
    jcave = pool.alloc(4 * 120, 4, '조사 훅'); jb = AS.asm_josa(jcave, flag, jt_at, bm_at, dg_at); assert len(jb) <= 4 * 120, len(jb); ex.write(jcave, jb)
    a = XP.Asm(0x80058244); a.j(jcave); a.nop(); ex.write(0x80058244, a.bytes())
    log.append(f'조사 훅 {jcave:08X} ({len(jb)} B)')
    # 10×10 층 한글 글자 묶음 (2026-11-29 파티 패널 이름·적 이름판 깨짐) — 이름 종류 음절만(빈자리 한도)
    pre = ('N악마이름', 'N종족', 'N인물', 'SEXE:801FBD', 'N지역', 'N칵테일')      # 아이템·마법까지는 빈 자리 모자람(6.6KB) → 없는 음절은 빈 글자
    syl10 = sorted({c for l, v in ko.items() if l.startswith(pre) for c in re.sub(r'\{[^}]*\}', '', v) if c in K.SLOT} | set(name_board_syllables()))   # + 이름 입력판 음절(파티 패널 작은 글꼴에도 있어야)
    t10, b10 = AS.font10_bank(syl10)
    t10_at = pool.alloc(len(t10), 4, '10×10 코드 표'); ex.write(t10_at, t10)
    b10_at = pool.alloc_mod(len(b10), AS.IDX2_BASE[2], 25, '10×10 한글 묶음'); ex.write(b10_at, b10)   # 둘째 렌더러: 번호×100비트로 닿게
    b8 = AS.font8_bank(syl10); b8_at = pool.alloc_mod(len(b8), AS.IDX2_BASE[1], 10, '8×10 한글 묶음'); ex.write(b8_at, b8)
    b88 = AS.font8_bank(syl10, 8); b88_at = pool.alloc_mod(len(b88), AS.IDX2_BASE[0], 8, '8×8 한글 묶음', below=True); ex.write(b88_at, b88)   # 글꼴 자료보다 앞이면 번호 음수 → 렌더러의 srl 로 0xA0…(같은 RAM 미러)
    fi = pool.alloc(4 * 80, 4, '10×10·8×10·8×8 글자 훅'); fi_b = AS.asm_font10_index(fi, t10_at, len(syl10), b10_at, b8_at, b88_at); assert len(fi_b) <= 4 * 80, len(fi_b); ex.write(fi, fi_b)
    a = XP.Asm(AS.GLYPH_IDX); a.j(fi); a.nop(); ex.write(AS.GLYPH_IDX, a.bytes())
    cv = pool.alloc(4 * 24, 4, '반각 변환 훅'); cv_b = AS.asm_conv(cv); assert len(cv_b) <= 4 * 24, len(cv_b); ex.write(cv, cv_b)
    a = XP.Asm(AS.CONV_FN); a.j(cv); a.nop(); ex.write(AS.CONV_FN, a.bytes())
    offs = [(b - base) * 8 // bits for b, base, bits in zip((b88_at, b8_at, b10_at), AS.IDX2_BASE, AS.IDX2_BITS)]
    for b, base, bits in zip((b88_at, b8_at, b10_at), AS.IDX2_BASE, AS.IDX2_BITS): assert (b - base) * 8 % bits == 0
    off_at = pool.alloc(12, 4, '둘째 렌더러 묶음 번호'); ex.write(off_at, struct.pack('<3i', *offs))
    i2 = pool.alloc(4 * 48, 4, '둘째 렌더러 글자 번호 훅'); i2_b = AS.asm_idx2(i2, t10_at, len(syl10), off_at); assert len(i2_b) <= 4 * 48, len(i2_b); ex.write(i2, i2_b)
    assert ex.r32(AS.IDX2_CALL) == (3 << 26) | ((AS.IDX2_FN >> 2) & 0x3FFFFFF)
    a = XP.Asm(AS.IDX2_CALL); a.jal(i2); ex.write(AS.IDX2_CALL, a.bytes())
    log.append(f'둘째 렌더러 훅 {i2:08X} · 묶음 번호 {offs}')
    # (11-30) 반각 진행 훅(asm_str2_adv)은 전투 무늬가 원본도 같아 헛짚은 것 → 하스피 «쓸모없으면 유지하지마» 로 뺌
    hf = pool.alloc(4 * 40, 4, '반각→전각 훅'); hf_b = AS.asm_h2f(hf); assert len(hf_b) <= 4 * 40, len(hf_b); ex.write(hf, hf_b)
    a = XP.Asm(AS.H2F_FN); a.j(hf); a.nop(); ex.write(AS.H2F_FN, a.bytes())
    log.append(f'반각→전각 훅 {hf:08X} ({len(hf_b)} B)')
    log.append(f'8×10 한글 묶음 {b8_at:08X} ({len(b8)} B) · 반각 변환 훅 {cv:08X}')
    log.append(f'10×10 한글 {len(syl10)}자 묶음 {b10_at:08X} ({len(b10)} B) · 훅 {fi:08X} ({len(fi_b)} B)')
    # 시스템 문장(제자리)
    overlays = {}; nsys = 0
    for ln in open(os.path.join(ROOT, 'work', 'sysstr.tsv'), encoding='utf-8').read().splitlines()[1:]:
        sid, f, addr, nb, nref, jp = ln.split('\t')
        loc = f'S{f.replace("BIN/", "").replace(".BIN", "").replace("SLPM_869.24", "EXE")}:{addr}'
        if loc not in ko: continue
        b = sys_bytes(ko[loc], normalize); nb = int(nb); a_ = int(addr, 16)
        if len(b) > nb: raise SystemExit(f'⛔ {loc} 시스템 문장 넘침 {len(b)} > {nb}')
        if f == 'SLPM_869.24': ex.write(a_, b + bytes(nb - len(b)))
        else:
            if f not in overlays: overlays[f] = bytearray(open(os.path.join(ROOT, 'work', 'files', f), 'rb').read())
            o = a_ - 0x801E40F8; overlays[f][o:o + nb] = b + bytes(nb - len(b))
        nsys += 1
    log.append(f'시스템 문장 {nsys}줄 제자리 · 풀 남음 {pool.left()} B')
    # 이름 입력판(0x800EAF64, 16줄×14칸 SJIS) — 조합 없이 자음 줄 × 모음 칸 완성 음절(2026-11-30 하스피 «안 2»), 영숫자 칸은 그대로
    for r in range(16):
        row = NAME_BOARD + 28 * r
        cells = name_board_row(r)
        for c, ch in enumerate(cells):
            code = K.SLOT[ch] if ch != '　' else 0x8140
            ex.write(row + 2 * c, bytes([code >> 8, code & 0xFF]))
    log.append('이름 입력판 한글(자음 14줄 × ㅏㅣㅜㅡㅔㅗㅓㅕㅛㅠ)')
    for a_, n_, why, src in pool.log: log.append(f'  배정 {a_:08X} {n_:5d} B {why} ← {src}')
    return dict(exe=bytes(ex.b), packa=packa, newfiles=newfiles, overlays={k: bytes(v) for k, v in overlays.items()}, log=log,
                vtab=vtab, split=split, bankhook=bankhook)
