# -*- coding: utf-8 -*-
r"""줄일 목록(2026-11-29, 하스피 «원래 자리에 맞게 줄이기 · 원문 칸 수에 맞춰 다듬기») → work/review/shorten_todo.tsv
한계: 시스템(S) = 원문 바이트(제자리) + 조각(δ 등)마다 원문 칸 · 이름 표(N) = 표 전체 원문 최대 칸 · 교섭(M2098/2099) = 22칸 · 대사 = report 의 남은 줄.
  python tools/shorten_list.py"""
import os, re, sys, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import review as R, build as Bd, buildasm as BA
SEPR = r'\{CR\}|\{WT\}|\{PG\}|\{TW\}|\{@4065\}|\{@4066\}|\{@4067\}|\{@4014\}|δ'


def todo():
    rows = R.load(); ko = {l.split('\t')[0]: l.split('\t') for l in open(os.path.join(ROOT, 'work', 'tr', 'ko_merged.tsv'), encoding='utf-8').read().splitlines()[1:]}
    nb = {}
    for ln in open(os.path.join(ROOT, 'work', 'sysstr.tsv'), encoding='utf-8').read().splitlines()[1:]:
        sid, f, addr, n, nref, jp = ln.split('\t')
        nb[f'S{f.replace("BIN/", "").replace(".BIN", "").replace("SLPM_869.24", "EXE")}:{addr}'] = int(n)
    tmax = collections.Counter()
    for p in rows.values():
        if p[1][0] == 'N':
            t = p[1].split(':')[0]; tmax[t] = max(tmax[t], max(R.width(x) for x in re.split(SEPR, R.body_tail(p[2])[0])))
    out = []
    for i, (no, loc, jp, k) in ko.items():
        s = Bd.normalize(k); body = R.body_tail(s)[0]; jb = R.body_tail(jp)[0]
        segs = re.split(SEPR, body); jsegs = re.split(SEPR, jb)
        why = []
        if loc[0] == 'S':
            b = len(BA.sys_bytes(k, Bd.normalize))
            if b > nb[loc]: why.append(f'바이트 {b}>{nb[loc]}')
            lim = [R.width(x) for x in jsegs]
            if len(lim) == len(segs):
                for a, (x, l) in enumerate(zip(segs, lim)):
                    if R.width(x) > l: why.append(f'조각{a + 1} {R.width(x)}>{l}칸')
            limtxt = f'{nb[loc]}B · 칸 ' + '/'.join(map(str, lim))
        elif loc[0] == 'N':
            l = tmax[loc.split(':')[0]]
            for a, x in enumerate(segs):
                if R.width(x) > l: why.append(f'줄{a + 1} {R.width(x)}>{l}칸')
            limtxt = f'줄마다 {l}칸'
        elif re.match(r'^M209[89]:', loc):
            for a, x in enumerate(segs):
                if R.width(x) > R.BOX: why.append(f'줄{a + 1} {R.width(x)}>{R.BOX}칸')
            limtxt = f'줄마다 {R.BOX}칸'
        else: continue
        if why: out.append((i, loc, limtxt, ' '.join(why), jp, k))
    return out


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    out = todo()
    with open(os.path.join(R.RV, 'shorten_todo.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('번호\t위치\t한계\t넘침\tJP\tKO\n'); [f.write('\t'.join(r) + '\n') for r in out]
    print(len(out), collections.Counter(r[1][:5] for r in out))
