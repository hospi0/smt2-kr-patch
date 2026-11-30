# -*- coding: utf-8 -*-
r"""2편 이름 입력판 그림(PACKA 2068번 = 0x3238000 TIM 4bpp 156×208, VRAM (832,256)) 한글화 (2026-11-30 하스피 «ㄱㄱ»)
화면에 보이는 글자판은 이 그림이고, 실행 파일 표(0x800EAF64, buildasm.name_board_row)는 고른 칸에 넣을 글자만 정한다 → 둘을 같은 배치로.
칸 = 12×12, 줄 r 칸 c 왼쪽 위 = (12c, 12r), 가나 16줄 + 아래 커서·END 줄(그대로). 칸 0~9(가나)만 다시 그림, 영숫자 칸 10~12 는 원본(14줄 칸 10 «ヴ» 만 빈칸).
글자 = 갈무리9 10×10(assemble.glyph10, 작은 글꼴과 같은 꼴)을 칸 (1,1) 에 · 본색 1 · 그림자 2 = 오른쪽 아래 1px(원본 가나와 같은 방식).
  python tools/namebrdgfx.py → work/gfx/미리보기_2편이름입력판_원본_한글.png"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
TIM = 0x3238000


def render(px):
    import buildasm as BA, assemble as AS
    out = px.copy()
    for r in range(16):
        cells = BA.name_board_row(r)
        for c in range(len(cells)):
            x0, y0 = 12 * c, 12 * r
            out[y0:y0 + 12, x0:x0 + 12] = 0
            ch = cells[c]
            if ch == '　': continue
            g = np.array(AS.glyph10(ch), bool)
            for yy in range(g.shape[0]):
                for xx in range(g.shape[1]):
                    if not g[yy, xx]: continue
                    Y, X = y0 + 1 + yy, x0 + 1 + xx
                    inner = yy + 1 < g.shape[0] and xx + 1 < g.shape[1] and g[yy + 1, xx + 1]
                    if Y + 1 < y0 + 12 and X + 1 < x0 + 12 and not inner and out[Y + 1, X + 1] == 0: out[Y + 1, X + 1] = 2
                    out[Y, X] = 1
    return out


def patch(packa):
    import statusgfx as S
    px, po, clut = S.load_tim(packa, TIM)
    out = render(px)
    h, w = px.shape
    b = bytearray(packa)
    b[po:po + h * w // 2] = (out[:, 0::2] | (out[:, 1::2] << 4)).astype(np.uint8).tobytes()
    return bytes(b)


if __name__ == '__main__':
    import statusgfx as S
    from PIL import Image
    pk = open(os.path.join(ROOT, 'work', 'PACKA.BIN'), 'rb').read()
    px, po, clut = S.load_tim(pk, TIM); out = render(px)
    sep = np.full((px.shape[0], 4, 3), 80, np.uint8)
    im = np.hstack([S.to_rgb(px, clut), sep, S.to_rgb(out, clut)])
    Image.fromarray(im).resize((im.shape[1] * 3, im.shape[0] * 3), Image.NEAREST).save(os.path.join(ROOT, 'work', 'gfx', '미리보기_2편이름입력판_원본_한글.png'))
