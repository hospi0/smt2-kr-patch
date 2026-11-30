# -*- coding: utf-8 -*-
r"""우리 문장부호 규칙 (2026-11-29, 하스피 «문장부호도 우리가 쓰는걸로 · 1편 2편 둘다») — 1·2편 빌더 공용
전프로젝트 규칙(메모리 feedback_no_space_after_punct · feedback_korean_ellipsis · feedback_jp_double_ideographic_space_is_ellipsis):
  · 말줄임 = 한국식 «…» 한 칸: «……»·«...»·«．．．»·«‥»·가운뎃점 2개 이상 → «…» (제어 토큰을 사이에 둔 «・{TI}・» 은 안 건드림)
  · 표준 부호 목록 전부, 부호 바로 뒤 공백 1칸(반각·전각) 삭제 — 2칸 이상 이어진 공백은 칸 맞춤이라 둠
  · 라틴 가운뎃점 «·» → «・», 대시 «—» → «―» (SJIS 글꼴에 있는 꼴)
  · 제어 토큰 {..} 으로 쪼갠 조각마다만 적용(토큰 괄호에 규칙이 걸리지 않게)
  · 글꼴 «…» 칸 = 원본 «．» 점(바닥선)을 세 번 — ellipsis_glyph()"""
import re
import numpy as np

PUNCT = ',.!?:;)]}\'"~、。，．！？：；）］｝」』】〉》”’…‥・·～〜♪♥'
_SP = re.compile('([' + re.escape(PUNCT) + '])[ 　](?![ 　])')
_TOK = re.compile(r'(\{[^}]*\})')


def _piece(t):
    t = t.replace('·', '・').replace('—', '―')          # 글꼴(SJIS) 밖 부호 → 같은 꼴 SJIS 부호
    t = re.sub(r'\.{2,}|．{2,}', '…', t)
    t = re.sub(r'[・･]{2,}', '…', t)
    t = t.replace('‥', '…')
    t = re.sub(r'…{2,}', '…', t)
    # 조사 짝 «은(는)»·«(으)» 의 닫는 괄호는 문장부호가 아님 — 뒤 띄어쓰기를 지우면 낱말이 붙는다(2026-11-29 발견)
    keep = []
    def _hold(m): keep.append(m.group(0)); return '' + chr(0xE200 + len(keep) - 1)
    t = re.sub(r'[은는이가을를과와][（(][은는이가을를과와][）)]|[（(]으[）)]', _hold, t)
    t = _SP.sub(r'\1', t)
    return re.sub('(.)', lambda m: keep[ord(m.group(1)) - 0xE200], t)


def fix(s):
    return ''.join(p if _TOK.fullmatch(p) else _piece(p) for p in _TOK.split(s))


def ellipsis_glyph(period, step=4, start=None):
    """period = 원본 «．» 12×12 0/1 → 같은 높이에 점 셋. 점 폭 w, 간격 step."""
    g = np.asarray(period, np.uint8); ys, xs = np.nonzero(g)
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max(); dot = g[y0:y1 + 1, x0:x1 + 1]
    out = np.zeros_like(g); c = x0 if start is None else start
    for k in range(3):
        out[y0:y1 + 1, c + k * step:c + k * step + dot.shape[1]] = dot
    return out


if __name__ == '__main__':
    import sys; sys.stdout.reconfigure(encoding='utf-8')
    for s in ['그래……　그런가', '기다려...　지금', '나{TI}는{TI}・{TI}・{TI}・{WT}', '・・젊은이는', '정말？　그래！　좋아', '화염・파마에', '공격력　　２００', '좋아‥　가자', '{SY}，　불쌍해']:
        print(repr(s), '→', repr(fix(s)))
