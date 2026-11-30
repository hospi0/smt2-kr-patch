# -*- coding: utf-8 -*-
r"""한글 글자 → SJIS 글꼴 칸 (2026-11-29)

고정 배정: KS X 1001 완성형 2,350 음절을 «제1수준 한자 칸» 0x889F~ 에 KS 순서대로(트레일 0x7F 건너뜀).
  · 허프만 트리라서 칸 위치가 문장 크기와 무관 → 빈도순 배정 필요 없음. 빌드마다 칸이 안 바뀌어 세이브 이름도 안전.
  · 제1수준 한자 칸 2,965개 중 2,350개 사용, 남는 615칸(0x9581~0x9872 부근) + «・» 채움 138칸은 빈 자리(표·문자열 풀 후보).
  · 가나·부호·전각 숫자/영문·반각은 그대로 둔다.
글리프 = 갈무리11 BDF 화소 그대로. 원본 한자 잉크 범위 = 행 1~11, 열 0~10 (12×12 칸, tools 측정 §11) → 그 안에 넣음.
글꼴 = 실행 파일 0x800D4188 − 12비트부터 칸당 144비트(1bpp, 왼쪽 비트 먼저), 칸 번호 = fontidx().

  python tools/krcodec.py          → 자체 검사 + work/글자판_한글.png (원본|한글 글자판)
"""
import io, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)

BDF = r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11.bdf'
EXE_BASE = 0x80010000 - 0x800                       # RAM 주소 − 파일 오프셋
FONT_BIT0 = (0x800D4188 - EXE_BASE) * 8 - 12        # 칸 0 의 시작 비트(파일 기준)
INK_TOP, INK_W = 1, 11                              # 원본 잉크: 행 1~11, 열 0~10
HANGUL = re.compile(r'[\uac00-\ud7a3]')


def fontidx_code(code):
    s1, s2 = code >> 8, code & 0xFF
    return (s1 - 0x81 if s1 < 0xA0 else s1 - 0xC1) * 189 + s2 - 0x40


def ks2350():
    out = []
    for a in range(0xB0, 0xC9):
        for b in range(0xA1, 0xFF):
            out.append(bytes([a, b]).decode('euc-kr'))
    assert len(out) == 2350
    return out


def kanji_slots():
    """제1수준 한자 칸 SJIS 코드 0x889F~0x9872 (트레일 0x40~0xFC, 0x7F 제외) — 2,965개"""
    out = []
    for s1 in range(0x88, 0x99):
        for s2 in range(0x40, 0xFD):
            c = (s1 << 8) | s2
            if s2 == 0x7F or c < 0x889F or c > 0x9872: continue
            out.append(c)
    assert len(out) == 2965, len(out)
    return out


SYL = ks2350()
SLOT = dict(zip(SYL, kanji_slots()))               # 음절 → SJIS 코드
REV = {v: k for k, v in SLOT.items()}


def enc_char(ch):
    """글자 1개 → SJIS 코드(u16). 한글은 고정 칸, 그 밖은 cp932 그대로."""
    if ch in SLOT: return SLOT[ch]
    if HANGUL.match(ch): raise KeyError(f'⛔ 완성형 2,350자 밖 음절 {ch!r}')
    b = ch.encode('cp932')
    return b[0] if len(b) == 1 else (b[0] << 8) | b[1]


def dec_code(code):
    if code in REV: return REV[code]
    try: return (bytes([code]) if code < 0x100 else bytes([code >> 8, code & 0xFF])).decode('cp932')
    except UnicodeDecodeError: return f'{{G:{code:04X}}}'


_bdf = None
def bdf():
    """갈무리11 → {코드포인트: (폭, 높이, x, y, 행 비트 목록)}"""
    global _bdf
    if _bdf is not None: return _bdf
    out = {}; cp = bbx = rows = None
    for line in io.open(BDF, encoding='utf-8', errors='replace'):
        t = line.strip()
        if t.startswith('ENCODING'): cp = int(t.split()[1])
        elif t.startswith('BBX'): bbx = tuple(map(int, t.split()[1:5]))
        elif t == 'BITMAP': rows = []
        elif t == 'ENDCHAR':
            if cp is not None and rows is not None:
                w = bbx[0]; out[cp] = (bbx, [int(h, 16) >> (len(h) * 4 - w) if w else 0 for h in rows])
            cp = rows = None
        elif rows is not None and t: rows.append(t)
    _bdf = out; return out


