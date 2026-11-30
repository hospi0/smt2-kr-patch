# -*- coding: utf-8 -*-
r"""시스템 문장(SJIS 평문) 추출기 — 실행 파일 + BIN/*.BIN 오버레이 (2026-11-29)

후보 = 앞 바이트 0 · 뒤 바이트 0 인 SJIS 구간(sjscan). 판정:
  · 참조(lui 짝·워드 포인터)가 있고 «글자다움 약»  또는  «글자다움 강»(가나·전각 영문 2자 이상, 이상한 반각 없음)
오버레이 적재 주소 = 0x801E40F8 (3DMAP·CASINO*·OMAKE·RDLOGO·UNITE 참조 통계로 확인 · CMDINIT 은 불확실)
출력 work/sysstr.tsv : id · 파일 · RAM 주소 · 바이트(예산=원문 길이) · 참조 수 · 원문
  python tools/sysstr.py
"""
import os, re, sys, glob
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
from sjscan import scan
from strrefs import refs

OVL_BASE = 0x801E40F8
FMT = re.compile(r'%[-0-9]*[sdxXcu]')
KANA = re.compile(r'[ぁ-ヾ]')
FWLAT = re.compile(r'[０-ｚ]')
ODD = re.compile(r'[｡-ﾟ�]')           # 반각 가나·깨짐


def files():
    yield 'SLPM_869.24', open(os.path.join(ROOT, 'work', 'SLPM_869.24'), 'rb').read()[0x800:], 0x80010000
    for p in sorted(glob.glob(os.path.join(ROOT, 'work', 'files', 'BIN', '*.BIN'))):
        n = os.path.basename(p)
        if n in ('PACKA.BIN',): continue
        yield 'BIN/' + n, open(p, 'rb').read(), OVL_BASE


def classify(s, nref):
    if ODD.search(s): return False
    body = FMT.sub('', s)
    asc = [c for c in body if ord(c) < 0x80]
    if any(c not in ' 0123456789' for c in asc): return False
    strong = len(KANA.findall(body)) >= 2 or len(FWLAT.findall(body)) >= 2
    if strong: return True
    return nref > 0 and len(body) >= 1 and not asc


def extract():
    rows = []
    for name, d, base in files():
        R = refs(d[:len(d) // 4 * 4], base, base, base + len(d))
        for o, b in scan(d, minw=1):
            if o > 0 and d[o - 1] != 0: continue          # 파일 맨 앞(오프셋 0) 문자열도(2026-11-29 경고문 «一切関係ありません» 빠졌던 것)
            e = o + len(b)
            if e < len(d) and d[e] != 0: continue
            try: s = b.decode('cp932')
            except UnicodeDecodeError: continue
            a = base + o; nref = len(R.get(a, ()))
            if classify(s, nref): rows.append((name, a, len(b), nref, s))
    return rows


if __name__ == '__main__':
    rows = extract()
    out = os.path.join(ROOT, 'work', 'sysstr.tsv')
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write('id\tfile\taddr\tbytes\trefs\tjp\n')
        for k, (n, a, l, r, s) in enumerate(rows):
            f.write(f'S{k:04d}\t{n}\t{a:08X}\t{l}\t{r}\t{s}\n')
    from collections import Counter
    c = Counter(n for n, *_ in rows)
    print(f'{len(rows)}줄 · 글자 {sum(len(r[4]) for r in rows)} · 참조 없음 {sum(1 for r in rows if r[3]==0)} → {out}')
    print(dict(c))
