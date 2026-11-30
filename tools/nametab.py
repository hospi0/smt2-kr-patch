# -*- coding: utf-8 -*-
r"""실행 파일 안 «허프만 이름 표» (2026-11-29, docs §12)

이름(악마·아이템·마법·종족·지역·인물·칵테일·내성 설명·메뉴 명령·교섭 행동)은 SJIS 평문이 아니라
대사와 같은 니블 허프만(트리0, 교섭 행동만 트리4)으로 실행 파일에 들어 있다.
  · 0x80051174(종류, 번호) → 표에서 오프셋 u16 → 0x80056C94 (모드 0x801D1450 을 0 으로 두고 0x80057FE4 로 풀기, 바이트 경계 시작)
  · 끝 = 속성 0x4000({4544}) — 트리4 표는 끝 토큰(TERM)
표 모양 3가지:
  'sep'  : 오프셋표 offs[i] (u16), 문장 = base + offs[i]               (offs ≠ base)
  'self' : base 에 오프셋표, 문장 = base + offs[i], 개수 = offs[0]/2     (오프셋표가 문장 바로 앞)
  'hdr'  : base 의 첫 u16 = 머리 길이 h, 문장 = base + h + offs[i+1]    (0x80051478 꼴)
  python tools/nametab.py   → work/nametab.tsv + 표 범위 출력
"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import smt2tree as T

BASE = 0x80010000
# (이름, 트리, 모양, 오프셋표, 문장 기준, 참조 위치 메모)
TABLES = [
    ('메뉴명령',   0, 'sep',  0x80101FE6, 0x801020F6, '0x800670D8~'),
    ('교섭행동',   4, 'sep',  0x801025D8, 0x801026BE, '0x800670B8~'),
    ('악마이름',   0, 'self', 0x80102962, 0x80102962, '종류1 · 0x80056DBC'),
    ('내성설명',   0, 'sep',  0x801034DA, 0x801036DA, '종류13'),
    ('종족',       0, 'self', 0x801043F8, 0x801043F8, '종류11'),
    ('인물',       0, 'self', 0x801119F2, 0x801119F2, '종류12'),
    ('지역',       0, 'self', 0x801132F2, 0x801132F2, '종류4'),
    ('칵테일',     0, 'self', 0x80113388, 0x80113388, '종류14'),
    ('마법',       0, 'hdr',  0x80113486, 0x80113486, '종류7/8'),
    ('아이템',     0, 'hdr',  0x80114952, 0x80114952, '종류0/3/6'),
]


def load_exe():
    return open(os.path.join(ROOT, 'work', 'SLPM_869.24'), 'rb').read()


class NameTable:
    def __init__(self, exe, name, tree, kind, offs, base, memo=''):
        self.name, self.tree, self.kind, self.offs_at, self.base = name, tree, kind, offs, base
        B = exe[0x800:]; u16 = lambda a: struct.unpack_from('<H', B, a - BASE)[0]
        if kind == 'sep': n = (base - offs) // 2; self.ptrs = [base + u16(offs + 2 * i) for i in range(n)]
        elif kind == 'self': n = u16(base) // 2; self.ptrs = [base + u16(base + 2 * i) for i in range(n)]
        else:
            h = u16(base); n = h // 2 - 1; self.ptrs = [base + h + u16(base + 2 * (i + 1)) for i in range(n)]
        tab = T.Table.from_exe(exe, tree)
        self.data0 = base if kind == 'sep' else base + 2 * n + (2 if kind == 'hdr' else 0)   # 본문 시작
        self.entries = []; self.end = 0
        for i, p in enumerate(self.ptrs):
            if p < self.data0:                     # 오프셋 0 = 빈 칸(표 자신을 가리킴) — 원래 값 그대로 다시 씀
                self.entries.append(None); continue
            toks, q = self._dec(tab, B, p)
            self.entries.append(toks); self.end = max(self.end, q + BASE)
        self.start = min(offs, base)
    @staticmethod
    def _dec(tab, B, p):
        """끝 토큰(TERM 속성)까지. 반환 (토큰, 다음 바이트 주소 − BASE)"""
        half = 0; toks = []; q = p - BASE
        while len(toks) < 400:
            a3 = 0
            while True:
                byte = B[q]
                if half: n = byte & 15; q += 1; half = 0
                else: n = byte >> 4; half = 1
                o = (a3 & 0xFFFE) + 2 * n; a3 = tab.u(tab.node, o)
                if a3 == 0x7FFF: return toks, q + half
                if a3 & 0x8000: toks.append((tab.u(tab.leaf, o), a3 & 0x7FFF)); break
            if toks[-1][1] in T.TERM: break
        return toks, q + half


def tok_text(toks):
    out = ''
    for c, a in toks:
        if a & 0x4000: out += '{%04X}' % c if c != 0x8140 else '{%04X:%04X}' % (c, a)
        else:
            try: out += bytes([c >> 8, c & 0xFF]).decode('cp932')
            except UnicodeDecodeError: out += '{G:%04X}' % c
    return out


def load_all(exe=None):
    exe = exe or load_exe()
    return [NameTable(exe, *t) for t in TABLES]


if __name__ == '__main__':
    tabs = load_all()
    out = os.path.join(ROOT, 'work', 'nametab.tsv')
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write('표\t번호\t주소\tjp\n')
        for t in tabs:
            for i, (p, e) in enumerate(zip(t.ptrs, t.entries)):
                if e is None: continue
                f.write(f'{t.name}\t{i}\t{p:08X}\t{tok_text(e)}\n')
    for t in tabs:
        uniq = len(set(t.ptrs))
        print(f'{t.name:6s} 트리{t.tree} {t.kind:4s} {len(t.ptrs):4d}개(서로 다른 {uniq}) 범위 0x{t.start:08X}~0x{t.end:08X} ({t.end - t.start} B)')
    print('→', out)


def encode_entry(code, toks):
    nib = []
    for t in toks: nib += code[t]
    if len(nib) % 2: nib.append(0)
    return bytes((nib[i] << 4) | nib[i + 1] for i in range(0, len(nib), 2))


def roundtrip():
    """대사 묶음 + 이름 표 토큰으로 새 트리 → 이름 표 재부호화 → 새 트리로 복호 = 원래 토큰"""
    exe, banks = T.load_banks()
    tabs = load_all(exe)
    for tree in (0, 4):
        old = T.Table.from_exe(exe, tree)
        freq = {}
        for fid, s, e, mode, raw in banks:
            if (mode in (4, 5)) != (tree == 4): continue
            for m in T.Bank(raw, old).msgs:
                for t in m: freq[t] = freq.get(t, 0) + 1
        mine = [t for t in tabs if t.tree == tree]
        for t in mine:
            for toks in t.entries:
                for k in toks or (): freq[k] = freq.get(k, 0) + 1
        fixed = {0: old.root_tok(0), 2: old.root_tok(2)}
        for k in fixed.values(): freq.setdefault(k, 1)
        extra = [(T.name_values()[c], s) for c, s in old.name_lookup().items()] if tree == 0 else []
        new = T.build(freq, fixed, extra); code = new.codes()
        for t in mine:
            uniq = {}
            for p, toks in zip(t.ptrs, t.entries):
                if toks is not None: uniq.setdefault(p, toks)
            blob = b''.join(encode_entry(code, toks) for toks in uniq.values())
            B = blob + b'\0' * 8; q = 0
            for toks in uniq.values():
                back, q2 = _dec_off(new, B, q)
                assert back == toks, (t.name, tok_text(back), tok_text(toks))
                q = q2
            old_sz = t.end - t.data0
            print(f'  {t.name:6s} 본문 {old_sz} B → 새 트리 {len(blob)} B · 왕복 OK')
        print(f'트리{tree} 잎 {len(freq)} · 노드표 {len(new.node)} B')


def _dec_off(tab, B, q):
    half = 0; toks = []
    while True:
        a3 = 0
        while True:
            byte = B[q]
            if half: n = byte & 15; q += 1; half = 0
            else: n = byte >> 4; half = 1
            o = (a3 & 0xFFFE) + 2 * n; a3 = tab.u(tab.node, o)
            if a3 & 0x8000 and a3 != 0x7FFF: toks.append((tab.u(tab.leaf, o), a3 & 0x7FFF)); break
            assert a3 != 0x7FFF
        if toks[-1][1] in T.TERM: return toks, q + half
