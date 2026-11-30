# -*- coding: utf-8 -*-
r"""스테이터스 화면 라벨 그림(PACKA.BIN 0x323F800 TIM 4bpp 256×256, VRAM (640,0)) 한글화 (2026-11-30)
라벨(본색 9·그림자 1, 오른쪽 아래 1px) = 게임 12×12 한글 글꼴 · 합체 범례(본색 1·그림자 2) = 10×10 한글(갈무리9).
원래 한자 칸(글자 화소 + 그림자)만 지우고 같은 칸 안에 그림 — 칸 밖 화소 0(검사).
  python tools/statusgfx.py            → work/gfx/status/미리보기_원본_한글.png (원본|한글 실제 색 3배)
  import statusgfx; statusgfx.patch(packa_bytes) → 바뀐 PACKA (빌더용)"""
import os, sys, struct
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
TIM = 0x323F800; PIX = 0x323F834 + 12; W = H = 256
# (x, y, 칸 수, 원문, 한글) — x·y = 원래 첫 글자 칸 왼쪽 위(자동 보정), 칸 12px
LABELS = [      # 좌표 = 원래 한자 화소 실측(2026-11-30) — 오른쪽 두 글자 열은 줄 간격 15
    (72, 0, 2, '攻撃', '공격'), (72, 13, 2, '命中', '명중'), (72, 26, 2, '攻撃', '공격'), (72, 39, 2, '命中', '명중'),
    (132, 0, 2, '攻撃', '공격'), (132, 13, 2, '命中', '명중'), (132, 26, 2, '防御', '방어'), (132, 39, 2, '回避', '회피'),
    (132, 52, 4, '魔法威力', '마법위력'), (132, 65, 4, '魔法効果', '마법효과'),
    (192, 0, 1, '力', '힘'), (192, 13, 1, '知', '지'), (192, 26, 1, '魔', '마'), (192, 39, 1, '体', '체'), (192, 52, 1, '速', '속'), (192, 65, 1, '運', '운'),
    (204, 0, 2, '攻撃', '공격'), (204, 15, 2, '命中', '명중'), (204, 30, 4, '攻撃回数', '공격횟수'), (204, 45, 2, '属性', '속성'),
    (48, 52, 2, '防御', '방어'), (48, 65, 2, '回避', '회피'), (48, 78, 4, '魔法威力', '마법위력'), (48, 91, 4, '魔法効果', '마법효과'),
    (94, 104, 2, '防御', '방어'), (94, 119, 2, '回避', '회피'), (94, 134, 2, '相性', '상성'), (94, 149, 2, '属性', '속성'),
]
# 범례: 기호(○：1： 등)는 그대로, 일본어 부분만 (x 시작, y, 끝 x)
LEGEND = [
    (166, 91, 218, '通常悪魔', '보통 악마'), (179, 105, 254, 'ランクアップ', '랭크 업'), (179, 119, 254, 'ランクアップ', '랭크 업'),
    (179, 133, 254, 'ランクダウン', '랭크 다운'), (166, 147, 194, '精霊', '정령'), (167, 161, 230, 'ダーク悪魔', '다크 악마'),
    (166, 175, 194, '不明', '불명'), (166, 189, 218, '合体不能', '합체 불가'),
]


