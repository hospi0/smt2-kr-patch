# -*- coding: utf-8 -*-
"""work/tr/ko_*.tsv 번역 검사(임시): 토큰 개수 · 줄 폭(이름 토큰 최대 칸, 조사 짝 1칸, 상자 23칸)"""
import re, collections, sys, glob
sys.path.insert(0, 'tools'); import build as Bd
BOX = 23
NAMEW = {'{AL}': 8, '{AG}': 8, '{MG}': 8, '{MN}': 8, '{ZK}': 5, '{ZO}': 5, '{IT}': 8, '{MH}': 6, '{SY}': 8, '{FI}': 8, '{@4071}': 3, '{@4076}': 3}
JOSA = re.compile(r'(은|는|이|가|을|를|와|과|으로|로)[（(](은|는|이|가|을|를|와|과|으로|로)[）)]')
TOK = re.compile(r'\{[^}]*\}')
def width(seg):
    seg = JOSA.sub('J', seg); w = 0
    for m in re.split(r'(\{[^}]*\})', seg):
        w += NAMEW.get(m, 0) if m.startswith('{') else len(m)
    return w
def run(kof, jpfs):
    jp = {}
    for f in jpfs:
        for ln in open(f, encoding='utf-8').read().splitlines()[1:]:
            p = ln.split('\t'); jp[p[1]] = p[2]
    ko = dict(ln.split('\t') for ln in open(kof, encoding='utf-8').read().splitlines())
    bad = 0
    for k, v in ko.items():
        if collections.Counter(TOK.findall(jp[k])) != collections.Counter(TOK.findall(v)): print('토큰', k); bad += 1
        for seg in re.split(r'\{CR\}|\{WT\}|\{PG\}', Bd.normalize(v)):
            if width(seg) > BOX: print('폭', width(seg), k, seg); bad += 1
    print('문제', bad, '번역', len(ko), '/ 원문', len(jp))
if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    run('work/tr/ko_m67.tsv', ['my files/tsv/smt2_032.tsv', 'my files/tsv/smt2_033.tsv'])
