# -*- coding: utf-8 -*-
r"""2편 타이틀 «1편 글자 이식» 안 (2026-11-29, 하스피 «2편 타이틀에서 배경과 II 자만 남겨서 1편 진 여신전생 글자 이식»)
- 바탕 = 2편 원본 TIM(PACKA #1997·#1998). 옛 일본어 로고(真・女神転生) 자리만 지우고 «II» 두 획(원본 성분 x 263~303)은 그대로.
  지운 자리 = 하스피 2편 시안(b22794de) 배경 · 시안에서도 글자에 가린 곳은 주변으로 메움(inpaint).
- 글자 = 1편 빌드 로고(smt1 work/gfx/t37_new_idx.npy, 시안 원본은 my files 에서 지워짐), 무리 진·여신 / 전 / 생 (1편 title1 과 같은 배치 비율: «전» 아래·왼쪽),
  II 앞까지 들어가게 줄임. 몸통 색 = 원본 로고 빨강 중 가까운 색, 가장자리 = 바탕과 섞은 색(titlegfx 와 같은 방식).
  python tools/titlegfx2.py → work/gfx/미리보기_타이틀_1편글자이식_원본_새것_3배.png (빌드 안 함)"""
import os, sys
import numpy as np, cv2
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import titlegfx as T
ROOT = os.path.dirname(HERE)
G = os.path.join(ROOT, 'work', 'gfx')
SHOT1 = os.path.join(ROOT, 'my files', 'e9626178-2114-4db5-b2d7-01c31f61a1fd.png')
SCALE = 0.92; TOP_Y = 38; LEFT_X = 18; JEON_DROP = 0; JEON_LEFT = 0   # 1편 배치(«전» 내림 포함)를 통째로 줄임
II_X0 = 262                                   # «II» 성분(원본 x 263~303)


SMT1G = os.path.join(ROOT, '..', 'smt1-kr-patch', 'work', 'gfx')
PIECES1 = [((0, 64, 176, 48), (13, 32)), ((128, 0, 128, 64), (181, 32))]   # 1편 title1 조각 (시트 x,y,w,h), 화면 x,y
UP = 8                                                                    # 1편 화면 덮임 비율을 8배로 키워 다시 줄임


def groups1():
    """1편 빌드에 들어간 로고(t37_new_idx.npy, 번호 1~7 = 덮임 비율) → 1편 화면 320×240 덮임 → 무리별(8배 크기)
    1편 배치: 진·여신 x<181 · 전 = «전»만 17px 아래·7px 왼쪽 · 생. 무리 나눔 = 연결 성분 x 위치."""
    t = np.load(os.path.join(SMT1G, 't37_new_idx.npy')); cov = np.zeros((240, 320), np.float32)
    for (sx, sy, w, h), (px, py) in PIECES1:
        p = t[sy:sy + h, sx:sx + w].astype(np.float32); p[p > 7] = 0
        reg = cov[py:py + h, px:px + w]; np.maximum(reg, p / 7, out=reg)
    big = cv2.resize(cov, (320 * UP, 240 * UP), interpolation=cv2.INTER_CUBIC).clip(0, 1)
    n, lab, st, cen = cv2.connectedComponentsWithStats((big > 0.05).astype(np.uint8), 8)
    out = {k: np.zeros(big.shape, np.float32) for k in ('L', 'JEON', 'SAENG')}
    for k in range(1, n):
        x, y, w, h, area = st[k]; x0, x1 = x / UP, (x + w) / UP
        key = 'SAENG' if x0 >= 224 else ('JEON' if x0 >= 175 else 'L')
        out[key][lab == k] = big[lab == k]
    return {k: v for k, v in out.items() if v.any()}   # 이어 붙은 무리는 한 성분으로 들어감(배치 그대로라 무관)


