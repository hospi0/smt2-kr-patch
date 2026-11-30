# -*- coding: utf-8 -*-
r"""타이틀 로고 한글화 (2026-11-29) — 하스피 시안 work/gfx/b22794de-….png(1448×1086 = 320×240 ×4.525)
TIM: work/gfx/타이틀_왼쪽_PACKA1997.tim(256×240) + 타이틀_오른쪽_PACKA1998.tim(64×240), 8bpp, 각자 CLUT."""
import os, struct
import numpy as np
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = os.path.join(ROOT, 'work', 'gfx')
TIMS = ['타이틀_왼쪽_PACKA1997.tim', '타이틀_오른쪽_PACKA1998.tim']


def read_tim(path):
    d = open(path, 'rb').read(); flag = struct.unpack_from('<I', d, 4)[0]; assert flag & 3 == 1 and flag & 8
    L, x, y, w, h = struct.unpack_from('<I4H', d, 8); clut = np.frombuffer(d, '<u2', w * h, 20).copy()
    p = 8 + L; L2, x2, y2, w2, h2 = struct.unpack_from('<I4H', d, p)
    idx = np.frombuffer(d, np.uint8, w2 * 2 * h2, p + 12).reshape(h2, w2 * 2).copy()
    return dict(raw=d, clut=clut, idx=idx, pix_off=p + 12)


def rgb(clut):
    a = clut.astype(np.int32)
    return np.stack([(a & 31) << 3, ((a >> 5) & 31) << 3, ((a >> 10) & 31) << 3], -1)

import cv2
SHOT = os.path.join(G, 'b22794de-4874-464e-b232-a785f07fc68b.png')
SC = 1448 / 320
BAND = (20, 110)            # 로고 행 범위(게임 좌표) — 아래 ATLUS 빨간 글자 제외


def load():
    A = read_tim(os.path.join(G, TIMS[0])); B = read_tim(os.path.join(G, TIMS[1]))
    assert (A['clut'] == B['clut']).all()
    P = rgb(A['clut']); idx = np.hstack([A['idx'], B['idx']])
    H = np.asarray(Image.open(SHOT).convert('RGB')).astype(np.float32)
    return A, B, P, idx, H


def logo_mask_hi(H, open_r):
    r, g, b = H[..., 0], H[..., 1], H[..., 2]
    m = ((r > 120) & (r > 2.2 * g) & (r > 2.2 * b)).astype(np.uint8)
    m[:int(BAND[0] * SC)] = 0; m[int(BAND[1] * SC):] = 0
    if open_r:                                    # 열기 = 폭 2r 보다 가는 끝을 잘라 뭉툭하게
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * open_r + 1, 2 * open_r + 1))
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, k)
    return m


def down(a):
    return cv2.resize(a, (320, 240), interpolation=cv2.INTER_AREA)


def nearest(P, cols, allowed=None):
    pal = P if allowed is None else P[allowed]
    d = ((cols[..., None, :] - pal[None, None].astype(np.float32)) ** 2).sum(-1)
    j = d.argmin(-1)
    return (j if allowed is None else np.asarray(allowed)[j]).astype(np.uint8)


def make(open_r=3, solid=0.45, edge=0.2, old_t=45):
    A, B, P, idx, H = load(); O = P[idx].astype(np.float32)
    mh = logo_mask_hi(H, open_r).astype(np.float32)
    C = down(mh)                                                      # 새 로고 덮임 비율
    logo_col = down(H * mh[..., None]) / np.maximum(C, 1e-6)[..., None]
    bgw = 1 - logo_mask_hi(H, 0).astype(np.float32)
    bg_col = down(H * bgw[..., None]) / np.maximum(down(bgw), 1e-6)[..., None]
    # 원래 로고 화소: 로고 띠 안 · 붉음 · 시안 배경과 많이 다름
    band = np.zeros((240, 320), bool); band[BAND[0]:BAND[1]] = True
    red = (O[..., 0] >= 112) & (O[..., 0] > 2.0 * O[..., 1])
    core = band & red & (O[..., 0] >= 160) & (np.abs(O - bg_col).sum(-1) > 90)       # 옛 로고 몸통
    near = cv2.dilate(core.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)   # 몸통 둘레 2px
    old = core | (near & band & (np.abs(O - bg_col).sum(-1) > old_t))                # 둘레의 섞인 색(시안 배경과 다른 것만)
    logo_idx = sorted({int(i) for i in idx[band & red & (O[..., 0] >= 160)].ravel()})   # 원본 로고 빨강들
    new = idx.copy()
    fill = old & (C < solid)
    new[fill] = nearest(P, bg_col)[fill]                                    # 옛 로고 자리 = 시안 배경
    s = C >= solid
    new[s] = nearest(P, logo_col, logo_idx)[s]                              # 로고 몸통 = 원본 로고 빨강 중 가까운 색
    e = (C >= edge) & ~s
    base = np.where(old[..., None], bg_col, O)
    mix = logo_col * C[..., None] + base * (1 - C[..., None])
    new[e] = nearest(P, mix)[e]                                             # 가장자리 = 배경과 섞은 색
    return A, B, P, idx, new, dict(C=C, old=old, logo_idx=logo_idx)