def glyph12(ch):
    """→ 12×12 0/1 행렬 (원본 잉크 범위 행 1~11·열 0~10 안)"""
    bbx, rows = bdf()[ord(ch)]
    w, h, x, y = bbx
    asc = 11                                        # 갈무리11 한글: 바닥선(y=0) 위 11행 = 원본 행 1~11
    g = [[0] * 12 for _ in range(12)]
    for k, v in enumerate(rows):
        r = INK_TOP + asc - y - h + k
        for c in range(w):
            if v >> (w - 1 - c) & 1:
                cc = x + c
                if not (INK_TOP <= r < INK_TOP + 11 and 0 <= cc < INK_W):
                    raise ValueError(f'⛔ {ch} 잉크가 원본 범위 밖 (행 {r}, 열 {cc})')
                g[r][cc] = 1
    return g


def read_glyph(exe, code):
    b = FONT_BIT0 + fontidx_code(code) * 144
    return [[exe[(b + r * 12 + c) >> 3] >> (7 - ((b + r * 12 + c) & 7)) & 1 for c in range(12)] for r in range(12)]


def write_glyph(exe, code, g):
    b = FONT_BIT0 + fontidx_code(code) * 144
    for r in range(12):
        for c in range(12):
            p = b + r * 12 + c; m = 0x80 >> (p & 7)
            if g[r][c]: exe[p >> 3] |= m
            else: exe[p >> 3] &= ~m & 0xFF


def patch_font(exe, chars=None):
    """exe(bytearray) 의 글꼴에 한글을 그림. chars=None 이면 2,350 전부."""
    for ch in (SYL if chars is None else sorted(set(chars) & set(SLOT))):
        write_glyph(exe, SLOT[ch], glyph12(ch))
    return exe


def selftest():
    exe0 = open(os.path.join(ROOT, 'work', 'SLPM_869.24'), 'rb').read()
    exe = patch_font(bytearray(exe0))
    # 1) 그려 넣은 칸을 다시 읽어 같은지 2) 글꼴 칸 밖 바이트 무변경
    for ch in SYL: assert read_glyph(exe, SLOT[ch]) == glyph12(ch), ch
    lo = FONT_BIT0 // 8 + fontidx_code(0x889F) * 18; hi = (FONT_BIT0 + (fontidx_code(0x9872) + 1) * 144 + 7) // 8
    diff = [i for i in range(len(exe)) if exe[i] != exe0[i]]
    assert diff and lo <= diff[0] and diff[-1] < hi, (hex(diff[0]), hex(diff[-1]), hex(lo), hex(hi))
    assert all(read_glyph(exe, c) == read_glyph(exe0, c) for c in (0x8140, 0x82A0, 0x8340, 0x8149, 0x824F, 0x9873)), '이웃 칸 변함'
    last = SLOT[SYL[-1]]
    print(f'OK 2,350음절 → 0x889F~0x{last:04X}, 바뀐 파일 범위 0x{diff[0]:X}~0x{diff[-1]:X} (글꼴 칸 안), 남는 한자 칸 {2965-2350}')
    # 글자판 미리보기: 칸마다 원본 | 한글 (앞 60 + 끝 20)
    from PIL import Image
    pick = SYL[:60] + SYL[-20:]
    S = 3; W = 20
    img = Image.new('L', (W * 26 * S, ((len(pick) + W - 1) // W) * 14 * S), 255)
    px = img.load()
    for i, ch in enumerate(pick):
        bx = (i % W) * 26; by = (i // W) * 14
        for k, g in enumerate((read_glyph(exe0, SLOT[ch]), read_glyph(exe, SLOT[ch]))):
            for r in range(12):
                for c in range(12):
                    v = 0 if g[r][c] else (235 if k == 0 else 255)
                    for dy in range(S):
                        for dx in range(S): px[(bx + k * 12 + c + (1 if k else 0)) * S + dx, (by + r) * S + dy] = v
    out = os.path.join(ROOT, 'work', '글자판_한글.png'); img.save(out); print('미리보기', out)


if __name__ == '__main__':
    selftest()
