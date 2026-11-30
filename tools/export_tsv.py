# -*- coding: utf-8 -*-
r"""번역 TSV 내보내기 (2026-11-29)

열 = 번호 · 위치 · JP · KO
  위치  M<묶음>:<메시지>   대사 묶음(PACKA #2104~2107 트리0 · #2098·2099 트리4)
        N<표>:<번호>        실행 파일 허프만 이름 표(tools/nametab.py)
        S<파일>:<RAM 주소>  SJIS 평문 시스템 문장(tools/sysstr.py) — 예산 = 원문 바이트(나중에 옮길 수 있음)
제어 토큰 표기(tok_text / parse 와 짝):
  트리0 제어 = SJIS 칸이 ASCII 두 글자 → {CR} {WT} {ED} …, 같은 글자에 속성 둘(SU)·ASCII 아닌 것은 {@속성hex}
  트리4 제어 = 글자가 전각 공백이라 {@속성hex} (예: {@400F})
  메시지 끝의 표준 끝 토큰(트리0 {ED} · 트리4 {@400F})과 그 뒤 패딩은 빼고 보여 줌(빌더가 다시 붙임). 빈 메시지는 안 냄.
출력: work/tr/all.tsv (전체) + my files/tsv/smt2_NNN.tsv (18KB 단위, 하스피 지시 2026-10-30)
"""
import collections, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import smt2tree as T
import nametab as N

SPLIT = 18 * 1024
STD_END = {0: 0x4000, 4: 0x400F}
BANK_ORDER = [2104, 2105, 2106, 2107, 2098, 2099]


def ctrl_names(table):
    """제어 토큰 → 표기 이름 (트리별)"""
    by_c = collections.defaultdict(set)
    for (c, a) in table.codes():
        if a & 0x4000: by_c[c].add(a)
    out = {}
    for c, attrs in by_c.items():
        asc = bytes([c >> 8, c & 0xFF])
        ok = len(attrs) == 1 and all(0x41 <= b <= 0x5A for b in asc)
        for a in attrs: out[(c, a)] = '{%s}' % asc.decode() if ok else '{@%04X}' % a
    return out


def tok_text(toks, names):
    s = ''
    for c, a in toks:
        if a & 0x4000: s += names[(c, a)]
        else:
            try: s += bytes([c >> 8, c & 0xFF]).decode('cp932') if c > 0xFF else chr(c)
            except UnicodeDecodeError: s += '{G:%04X}' % c
    return s


def strip_end(toks, tree, root0):
    t = list(toks)
    while t and t[-1] == root0 and len(t) > 1 and t[-2][1] in T.TERM: t.pop()   # 끝 토큰 뒤 패딩
    if t and t[-1][1] == STD_END[tree]: t.pop()
    return t


def rows():
    exe, banks = T.load_banks()
    tabs = {0: T.Table.from_exe(exe, 0), 4: T.Table.from_exe(exe, 4)}
    names = {k: ctrl_names(v) for k, v in tabs.items()}
    bm = {fid: (mode, raw) for fid, s, e, mode, raw in banks}
    out = []
    for fid in BANK_ORDER:
        mode, raw = bm[fid]; tr = 4 if mode in (4, 5) else 0; t = tabs[tr]
        for i, m in enumerate(T.Bank(raw, t).msgs):
            s = tok_text(strip_end(m, tr, t.root_tok(0)), names[tr])
            if s.strip('　 '): out.append((f'M{fid}:{i:04d}', s))
    for nt in N.load_all(exe):
        seen = set()
        for i, (p, e) in enumerate(zip(nt.ptrs, nt.entries)):
            if e is None or p in seen: continue                     # 같은 문장을 가리키는 번호는 한 번만
            seen.add(p)
            s = tok_text(strip_end(e, nt.tree, tabs[nt.tree].root_tok(0)), names[nt.tree])
            if s.strip('　 '): out.append((f'N{nt.name}:{i:03d}', s))
    for ln in open(os.path.join(ROOT, 'work', 'sysstr.tsv'), encoding='utf-8').read().splitlines()[1:]:
        sid, f, a, nb, nref, jp = ln.split('\t')
        out.append((f'S{f.replace("BIN/", "").replace(".BIN", "").replace("SLPM_869.24", "EXE")}:{a}', jp))
    for loc, s in out:
        assert '\t' not in s and '\n' not in s, loc
    return out


def write_split(folder, stem, head, lines):
    os.makedirs(folder, exist_ok=True)
    chunks = []; cur = []; size = len(head.encode('utf-8'))
    for ln in lines:
        n = len(ln.encode('utf-8'))
        if cur and size + n > SPLIT: chunks.append(cur); cur = []; size = len(head.encode('utf-8'))
        cur.append(ln); size += n
    if cur: chunks.append(cur)
    for i, c in enumerate(chunks, 1):
        with open(os.path.join(folder, '%s_%03d.tsv' % (stem, i)), 'w', encoding='utf-8', newline='\n') as w:
            w.write(head + ''.join(c))
    return len(chunks)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    rs = rows()
    head = '번호\t위치\tJP\tKO\n'
    lines = [f'{k + 1:05d}\t{loc}\t{jp}\t\n' for k, (loc, jp) in enumerate(rs)]
    os.makedirs(os.path.join(ROOT, 'work', 'tr'), exist_ok=True)
    open(os.path.join(ROOT, 'work', 'tr', 'all.tsv'), 'w', encoding='utf-8', newline='\n').write(head + ''.join(lines))
    c = collections.Counter(loc[0] for loc, _ in rs)
    print(f'{len(rs)}줄 (대사 {c["M"]} · 이름 {c["N"]} · 시스템 {c["S"]}) · 글자 {sum(len(s) for _, s in rs)}')
    if '--write' in sys.argv:
        folder = os.path.join(ROOT, 'my files', 'tsv')
        if os.path.exists(folder) and os.listdir(folder): raise SystemExit(f'⛔ {folder} 에 이미 파일 있음 — 덮어쓰지 않음')
        n = write_split(folder, 'smt2', head, lines)
        print(f'→ {folder} smt2_001~{n:03d}.tsv')