def load(packa):
    pix = np.frombuffer(packa[PIX:PIX + W * H // 2], np.uint8).reshape(H, W // 2)
    px = np.empty((H, W), np.uint8); px[:, 0::2] = pix & 15; px[:, 1::2] = pix >> 4
    clut = struct.unpack_from('<16H', packa, TIM + 20)
    return px, clut


def glyph12(ch, exe):
    import krcodec as K
    code = K.SLOT[ch]; lead, trail = code >> 8, code & 0xFF
    idx = (lead - 0x81) * 189 + (trail - 0x40)
    base = 0x800D4188 - (0x80010000 - 0x800)
    s = ''.join(f'{b:08b}' for b in exe[base + idx * 18: base + idx * 18 + 18])
    return np.array([[s[r * 12 + c] == '1' for c in range(12)] for r in range(12)])


def glyph10(ch):
    import assemble as AS
    return np.array(AS.glyph10(ch), bool)


def render(px, exe):
    out = px.copy(); bad = []
    for x, y, n, jp, ko in LABELS:
        x0, x1, y0, y1 = x, x + 12 * n, y, y + 12          # 원래 칸만(그림자 열 포함 12n) — 옆 라벨·MEMORY 안 건드림
        box = out[y0:y1, x0:x1]
        m = np.isin(box, (9, 1))
        orig_mask = m.copy()
        box[m] = 0
        cx = x
        for ch in ko:
            g = glyph12(ch, exe)
            rows = np.nonzero(g.any(1))[0]
            g = g[rows.min():rows.max() + 1]
            if g.shape[0] > 11: g = g[:11]
            for r in range(g.shape[0]):
                for c in range(12):
                    if g[r, c]:
                        yy, xx = y + r, cx + c
                        if yy + 1 < y1 and xx + 1 < x1 and out[yy + 1, xx + 1] == 0: out[yy + 1, xx + 1] = 1
                        if xx < x1: out[yy, xx] = 9
                        else: bad.append(jp + ' 폭')
            cx += 12
        newm = np.isin(out[y0:y1, x0:x1], (9, 1))
        # 칸 밖 화소 검사: 원래 라벨 칸(x ~ x+12n, y ~ y+12) 밖에 새 화소 금지
        if (out[y0:y1 + 1, x1:x1 + 1] != px[y0:y1 + 1, x1:x1 + 1]).any() or (out[y1:y1 + 1, x0:x1] != px[y1:y1 + 1, x0:x1]).any(): bad.append(jp)
    for x, y, xe, jp, ko in LEGEND:
        box = out[y:y + 12, x:xe]
        box[np.isin(box, (1, 2))] = 0
        cx = x
        for ch in ko:
            if ch == ' ': cx += 5; continue
            g = glyph10(ch)
            for r in range(10):
                for c in range(10):
                    if g[r, c]:
                        if out[y + 1 + r + 1, cx + c + 1] == 0: out[y + 1 + r + 1, cx + c + 1] = 2
                        out[y + 1 + r, cx + c] = 1
            cx += 10
        if cx > xe: bad.append(jp)
    return out, bad


def to_rgb(px, clut):
    P = np.array([((c & 31) << 3, ((c >> 5) & 31) << 3, ((c >> 10) & 31) << 3) for c in clut], np.uint8)
    im = P[px]; im[px == 0] = (0, 0, 0); return im


# ── 다른 라벨 시트(2026-11-30 하스피 스테이터스 화면 «이건 2» — 실제 화면은 PACKA 2061·2072 시트를 씀) ──
OTHER = [(0x321C800, 9, 1), (0x3248000, 1, 2)]       # (TIM, 본색 번호, 그림자 번호)
MANUAL = {0x3248000: [(36, 60, 4, '追加効果')]}       # 옆 命中 그림자가 겹쳐 자동으로 못 찾는 자리
KO = {'攻撃': '공격', '命中': '명중', '防御': '방어', '回避': '회피', '魔法威力': '마법위력', '魔法効果': '마법효과', '攻撃回数': '공격횟수',
      '属性': '속성', '相性': '상성', '追加効果': '추가효과', '力': '힘', '知': '지', '魔': '마', '体': '체', '速': '속', '運': '운'}


def load_tim(packa, tim):
    cl = struct.unpack_from('<I', packa, tim + 8)[0]; b = tim + 8 + cl
    x, y, w, h = struct.unpack_from('<4H', packa, b + 4)
    pix = np.frombuffer(packa[b + 12:b + 12 + w * 2 * h], np.uint8).reshape(h, w * 2)
    px = np.empty((h, w * 4), np.uint8); px[:, 0::2] = pix & 15; px[:, 1::2] = pix >> 4
    return px, b + 12, struct.unpack_from('<16H', packa, tim + 20)


def templates(packa):
    o71, _ = load(packa)
    T = {}
    for x, y, n, jp, ko in LABELS:
        T.setdefault(jp, (o71[y:y + 12, x:x + 12 * n] == 9, n))
    o61, _, _ = load_tim(packa, 0x321C800)                 # 追加効果 = 2061 (60,39) 4칸
    T['追加効果'] = (o61[39:51, 60:108] == 9, 4)
    return T


def find_labels(px, main, T):
    M = (px == main); H, W = M.shape; got = []
    for jp, (t, n) in sorted(T.items(), key=lambda kv: -kv[1][1]):            # 긴 낱말 먼저(攻撃回数 ⊃ 攻撃)
        th, tw = t.shape
        for y in range(H - th + 1):
            for x in range(W - tw + 1):
                if not M[y, x:x + tw].any() and t[0].any(): continue
                if (M[y:y + th, x:x + tw] == t).mean() >= 0.97 and (M[y:y + th, x:x + tw] & t).sum() >= 0.95 * t.sum():   # 옆 글자 그림자가 조금 걸치는 것 허용
                    if any(abs(y - y2) < 12 and x2 <= x < x2 + 12 * n2 for y2, x2, n2, _ in got): continue
                    got.append((y, x, n, jp))
    return got


def render_other(px, main, shadow, labels, exe):
    out = px.copy()
    for y, x, n, jp in labels:
        box = out[y:y + 12, x:x + 12 * n]; box[np.isin(box, (main, shadow))] = 0
        cx = x
        for ch in KO[jp]:
            g = glyph12(ch, exe); rows = np.nonzero(g.any(1))[0]; g = g[rows.min():rows.max() + 1][:11]
            for r in range(g.shape[0]):
                for c in range(12):
                    if g[r, c] and cx + c < x + 12 * n:
                        if r + 1 < 12 and cx + c + 1 < x + 12 * n and out[y + r + 1, cx + c + 1] == 0: out[y + r + 1, cx + c + 1] = shadow
                        out[y + r, cx + c] = main
            cx += 12
    return out


def patch_others(packa, exe, orig=None):
    """orig = 원본 PACKA — 틀(일본어 낱말 화소)은 반드시 원본에서. (2026-11-30 버그: 2071 을 먼저 한글로 바꾼 PACKA 로 틀을 떠서
    2061·2072 에서 «추가효과» 말고 하나도 못 찾음 → 장비 화면 라벨 일본어, 하스피 «이거 안고쳤어?»)"""
    b = bytearray(packa); T = templates(orig if orig is not None else packa); rep = []
    for tim, main, shadow in OTHER:
        px, pix_off, clut = load_tim(packa, tim)
        labels = find_labels(px, main, T) + MANUAL.get(tim, [])
        out = render_other(px, main, shadow, labels, exe)
        h, w = px.shape
        b[pix_off:pix_off + h * w // 2] = (out[:, 0::2] | (out[:, 1::2] << 4)).astype(np.uint8).tobytes()
        rep.append((tim, labels))
    return bytes(b), rep


def patch(packa, exe):
    px, clut = load(packa); out, bad = render(px, exe)
    assert not bad, ('칸 넘침', bad)
    b = bytearray(packa); flat = out.reshape(H, W)
    b[PIX:PIX + W * H // 2] = bytes((flat[:, 0::2] | (flat[:, 1::2] << 4)).astype(np.uint8).tobytes())
    return bytes(b)


def preview_others(packa, exe, path):
    from PIL import Image
    nb, rep = patch_others(packa, exe); rows = []
    for tim, main, sh in OTHER:
        a, _, clut = load_tim(packa, tim); b, _, _ = load_tim(nb, tim)
        sep = np.full((a.shape[0], 4, 3), 80, np.uint8); rows.append(np.hstack([to_rgb(a, clut), sep, to_rgb(b, clut)]))
    w = max(r.shape[1] for r in rows); im = np.vstack([np.pad(r, ((0, 6), (0, w - r.shape[1]), (0, 0))) for r in rows])
    Image.fromarray(im).resize((im.shape[1] * 3, im.shape[0] * 3), Image.NEAREST).save(path)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    from iso import Iso
    from poc import SRC
    from PIL import Image
    I = Iso(SRC); packa = I.read_file('/BIN/PACKA.BIN')
    exe = open(os.path.join(ROOT, 'work', 'out', 'exe_built.bin'), 'rb').read() if os.path.exists(os.path.join(ROOT, 'work', 'out', 'exe_built.bin')) else Iso(os.path.join(ROOT, 'work', 'out', os.path.basename(SRC))).read_file('/SLPM_869.24')
    px, clut = load(packa); out, bad = render(px, exe)
    print('칸 넘침', bad)
    a = to_rgb(px, clut); b = to_rgb(out, clut)
    sep = np.full((H, 4, 3), 80, np.uint8)
    im = Image.fromarray(np.hstack([a, sep, b])).resize(((W * 2 + 4) * 3, H * 3), Image.NEAREST)
    p = os.path.join(ROOT, 'work', 'gfx', 'status', '미리보기_원본_한글.png'); im.save(p); print(p)
    p2 = os.path.join(ROOT, 'work', 'gfx', 'status', '미리보기2_스테이터스_원본_한글.png'); preview_others(packa, exe, p2); print(p2)