def make():
    A, B, P, idx, H2 = T.load(); O = P[idx].astype(np.float32)
    # 옛 로고(titlegfx 와 같은 판정) — II 성분 제외
    bgw = 1 - T.logo_mask_hi(H2, 0).astype(np.float32)
    bg_col = T.down(H2 * bgw[..., None]) / np.maximum(T.down(bgw), 1e-6)[..., None]
    bg_ok = T.down(bgw) > 0.95                                         # 시안 배경이 글자에 안 가린 곳
    band = np.zeros((240, 320), bool); band[T.BAND[0]:T.BAND[1]] = True
    red = (O[..., 0] >= 112) & (O[..., 0] > 2.0 * O[..., 1])
    core = band & red & (O[..., 0] >= 160) & (np.abs(O - bg_col).sum(-1) > 90)
    n, lab, st, cen = cv2.connectedComponentsWithStats(core.astype(np.uint8), 8)
    ii = np.zeros_like(core)
    for k in range(1, n):
        if st[k][0] >= II_X0 and st[k][4] > 100: ii |= lab == k
    near = cv2.dilate(core.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    old = core | (near & band & (np.abs(O - bg_col).sum(-1) > 45))
    keep_ii = cv2.dilate(ii.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    erase = old & ~keep_ii
    logo_idx = sorted({int(i) for i in idx[band & red & (O[..., 0] >= 160)].ravel()})
    # 바탕: 지울 자리 = 시안 배경(안 가린 곳) → 나머지 inpaint
    base = O.copy(); base[erase & bg_ok] = bg_col[erase & bg_ok]
    hole = (erase & ~bg_ok).astype(np.uint8)
    base = cv2.inpaint(np.clip(base, 0, 255).astype(np.uint8), hole, 4, cv2.INPAINT_TELEA).astype(np.float32)
    # 새 글자(1편 누끼) 덮임 비율
    gm = groups1(); sc = UP
    x0 = min(np.nonzero(v.any(0))[0][0] for v in gm.values()) / sc
    y0 = min(np.nonzero(v.any(1))[0][0] for v in gm.values()) / sc
    per = {}
    for k, v in gm.items():
        dx = -JEON_LEFT if k == 'JEON' else 0; dy = JEON_DROP if k == 'JEON' else 0
        ox = LEFT_X - SCALE * x0 + dx; oy = TOP_Y - SCALE * y0 + dy
        M = np.float32([[SCALE, 0, ox * sc], [0, SCALE, oy * sc]])
        per[k] = T.down(cv2.warpAffine(v, M, (v.shape[1], v.shape[0]), flags=cv2.INTER_LINEAR))
    C = np.maximum.reduce(list(per.values()))
    red1 = np.array([237., 27., 31.])                                     # 1편 글자 빨강(시안 색)
    new = idx.copy()
    new[erase] = T.nearest(P, base)[erase]
    solid, edge = 0.45, 0.2
    s = C >= solid
    new[s] = T.nearest(P, np.broadcast_to(red1, O.shape).copy(), logo_idx)[s]
    e = (C >= edge) & ~s
    mix = red1 * C[..., None] + base * (1 - C[..., None])
    new[e] = T.nearest(P, mix)[e]
    info = dict(new_x=np.nonzero((C >= edge).any(0))[0][[0, -1]].tolist(), new_y=np.nonzero((C >= edge).any(1))[0][[0, -1]].tolist(),
                erase=int(erase.sum()), inpaint=int(hole.sum()), ii=int(ii.sum()), over_ii=int(((C >= edge) & keep_ii).sum()), red=red1.round().tolist())
    return A, B, P, idx, new, info


def preview(P, idx, new):
    W = np.zeros((240, 648, 3), np.uint8); W[:, :320] = P[idx]; W[:, 328:] = P[new]
    out = os.path.join(G, '미리보기_타이틀_1편글자이식_원본_새것_3배.png')
    Image.fromarray(W).resize((648 * 3, 720), Image.NEAREST).save(out); return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    A, B, P, idx, new, info = make()
    print(info)
    print('미리보기', preview(P, idx, new))
    np.save(os.path.join(G, 'title_new_idx_v2.npy'), new)
