# -*- coding: utf-8 -*-
r"""데빌 서머너·소울 해커즈 용어 그대로 가져오기 (2026-11-29, 하스피 «겹치는거 그대로 가져와») — 1·2편 빌더 공용
data/glossary_ds_sh.tsv (tools/glossary_ds_sh.py) 에서, 원문(제어 토큰·앞뒤 공백 뺀 것)이 «이름 꼴»(히라가나 없음)인 줄만:
  번역 = 용어집 한글 + 원문 끝의 제어 토큰 그대로. 두 게임이 다르면 소울 해커즈, 단 つ 표기만 다르면 «츠» 쪽(거센소리 규칙).
apply(jp, ko) → (새 ko, 바꿨나)"""
import os, re
TOK = re.compile(r'\{[^}]*\}')
HIRA = re.compile(r'[ぁ-ゟ]')
PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'glossary_ds_sh.tsv')
_g = None


def table():
    """→ {원문: 한글}. 가운뎃점(・)을 뺀 원문으로도 찾게: «マハ・ラギ → 마하 라기» 는 «マハラギ → 마하라기»(점 자리 띄어쓰기도 뺌)."""
    global _g
    if _g is None:
        _g = {}; alt = {}
        for l in open(PATH, encoding='utf-8').read().splitlines()[1:]:
            jp, ko, src, n, conf = (l.split('	') + [''] * 5)[:5]
            if conf.startswith('DS='):
                ds = conf[3:]
                if '쓰' in ko and ds.replace('츠', '쓰') == ko: ko = ds          # つ = 츠 우선
            if re.search(r'[・…！？!?。、，,．.「」『』~～ー－]', ko): continue          # 이름이 아닌 것(의성어·문장) 뺌
            _g[jp] = ko
            if '・' in jp:
                k2 = jp.replace('・', ''); ko2 = ko.replace(' ', '') if ko.count(' ') == jp.count('・') else ko
                alt.setdefault(k2, ko2)
        for k, v in alt.items(): _g.setdefault(k, v)
        for jp, (ko, _) in names12().items(): _g[jp] = ko                   # 1·2편 공용 이름 기준이 우선
    return _g


N12 = os.path.join(os.path.dirname(PATH), 'names12.tsv')
_n12 = None


def names12():
    """data/names12.tsv → {원문: (기준, [변형…])} — 하스피가 정한 1·2편 공용 표기"""
    global _n12
    if _n12 is None:
        _n12 = {}
        for l in open(N12, encoding='utf-8').read().splitlines()[1:]:
            p = (l.split('	') + ['', ''])[:3]
            if p[0]: _n12[p[0]] = (p[1], [v for v in p[2].split('|') if v])
    return _n12


JOSA = [('이', '가'), ('을', '를'), ('은', '는'), ('과', '와'), ('으로', '로'), ('이나', '나'), ('이라', '라'), ('이란', '란'), ('이야', '야'), ('이다', '다')]


def _fix_josa(word, rest):
    c = word[-1:]
    if not ('가' <= c <= '힣') or rest[:1] in '(（': return rest
    f = (ord(c) - 0xAC00) % 28
    for a, b in JOSA:
        for x in (a, b):
            if rest.startswith(x):
                want = b if f == 0 else a
                if a == '으로' and f == 8: want = '로'
                return want + rest[len(x):]
    return rest


def fix_sentence(jp, ko):
    """원문에 그 이름이 있는 줄에서 변형 표기 → 기준(뒤 조사 받침 맞춤). 긴 이름부터(마하함마 → 함마 순)."""
    J = TOK.sub('', jp)
    for k in sorted(names12(), key=len, reverse=True):
        if k not in J: continue
        canon, vs = names12()[k]
        for v in sorted(vs, key=len, reverse=True):
            for sp in {v, v.replace(' ', '　')}:
                i = 0
                while True:
                    i = ko.find(sp, i)
                    if i < 0: break
                    if ko[max(0, i - 2):i] == '마하' and k == 'ハンマ': i += len(sp); continue      # 마하함마 안의 함마는 마하한마 쪽에서
                    rest = ko[i + len(sp):]; ko = ko[:i] + canon + _fix_josa(canon, rest); i += len(canon)
    return ko


def key(s): return TOK.sub('', s).strip('　 ')


def apply(jp, ko):
    """원문이 이름 꼴(히라가나 없음)이고 용어집에 있으면 → 앞뒤 제어 토큰 + 용어집 한글"""
    k = key(jp)
    if not k or HIRA.search(k) or table().get(k) is None:
        f = fix_sentence(jp, ko)                                  # 문장 속 공용 이름 기준(names12)
        return f, f != ko
    t = table().get(k)
    head = re.match(r'^(?:\{[^}]*\}|　)*', jp).group(0); tail = re.search(r'(?:\{[^}]*\}|　)*$', jp).group(0)
    new = head + t + tail                                    # 앞뒤 제어 토큰·전각 공백(들여쓰기) 그대로
    return new, new != ko
