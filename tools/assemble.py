# -*- coding: utf-8 -*-
r"""조립기 (2026-11-29, docs §17) — 새 트리·부호화 결과를 실행 파일·PACKA·오버레이 바이트로

풀(빈 자리): 글꼴 꼬리(한글 2,350 뒤, 표식 5칸 뒤 0x9545 칸 ~ 0x9940 칸 앞) + 옮겨서 비운 옛 자리.
옮기는 것(넘칠 때만): 트리0·트리4 표, 모드6·7 묶음, PACKA 목차(새 파일 있을 때).
이름 표·시스템 문장 = 제자리만(넘치면 오류 — 이름 표 참조에 분기 지연 슬롯 lui 가 섞여 자동 옮기기 위험).
훅:
  ① 조사(0x80058244 문자열 출력 입구): 직전 글자 받침 기억 → 표식 0x9540~0x9544 를 은/는·이/가·을/를·과/와·(으) 로
  ② 묶음 읽기(0x80056A74 → 동굴): 가상 묶음 번호 v(나누기 지점 넘으면 8+모드) · 파일 = VTAB[v] · 0x80051E44 되돌아가기도 VTAB
"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import exepatch as XP
import krcodec as K
import smt2tree as T
import nametab as N
import exebank as EB

BANK_MAX = int(os.environ.get('SMT2_BANKMAX', 32768))   # 시험용으로만 낮춤(나누기 경로 검증)
TOC_OLD, TOC_N = 0x800E891C, 2146                  # u16 × 2146 (파일 0..2144 + 끝), 참조 0x80021B8C/90 한 곳
MODETAB = 0x80117CC8
MARK0 = 0x9540                                      # 조사 표식 SJIS 0x9540~0x9544
JOSA = [('은', '는'), ('이', '가'), ('을', '를'), ('과', '와'), ('으', '')]   # (받침 있음, 없음) — 5번 = (으)로 의 «으»
JOSA_TEXT = {('은', '는'): 0, ('는', '은'): 0, ('이', '가'): 1, ('가', '이'): 1, ('을', '를'): 2, ('를', '을'): 2,
             ('과', '와'): 3, ('와', '과'): 3, ('으', ''): 4}
POOL_FIRST = 0x9545                                 # 이 칸부터 글꼴 끝(0x9940 칸 앞)까지 풀


def slot_byte(code, end=False):
    bit = K.FONT_BIT0 + K.fontidx_code(code) * 144
    return (bit + 7) // 8 if not end else bit // 8


def fbyte_to_ram(o): return o - 0x800 + XP.BASE


# ── 조사 받침 표 ──────────────────────────────────────────────
def batchim_flag(ch):
    j = (ord(ch) - 0xAC00) % 28
    return 0 if j == 0 else (2 if j == 8 else 1)          # 8 = ㄹ


def josa_bitmap():
    lo = K.fontidx_code(0x889F); hi = K.fontidx_code(K.SLOT[K.SYL[-1]])
    bm = bytearray((hi - lo + 1 + 3) // 4)
    for ch in K.SYL:
        fi = K.fontidx_code(K.SLOT[ch]) - lo
        bm[fi >> 2] |= batchim_flag(ch) << ((fi & 3) * 2)
    return bytes(bm)


DIGIT_FLAG = [1, 2, 0, 1, 0, 0, 1, 2, 2, 0]                 # 영 일 이 삼 사 오 육 칠 팔 구


def josa_glyph_text():
    return '은이을과으'


# ── 훅 코드 ───────────────────────────────────────────────────
def asm_josa(at, flag_addr, jt_addr, bm_addr, dig_addr):
    """문자열 그리기 입구(0x80058244, a0 = SJIS 문자열). 한 번 훑으며 표식(0x9540~44)을 «바로 앞 글자» 받침대로 바꿈.
    문자열 첫 표식은 앞 호출에서 남긴 깃발로(대사는 한 글자씩 그림). 빈 조사(받침 없을 때 «(으)»)는 뒤를 당겨 지움.
    끝에 마지막 글자 받침 깃발 저장. (2026-11-29: 전투 메시지처럼 통째로 그리는 문장 가운데 표식도 — «호크은» 고침)"""
    a = XP.Asm(at)
    a.move('t0', 'a0'); a.la('t3', flag_addr); a.lbu('t5', 0, 't3')        # t5 = 현재 받침 깃발
    a.L('loop'); a.lbu('t1', 0, 't0'); a.beq('t1', 'zero', 'end'); a.nop()
    a.sltiu('t2', 't1', 0x81); a.beq('t2', 'zero', 'two'); a.nop()
    a.move('t6', 't1'); a.addiu('t7', 'zero', 1); a.beq('zero', 'zero', 'cls'); a.nop()   # 1바이트 글자
    a.L('two'); a.lbu('t3', 1, 't0'); a.sll('t6', 't1', 8); a.or_('t6', 't6', 't3'); a.addiu('t7', 'zero', 2)
    a.addiu('t2', 'zero', MARK0 >> 8); a.bne('t1', 't2', 'cls'); a.nop()
    a.addiu('t1', 't3', -(MARK0 & 0xFF)); a.sltiu('t2', 't1', 5); a.beq('t2', 'zero', 'cls'); a.nop()
    # 표식: 조사 표 (k*3+깃발)*2
    a.sll('t4', 't1', 1); a.addu('t4', 't4', 't1'); a.addu('t4', 't4', 't5'); a.sll('t4', 't4', 1)
    a.la('t2', jt_addr); a.addu('t4', 't4', 't2'); a.lhu('t4', 0, 't4')
    a.bne('t4', 'zero', 'put'); a.nop()
    # 빈 조사: 뒤를 2바이트 당김(끝 0 포함), 같은 자리 다시 봄
    a.move('t2', 't0')
    a.L('mv'); a.lbu('t3', 2, 't2'); a.sb('t3', 0, 't2'); a.bne('t3', 'zero', 'mv'); a.addiu('t2', 't2', 1)
    a.beq('zero', 'zero', 'loop'); a.nop()
    a.L('put'); a.srl('t2', 't4', 8); a.sb('t2', 0, 't0'); a.sb('t4', 1, 't0'); a.move('t6', 't4')
    # 받침 깃발 계산(t6 = 글자) → t5
    a.L('cls'); a.move('t5', 'zero')
    a.ori('t2', 'zero', 0x889F); a.subu('t1', 't6', 't2')
    a.ori('t2', 'zero', K.SLOT[K.SYL[-1]] - 0x889F + 1)
    a.sltu('t2', 't1', 't2'); a.beq('t2', 'zero', 'notko'); a.nop()
    a.srl('t1', 't6', 8); a.addiu('t1', 't1', -0x88)
    a.sll('t2', 't1', 7); a.sll('t3', 't1', 5); a.addu('t2', 't2', 't3'); a.sll('t3', 't1', 4); a.addu('t2', 't2', 't3')
    a.sll('t3', 't1', 3); a.addu('t2', 't2', 't3'); a.sll('t3', 't1', 2); a.addu('t2', 't2', 't3'); a.addu('t2', 't2', 't1')  # ×189
    a.andi('t1', 't6', 0xFF); a.addu('t2', 't2', 't1'); a.addiu('t2', 't2', -0x9F)
    a.srl('t1', 't2', 2); a.la('t3', bm_addr); a.addu('t1', 't1', 't3'); a.lbu('t1', 0, 't1')
    a.andi('t2', 't2', 3); a.sll('t2', 't2', 1); a.srlv('t1', 't1', 't2'); a.andi('t5', 't1', 3)
    a.beq('zero', 'zero', 'adv'); a.nop()
    a.L('notko')                                                          # 전각 숫자 0x824F~0x8258 · 반각 숫자
    a.ori('t2', 'zero', 0x824F); a.subu('t1', 't6', 't2'); a.sltiu('t2', 't1', 10); a.bne('t2', 'zero', 'dig'); a.nop()
    a.addiu('t1', 't6', -0x30 & 0xFFFF); a.sltiu('t2', 't1', 10); a.beq('t2', 'zero', 'adv'); a.nop()
    a.L('dig'); a.la('t3', dig_addr); a.addu('t1', 't1', 't3'); a.lbu('t5', 0, 't1')
    a.L('adv'); a.addu('t0', 't0', 't7'); a.beq('zero', 'zero', 'loop'); a.nop()
    a.L('end'); a.la('t3', flag_addr); a.sb('t5', 0, 't3')
    a.addiu('sp', 'sp', -0x18 & 0xFFFF); a.lui('v0', 0x801D); a.j(0x8005824C); a.nop()
    return a.bytes()


def asm_bankload(at, split_addr, vtab_addr):
    """0x80056A74 에서 뛰어옴. t0 = 메시지 번호(<0x6000). s4·s5·s6 = 0x801D (이미 세팅). 끝 → 0x80056B08 (a3=버퍼, v1=머리)"""
    a = XP.Asm(at)
    a.srl('a1', 't0', 12); a.andi('v0', 't0', 0xFFF)                    # 모드 · 번호
    a.la('t1', split_addr); a.sll('t2', 'a1', 1); a.addu('t2', 't1', 't2'); a.lhu('t3', 0, 't2')
    a.move('s1', 'a1')
    a.sltu('t4', 'v0', 't3'); a.bne('t4', 'zero', 'keep'); a.nop()
    a.subu('v0', 'v0', 't3'); a.addu('t2', 't1', 'a1'); a.lbu('s1', 16, 't2')        # SUBV[모드] = split+16+모드
    a.L('keep')
    a.lui('t5', 0x801D); a.sh('v0', 0x1452, 't5'); a.sh('a1', 0x1450, 't5')
    a.lui('t5', 0x8020); a.lbu('t6', -0x2106 & 0xFFFF, 't5')
    a.beq('t6', 's1', 'have'); a.nop()
    a.la('t1', vtab_addr); a.sll('t2', 's1', 1); a.addu('t2', 't1', 't2'); a.lhu('a0', 0, 't2')
    a.lui('t5', 0x801D); a.lw('a1', 0x16D0, 't5')
    a.lui('a2', 0x8005); a.addiu('a2', 'a2', 0x1040)
    a.lui('s0', 0x8020)
    a.jal(0x80021D28); a.sw('zero', -0x2528 & 0xFFFF, 's0')
    a.lw('v1', -0x2528 & 0xFFFF, 's0'); a.bne('v1', 'zero', 'loaded'); a.nop()
    a.L('wait'); a.jal(0x801FAE10); a.nop(); a.jal(0x800CCA98); a.move('a0', 'zero')
    a.lw('v1', -0x2528 & 0xFFFF, 's0'); a.beq('v1', 'zero', 'wait'); a.nop()
    a.L('loaded'); a.lui('t5', 0x8020); a.sb('s1', -0x2106 & 0xFFFF, 't5')
    a.L('have'); a.lui('t5', 0x801D); a.lw('a3', 0x16D0, 't5'); a.lhu('v1', 0, 'a3')
    a.j(0x80056B08); a.nop()
    return a.bytes()


# ── 부호화 ───────────────────────────────────────────────────
def enc_bank(code, root0, msgs):
    """PACKA 묶음(머리 = 2+2n) — 마지막 메시지 뒤 패딩 니블 규칙은 smt2tree.encode_msgs 그대로"""
    data, offs = T.encode_msgs(code, msgs, root0)
    hdr = 2 + 2 * len(msgs)
    assert max(offs) < 0x10000
    return struct.pack('<H', hdr) + b''.join(struct.pack('<H', o) for o in offs) + data


def enc_exebank(code, bk, msgs):
    """실행 파일 묶음: 같은 오프셋(별칭)은 한 번만, 오프셋표 원래 순서·별칭 구조 유지"""
    uniq = {}; body = bytearray(); offs = []
    for of, m in zip(bk.offs, msgs):
        if of not in uniq: uniq[of] = len(body); body += N.encode_entry(code, m)
        offs.append(uniq[of])
    return struct.pack('<H', bk.hdr) + b''.join(struct.pack('<H', o) for o in offs) + bytes(body)


def enc_nametable(code, nt, entries, base):
    """제자리 이름 표 바이트(오프셋표 + 본문) — 빈 칸(오프셋 0)은 원래 값, 같은 문장 별칭 유지"""
    uniq = {}; body = bytearray(); rel = []
    for p, e in zip(nt.ptrs, entries):
        if e is None: rel.append(None); continue
        if p not in uniq: uniq[p] = len(body); body += N.encode_entry(code, e)
        rel.append(uniq[p])
    n = len(nt.ptrs)
    if nt.kind == 'sep':
        offs = [(base - nt.base if r is None else r) for r in rel]     # sep: 문장 = base + off (빈 칸 없음)
        head = b''.join(struct.pack('<H', o) for o in offs)
        return head, bytes(body)
    hdr = 2 * n + (2 if nt.kind == 'hdr' else 0)
    if nt.kind == 'self': offs = [(0 if r is None else hdr + r) for r in rel]; head = b''.join(struct.pack('<H', o) for o in offs)
    else: offs = [0 if r is None else r for r in rel]; head = struct.pack('<H', hdr) + b''.join(struct.pack('<H', o) for o in offs)
    return head, bytes(body)


# ── 10×10 층의 한글 글자 묶음 (2026-11-29, 파티 패널 이름·적 이름판 깨짐) ───────────────
# 10×10 글꼴(기술자 0x800F81C8·81DC·81F0·8204, 자료 0x800D25D8)은 567칸(기호·가나 줄)뿐 → 한자 줄 칸의 한글은 범위 밖을 읽어 깨짐.
# 이름 층 버퍼는 세로 10줄이라 12×12 로 바꿔 그리면 버퍼를 넘친다 → 갈무리9(9×9) 한글 10×10 묶음 + 글자 위치 함수(0x800484AC) 훅.
FONT10_DESC0, FONT10_N, FONT_DESC_SZ = 0x800F81C8, 4, 0x14
GLYPH_IDX = 0x800484AC                      # (a0 = 결과[바이트 오프셋, 비트], a1 = 층, a2 = 글자) — 첫 두 명령 lw v0,(a1) · move a3,a0
BDF9 = r'C:/claude/utils/font/Galmuri-v2.40.3/Galmuri9.bdf'
_b9 = None


def bdf9():
    global _b9
    if _b9 is None:
        import io
        out = {}; cp = bbx = rows = None
        for line in io.open(BDF9, encoding='utf-8', errors='replace'):
            t = line.strip()
            if t.startswith('ENCODING'): cp = int(t.split()[1])
            elif t.startswith('BBX'): bbx = tuple(map(int, t.split()[1:5]))
            elif t == 'BITMAP': rows = []
            elif t == 'ENDCHAR':
                if cp is not None and rows is not None: w = bbx[0]; out[cp] = (bbx, [int(h, 16) >> (len(h) * 4 - w) if w else 0 for h in rows])
                cp = rows = None
            elif rows is not None and t: rows.append(t)
        _b9 = out
    return _b9


def glyph10(ch):
    """갈무리9 → 10×10 (행 0~8 = 원본 가나 잉크 행 0~8, 열 0~8)"""
    (w, h, x, y), rows = bdf9()[ord(ch)]
    g = [[0] * 10 for _ in range(10)]
    for k, v in enumerate(rows):
        r = 9 - y - h + k
        for c in range(w):
            if v >> (w - 1 - c) & 1:
                assert 0 <= r < 9 and 0 <= x + c < 10, (ch, r, x + c)
                g[r][x + c] = 1
    return g


def font10_bank(syls):
    """→ (u16 SJIS 코드 표, 10×10 글자 묶음 바이트) — 글자 k = 비트 k*100 부터, 마지막 한 칸은 빈 글자"""
    codes = [K.SLOT[ch] for ch in syls]
    bits = []
    for ch in syls:
        for row in glyph10(ch): bits += row
    bits += [0] * 100
    while len(bits) % 8: bits.append(0)
    by = bytes(int(''.join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8))
    return struct.pack('<%dH' % len(codes), *codes), by


BDF7 = r'C:/claude/utils/font/Galmuri-v2.40.3/Galmuri7.bdf'
FONT88_DESC0 = 0x800F8128                   # 8×8 반각 글꼴 기술자 4벌(자료 0x800E8438, 종류 2)
FONT8_DESC0 = 0x800F8178                    # 8×10 반각 글꼴 기술자 4벌(자료 0x800E8078, 종류 2 = 변환표 0x800E8738 로 SJIS → 번호)
CONV_FN = 0x8001D4B8                        # (a0 = 결과 2바이트, a1 = SJIS 글자) — 표에 없는 글자면 표 밖까지 끝없이 훑음(한글 = 쓰레기 글자)
_b7 = None


def bdf7():
    global _b7
    if _b7 is None:
        import io
        out = {}; cp = bbx = rows = None
        for line in io.open(BDF7, encoding='utf-8', errors='replace'):
            t = line.strip()
            if t.startswith('ENCODING'): cp = int(t.split()[1])
            elif t.startswith('BBX'): bbx = tuple(map(int, t.split()[1:5]))
            elif t == 'BITMAP': rows = []
            elif t == 'ENDCHAR':
                if cp is not None and rows is not None: w = bbx[0]; out[cp] = (bbx, [int(h, 16) >> (len(h) * 4 - w) if w else 0 for h in rows])
                cp = rows = None
            elif rows is not None and t: rows.append(t)
        _b7 = out
    return _b7


def glyph8(ch):
    """갈무리7(7×7) → 8×10: 행 1~7, 가로 1픽셀 굵게(원본 반각 글자가 굵은 글씨)"""
    (w, h, x, y), rows = bdf7()[ord(ch)]
    g = [[0] * 8 for _ in range(10)]
    for k, v in enumerate(rows):
        r = 1 + 7 - y - h + k
        for c in range(w):
            if v >> (w - 1 - c) & 1:
                assert 0 <= r < 10 and 0 <= x + c < 7, (ch, r, x + c)
                g[r][x + c] = 1; g[r][x + c + 1] = 1
    return g


def glyph88(ch):
    """갈무리7(7×7) → 8×8: 행 0~6, 가로 1픽셀 굵게"""
    g = glyph8(ch)[1:9]
    assert not any(g[7]), ch
    return g


def font8_bank(syls, h=10):
    bits = []
    for ch in syls:
        for row in (glyph8(ch) if h == 10 else glyph88(ch)): bits += row
    bits += [0] * (8 * h)
    while len(bits) % 8: bits.append(0)
    return bytes(int(''.join(map(str, bits[i:i + 8])), 2) for i in range(0, len(bits), 8))


H2F_FN = 0x8001D5C8                        # 반각 → 전각 문자열 변환(a0 = 결과, a1 = 반각 문자열) — 파티 이름 등(원래 이름은 반각 가나로 저장)
CONV_TAB = 0x800E8738                       # 5바이트 칸: SJIS 2 · 0 · 반각 번호 · 0


IDX2_FN = 0x8004C55C                       # 둘째 글자 렌더러(0x8004C5AC, 그림자 두 색 글씨 — 파티 패널 이름 등)의 글자 번호 함수(a0 = SJIS 글자 → v0 번호)
IDX2_CALL = 0x8004C604                     # 그 유일한 호출 자리(jal) · s2 = 문맥, +8 = 글꼴 번호(0 = 8×8, 1 = 8×10, 2 = 10×10, 3 = 12×12 · 표 0x800F852C/0x800F853C)
IDX2_BASE = (0x800E8438, 0x800E8078, 0x800D25D8)
IDX2_BITS = (64, 80, 100)


def asm_idx2(at, tab_addr, n, off_addr):
    """한글(앞 바이트 0x88~0x9F)이고 글꼴 0~2 면 코드 표에서 k 를 찾아 v0 = 묶음 첫 번호(off[글꼴]) + k (없으면 k = n 빈 글자).
    묶음은 (묶음 − 글꼴 자료) × 8 이 칸 비트의 배수인 자리에 둬서 «번호 × 칸 비트» 로 닿게 함(alloc_mod). 그 밖은 원래 0x8004C55C.
    (2026-11-30 하스피 «파티명만 깨짐»: 이 렌더러는 0x800484AC 를 안 거쳐 10×10 자료로 원래 공식 → 12×12 자료를 폭 10 으로 읽은 쓰레기)"""
    a = XP.Asm(at)
    a.lbu('v1', 0, 'a0'); a.sltiu('v0', 'v1', 0x88); a.bne('v0', 'zero', 'orig'); a.nop()
    a.sltiu('v0', 'v1', 0xA0); a.beq('v0', 'zero', 'orig'); a.nop()
    a.lbu('t0', 8, 's2'); a.sltiu('v0', 't0', 3); a.beq('v0', 'zero', 'orig'); a.nop()
    a.lbu('a1', 1, 'a0'); a.sll('v1', 'v1', 8); a.or_('v1', 'v1', 'a1')
    a.la('t1', tab_addr); a.move('v0', 'zero'); a.ori('a1', 'zero', n)
    a.L('find'); a.beq('v0', 'a1', 'got'); a.nop()
    a.lhu('a0', 0, 't1'); a.beq('a0', 'v1', 'got'); a.nop()
    a.addiu('t1', 't1', 2); a.beq('zero', 'zero', 'find'); a.addiu('v0', 'v0', 1)
    a.L('got'); a.la('t1', off_addr); a.sll('t0', 't0', 2); a.addu('t1', 't1', 't0'); a.lw('t0', 0, 't1')
    a.jr('ra'); a.addu('v0', 'v0', 't0')
    a.L('orig'); a.j(IDX2_FN); a.nop()
    return a.bytes()


STR2_ADV = 0x8004C800                      # 0x8004C7C0(둘째 렌더러 문자열): 글꼴 0·1(반각)은 «addiu s0,s0,1» 로 1바이트씩 — 한글 2바이트면 2


def asm_str2_adv(at):
    """0x8004C800 에서 뛰어옴(그 자리 delay = 원래 lbu v0,(s0) 미리 실행, 무해). s0 = 방금 그린 글자. 앞 바이트 0x88~0x9F 면 +2, 아니면 +1 → 0x8004C804.
    (2026-11-30 하스피 «2편 전투 돌입시 깨져»: 전투 악마 이름판 = 글꼴 0/1 반각 문자열 → 한글 둘째 바이트를 따로 그린 쓰레기)"""
    a = XP.Asm(at)
    a.lbu('v0', 0, 's0'); a.addiu('v1', 'v0', -0x88 & 0xFFFF); a.sltiu('v1', 'v1', 0x18)
    a.addu('s0', 's0', 'v1'); a.j(STR2_ADV + 4); a.addiu('s0', 's0', 1)
    return a.bytes()


def asm_h2f(at):
    """0x8001D5C8 통째 대체: 앞 바이트 0x88~0x9F(한글 칸 SJIS) 는 두 바이트 그대로 옮기고, 나머지는 원래대로 표에서 반각 번호를 찾아 SJIS 2바이트로.
    (2026-11-30 하스피 «파티명만 깨짐»: 한글 이름 두 바이트를 반각 한 글자씩으로 표에서 찾다가 표 밖 쓰레기)"""
    a = XP.Asm(at)
    a.L('loop'); a.lbu('v1', 0, 'a1'); a.beq('v1', 'zero', 'end'); a.nop()
    a.sltiu('v0', 'v1', 0x88); a.bne('v0', 'zero', 'tab'); a.nop()
    a.sltiu('v0', 'v1', 0xA0); a.beq('v0', 'zero', 'tab'); a.nop()
    a.lbu('t0', 1, 'a1'); a.sb('v1', 0, 'a0'); a.sb('t0', 1, 'a0')
    a.addiu('a0', 'a0', 2); a.beq('zero', 'zero', 'loop'); a.addiu('a1', 'a1', 2)
    a.L('tab'); a.la('a2', CONV_TAB)
    a.L('find'); a.lbu('v0', 3, 'a2'); a.beq('v0', 'v1', 'hit'); a.nop()
    a.beq('zero', 'zero', 'find'); a.addiu('a2', 'a2', 5)
    a.L('hit'); a.lbu('v0', 0, 'a2'); a.lbu('t0', 1, 'a2'); a.sb('v0', 0, 'a0'); a.sb('t0', 1, 'a0')
    a.addiu('a0', 'a0', 2); a.beq('zero', 'zero', 'loop'); a.addiu('a1', 'a1', 1)
    a.L('end'); a.jr('ra'); a.sb('zero', 0, 'a0')
    return a.bytes()


def asm_conv(at):
    """0x8001D4B8 입구: 글자(a1) 앞 바이트가 0x88~0x9F(한글 칸)면 표를 훑지 않고 SJIS 두 바이트 그대로 (a0) 에 → 글자 위치 훅이 8×10 한글 묶음에서 꺼냄"""
    a = XP.Asm(at)
    a.lbu('t0', 0, 'a1'); a.sltiu('t1', 't0', 0x88); a.bne('t1', 'zero', 'orig'); a.nop()
    a.sltiu('t1', 't0', 0xA0); a.beq('t1', 'zero', 'orig'); a.nop()
    a.lbu('t1', 1, 'a1'); a.sb('t0', 0, 'a0'); a.sb('t1', 1, 'a0'); a.jr('ra'); a.sb('zero', 2, 'a0')
    a.L('orig'); a.addiu('sp', 'sp', -0x20 & 0xFFFF); a.sw('s1', 0x14, 'sp'); a.j(CONV_FN + 8); a.nop()
    return a.bytes()


def asm_font10_index(at, tab_addr, n, bank_addr, bank8_addr=None, bank88_addr=None):
    """0x800484AC 입구. 10×10(또는 8×10) 기술자이고 글자 앞 바이트 0x88~0x9F 면 코드 표에서 찾아
    (바이트 오프셋 = 묶음 − 글꼴 자료 + k*칸비트/8, 비트) 를 돌려줌(10×10 = 100비트, 8×10 = 80비트). 못 찾으면 빈 글자(k = n). 그 밖은 원래 함수로."""
    a = XP.Asm(at)
    a.lw('v0', 0, 'a1'); a.move('a3', 'a0')                                 # 원래 두 명령
    a.la('t7', FONT10_DESC0); a.subu('t1', 'v0', 't7')
    a.sltiu('t2', 't1', FONT_DESC_SZ * FONT10_N); a.la('t9', bank_addr); a.bne('t2', 'zero', 'ko'); a.nop()
    if bank8_addr is None:
        a.beq('zero', 'zero', 'orig'); a.nop()
    else:
        a.la('t7', FONT8_DESC0); a.subu('t1', 'v0', 't7')
        a.sltiu('t2', 't1', FONT_DESC_SZ * 4); a.la('t9', bank8_addr); a.bne('t2', 'zero', 'ko'); a.nop()
        a.la('t7', FONT88_DESC0); a.subu('t1', 'v0', 't7')
        a.sltiu('t2', 't1', FONT_DESC_SZ * 4); a.beq('t2', 'zero', 'orig'); a.nop()
        a.la('t9', bank88_addr)
    a.L('ko')
    a.lbu('t3', 0, 'a2'); a.sltiu('t4', 't3', 0x88); a.bne('t4', 'zero', 'orig'); a.nop()
    a.sltiu('t4', 't3', 0xA0); a.beq('t4', 'zero', 'orig'); a.nop()
    a.lbu('t4', 1, 'a2'); a.sll('t3', 't3', 8); a.or_('t3', 't3', 't4')       # t3 = 글자 코드
    a.la('t5', tab_addr); a.move('t6', 'zero'); a.ori('t8', 'zero', n)
    a.L('find'); a.beq('t6', 't8', 'got'); a.nop()
    a.lhu('t4', 0, 't5'); a.beq('t4', 't3', 'got'); a.nop()
    a.addiu('t5', 't5', 2); a.beq('zero', 'zero', 'find'); a.addiu('t6', 't6', 1)
    a.L('got')                                                            # t6 = k · 칸 비트 = 가로×세로(기술자)
    a.lhu('t1', 0, 'v0'); a.lhu('t2', 2, 'v0'); a.mult('t1', 't2'); a.mflo('t1'); a.nop(); a.nop()   # mflo 뒤 두 명령 안에 mult 금지(R3000)
    a.mult('t6', 't1'); a.mflo('t1')
    a.srl('t2', 't1', 3); a.andi('t1', 't1', 7)
    a.lw('t5', 0xC, 'v0'); a.subu('t4', 't9', 't5'); a.addu('t2', 't2', 't4')
    a.sw('t2', 0, 'a0'); a.jr('ra'); a.sw('t1', 4, 'a0')
    a.L('orig'); a.j(GLYPH_IDX + 8); a.nop()
    return a.bytes()
