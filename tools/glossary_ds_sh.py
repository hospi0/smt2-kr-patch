# -*- coding: utf-8 -*-
r"""데빌 서머너·소울 해커즈 최종 번역에서 «용어»(악마·마법·아이템·종족 이름 등) 짝 모으기 (2026-11-29, 하스피 지시)
  출처: devilsummoner-kr-patch/work/tr/ds_*.tsv(원문·번역) · soulhackers-kr-patch/data/tr/sh_*.tsv(원문·번역)
  용어 = 제어 토큰·앞뒤 공백 뺀 원문이 1~12자, 문장부호·줄바꿈 없음, 번역 있음.
  같은 원문이 두 게임에서 다르면 «소울 해커즈 우선»(나중 작품·나중 번역) + 충돌 목록.
  → smt2-kr-patch/data/glossary_ds_sh.tsv (원문·번역·출처·횟수·충돌)
  python tools/glossary_ds_sh.py"""
import os, re, glob, collections, sys
P = r'C:/claude/project'
TOK = re.compile(r'\{[^}]*\}|<[^>]*>')
BAD = re.compile(r'[、。！？…「」『』（）\n]|：')


def key(s):
    return TOK.sub('', s).strip('　 ')


def rows(pattern, jcol, kcol):
    for f in sorted(glob.glob(pattern)):
        L = open(f, encoding='utf-8').read().splitlines(); h = L[0].split('\t'); ij, ik = h.index(jcol), h.index(kcol)
        for l in L[1:]:
            p = l.split('\t')
            if len(p) > max(ij, ik) and p[ik].strip(): yield p[ij], p[ik]


def collect():
    src = {'DS': rows(P + '/devilsummoner-kr-patch/work/tr/ds_*.tsv', '원문', '번역'),
           'SH': rows(P + '/soulhackers-kr-patch/data/tr/sh_*.tsv', '원문', '번역')}
    cnt = {g: collections.defaultdict(collections.Counter) for g in src}
    for g, it in src.items():
        for jp, ko in it:
            kj = key(jp); kk = key(ko)
            if not (1 <= len(kj) <= 12) or BAD.search(kj) or not kk or '{' in kk: continue
            if re.fullmatch(r'[ -~　０-９Ａ-Ｚａ-ｚ]+', kj): continue            # 영숫자만은 뺌
            cnt[g][kj][kk] += 1
    out = {}; conflicts = []
    for kj in set(cnt['DS']) | set(cnt['SH']):
        d = cnt['DS'].get(kj); s = cnt['SH'].get(kj)
        best_s = s.most_common(1)[0][0] if s else None; best_d = d.most_common(1)[0][0] if d else None
        ko = best_s or best_d
        conf = ''
        if best_s and best_d and best_s != best_d: conf = f'DS={best_d}'; conflicts.append((kj, best_s, best_d))
        out[kj] = (ko, 'SH' if best_s else 'DS', (s or d)[ko], conf)
    return out, conflicts


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    g, conf = collect()
    os.makedirs(P + '/smt2-kr-patch/data', exist_ok=True)
    with open(P + '/smt2-kr-patch/data/glossary_ds_sh.tsv', 'w', encoding='utf-8', newline='\n') as f:
        f.write('원문\t번역\t출처\t횟수\t충돌\n')
        for kj in sorted(g): ko, s, n, c = g[kj]; f.write(f'{kj}\t{ko}\t{s}\t{n}\t{c}\n')
    print('용어', len(g), '· 두 게임 번역 다름', len(conf), conf[:15])
