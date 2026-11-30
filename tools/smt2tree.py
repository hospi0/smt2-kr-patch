# -*- coding: utf-8 -*-
r"""진여신2 니블 16갈래 허프만 트리 — 읽기·새로 만들기·메시지 묶음 재부호화 (2026-11-29)

게임 규칙(실행 파일 역분석, docs §6·§10):
  복호 0x80057FE4: 노드표[현재&0xFFFE + 니블*2] → 0x7FFF 끝 / 0x8000 비트 = 잎(속성 = 값&0x7FFF, 글자 = 잎표 같은 자리) / 그 밖 = 다음 노드 바이트 오프셋
  속성 0x4000 비트 = 제어 코드(점프표 0x800132B4 의 번호 = 속성&0x3FFF). 그 밖 글자는 SJIS(잎표 값)만 찍음.
  ★뿌리 0번 = 패딩 니블 0 이 복호되는 자리 → 원래 토큰 고정 (트리0 = 전각 공백 속성0, 트리4 = {400F})
  ★뿌리 2번 = 대기 코드 처리(0x80059A04)가 다음 날 니블 «2» 를 엿봄 → 원래 토큰 고정 (트리0 = ED 0x4000, 트리4 = ！)
  ★이름 역조회 0x80056EEC: 이름 바이트 → 값(0x8000|코드, 탁점 0xA0xx·반탁 0x90xx) → 트리0 노드표를 0xFFFF 까지 «평평하게» 훑어
     처음 같은 값 자리의 잎표 SJIS. → 이름 값 206개는 노드표 안에 있어야 함(닿지 않는 칸이라도 됨) + 노드표 끝 0xFFFF.
  토큰 = (SJIS, 속성). 제어 코드는 잎 글자가 공백이고 속성으로만 구분되므로 반드시 쌍으로 보존.
"""
import heapq, json, os, struct, itertools

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXE_BASE = 0x80010000
TREES = {0: (0x80117EC4, 0x801187A4, 0x8E0), 4: (0x8010130C, 0x80101978, 0x66C)}   # 노드, 잎, 표 하나 크기(바이트)
TERM = {0x4000, 0x400F, 0x4014}           # 마지막 메시지 끝 판정용


def name_values():
    """이름 바이트 0..0xCD → 노드표 값 (0x80056EEC 그대로)"""
    out = {}
    for c in range(0xCE):
        if c == 0xCD: v = 0xA05E
        elif c >= 0xC8: v = (c - 0xC8 - 0x6F8B) & 0xFFFF
        elif c >= 0xAF: v = (c - 0xAF - 0x5F9F) & 0xFFFF
        elif c >= 0x9B: v = (c - 0x9B - 0x5FD6) & 0xFFFF
        else: v = c | 0x8000
        out[c] = v
    return out


class Table:
    """노드표·잎표 한 벌 (바이트열)."""
    def __init__(self, node: bytes, leaf: bytes):
        self.node, self.leaf = node, leaf
    @classmethod
    def from_exe(cls, exe, mode):
        n, l, sz = TREES[0 if mode not in (4, 5) else 4]
        b = exe[0x800:]
        return cls(b[n - EXE_BASE:n - EXE_BASE + sz], b[l - EXE_BASE:l - EXE_BASE + sz])
    def u(self, t, o): return struct.unpack_from('<H', t, o)[0] if o + 2 <= len(t) else 0xFFFF
    def codes(self):
        """토큰 → 니블 경로(처음 만난 경로)"""
        code = {}
        def walk(a, path):
            for n in range(16):
                o = (a & 0xFFFE) + 2 * n; v = self.u(self.node, o)
                if v == 0x7FFF: continue
                if v & 0x8000: code.setdefault((self.u(self.leaf, o), v & 0x7FFF), path + [n])
                else: walk(v, path + [n])
        walk(0, []); return code
    def root_tok(self, n):
        v = self.u(self.node, 2 * n); assert v & 0x8000 and v != 0x7FFF
        return (self.u(self.leaf, 2 * n), v & 0x7FFF)
    def name_lookup(self):
        """이름 코드 → SJIS (게임과 같은 평평한 훑기)"""
        res = {}
        vals = [self.u(self.node, o) for o in range(0, len(self.node), 2)]
        for c, v in name_values().items():
            for i, x in enumerate(vals):
                if x == 0xFFFF: break
                if x == v: res[c] = self.u(self.leaf, 2 * i); break
        return res
    # ── 복호(게임 0x80057FE4 그대로) ──
    def decode(self, data, p, end=None, stop_term=False, limit=6000):
        half = 0; toks = []
        while len(toks) < limit:
            if end is not None and p >= end and half == 0: break
            a3 = 0
            while True:
                if p >= len(data): return toks, p
                byte = data[p]
                if half: n = byte & 15; p += 1; half = 0
                else: n = byte >> 4; half = 1
                o = (a3 & 0xFFFE) + 2 * n; a3 = self.u(self.node, o)
                if a3 == 0x7FFF: return toks, p
                if a3 & 0x8000: toks.append((self.u(self.leaf, o), a3 & 0x7FFF)); break
            if stop_term and end is not None and p >= end and toks[-1][1] in TERM: break
        return toks, p


def build(freq, fixed_root, extra_values=(), node_cap=None):
    """freq: {토큰: 횟수}. fixed_root: {뿌리 칸: 토큰}. extra_values: 노드표 안에 꼭 있어야 할 (값, SJIS) — 닿지 않는 칸으로 덧붙임.
    반환 Table. 16갈래 허프만(뿌리 고정 칸은 깊이 1)."""
    toks = [t for t in freq if t not in fixed_root.values()]
    # 뿌리에서 고정 칸을 뺀 나머지 자리 수 = 16 − 고정 수 → 뿌리 아래를 (16−k)갈래로 보고 허프만
    k = len(fixed_root); R = 16 - k
    cnt = itertools.count()
    heap = [(freq[t], next(cnt), ('L', t)) for t in toks]
    # 일반 노드는 16갈래, 뿌리만 R갈래 — 잎 수를 맞춰 마지막 합치기가 정확히 R 개가 되도록 빈 잎(0) 채움
    n = len(heap)
    if n > R:
        while (n - R) % 15: heap.append((0, next(cnt), ('E',))); n += 1
    heapq.heapify(heap)
    while len(heap) > R:
        kids = [heapq.heappop(heap) for _ in range(16)]
        heapq.heappush(heap, (sum(x[0] for x in kids), next(cnt), ('N', [x[2] for x in kids])))
    rest = [x[2] for x in sorted(heap, key=lambda x: -x[0])]
    rootkids = [None] * 16
    for slot, t in fixed_root.items(): rootkids[slot] = ('L', t)
    it = iter(rest)
    for i in range(16):
        if rootkids[i] is None: rootkids[i] = next(it, ('E',))
    # 배치: 너비 우선, 노드 k 는 오프셋 32k
    node = []; leaf = []; queue = [rootkids]; qi = 0
    while qi < len(queue):
        kids = queue[qi]; qi += 1
        for kid in kids:
            if kid[0] == 'L':
                c, a = kid[1]; assert a < 0x7FFF
                node.append(0x8000 | a); leaf.append(c)
            elif kid[0] == 'E': node.append(0x7FFF); leaf.append(0)
            else:
                queue.append(kid[1]); node.append(32 * (len(queue) - 1)); leaf.append(0)
                assert 32 * (len(queue) - 1) < 0x7FFF
    have = set(node)
    for v, c in extra_values:
        if v not in have: node.append(v); leaf.append(c); have.add(v)
    node.append(0xFFFF); leaf.append(0)
    nb = struct.pack('<%dH' % len(node), *node); lb = struct.pack('<%dH' % len(leaf), *leaf)
    if node_cap is not None: assert len(nb) <= node_cap, ('노드표 넘침', len(nb), node_cap)
    return Table(nb, lb)


def encode_msgs(code, msgs, root0):
    """끝 패딩 니블 0 은 뿌리 0번 토큰으로 복호됨(메시지 경계 밖이라 게임은 안 읽음) — 비교는 same() 이 끝 뿌리0 하나를 무시."""
    out = bytearray(); offs = []
    for toks in msgs:
        offs.append(len(out)); nib = []
        for t in toks: nib += code[t]
        if toks and toks[-1] == root0 and len(code[root0]) == 1 and len(nib) % 2: nib.pop()   # 끝 뿌리0 이 홀수 자리 → 빼도 짝수, 다음 메시지 경계라 안 읽힘
        if len(nib) % 2: nib.append(0)
        out += bytes((nib[i] << 4) | nib[i + 1] for i in range(0, len(nib), 2))
    return out, offs


class Bank:
    """메시지 묶음: u16 머리(데이터 시작) + u16 오프셋표 + 니블 데이터. 마지막 메시지는 끝 토큰까지."""
    def __init__(self, raw, tab):
        self.raw = raw
        hdr = struct.unpack_from('<H', raw, 0)[0]; n = (hdr - 2) // 2
        offs = [struct.unpack_from('<H', raw, 2 + 2 * i)[0] for i in range(n)]
        self.hdr = hdr; self.msgs = []
        for i in range(n - 1):
            self.msgs.append(tab.decode(raw, hdr + offs[i], hdr + offs[i + 1])[0])
        rawlen = len(raw[hdr + offs[-1]:].rstrip(b'\0'))
        self.msgs.append(tab.decode(raw + b'\0' * 8, hdr + offs[-1], hdr + offs[-1] + rawlen, stop_term=True)[0])
    def encode(self, tab, msgs=None):
        msgs = self.msgs if msgs is None else msgs
        data, offs = encode_msgs(tab.codes(), msgs, tab.root_tok(0))
        head = struct.pack('<H', self.hdr) + b''.join(struct.pack('<H', o) for o in offs[:len(msgs)])
        assert len(head) == self.hdr and max(offs) < 0x10000, '오프셋 16비트 넘침'
        return head + data


def same(a, b, root0):
    """패딩 니블이 만드는 끝 뿌리0 토큰 하나 차이는 같은 것으로 (한쪽에만 하나 더 있는 경우)"""
    return a == b or (a[-1:] == [root0] and a[:-1] == b) or (b[-1:] == [root0] and b[:-1] == a)


def load_banks():
    exe = open(os.path.join(ROOT, 'work', 'SLPM_869.24'), 'rb').read()
    banks = json.load(open(os.path.join(ROOT, 'work', 'msgbanks.json')))
    pk = open(os.path.join(ROOT, 'work', 'PACKA.BIN'), 'rb'); out = []
    for fid, s, e, n, mode in banks:
        pk.seek(s * 2048); raw = pk.read((e - s) * 2048)
        out.append((fid, s, e, mode, raw))
    return exe, out


def selftest():
    """일본어 원문 → 새 트리 재부호화 → 새 표로 복호 = 토큰 일치 (빌더 검증)"""
    exe, banks = load_banks()
    for tree in (0, 4):
        old = Table.from_exe(exe, tree)
        bs = [(fid, Bank(raw, old), raw) for fid, s, e, mode, raw in banks if (mode in (4, 5)) == (tree == 4)]
        freq = {}
        for _, bk, _ in bs:
            for m in bk.msgs:
                for t in m: freq[t] = freq.get(t, 0) + 1
        fixed = {0: old.root_tok(0), 2: old.root_tok(2)}
        for t in fixed.values(): freq.setdefault(t, 1)
        extra = []
        if tree == 0:
            nl = old.name_lookup(); nv = name_values()
            extra = [(nv[c], s) for c, s in nl.items()]
            print('이름 코드 찾음', len(nl), '/', len(nv))
        new = build(freq, fixed, extra)
        if tree == 0: assert new.name_lookup() == old.name_lookup(), '이름 역조회 다름'
        assert new.root_tok(0) == old.root_tok(0) and new.root_tok(2) == old.root_tok(2)
        tot_old = tot_new = 0
        for fid, bk, raw in bs:
            enc = bk.encode(new)
            chk = Bank(enc + b'\0' * 64, new)
            assert all(same(a, b, new.root_tok(0)) for a, b in zip(chk.msgs, bk.msgs)) and len(chk.msgs) == len(bk.msgs), ('왕복 불일치', fid)
            # 원래 표로 무변경 재부호화도 원본 크기 이하인지
            tot_old += len(raw.rstrip(b'\0')); tot_new += len(enc)
            print('  #%d 메시지 %d · 원본 %d B → 새 트리 %d B · 왕복 OK' % (fid, len(bk.msgs), len(raw.rstrip(b'\0')), len(enc)))
        print('트리%d 잎 %d · 노드표 %d B (원래 자리 %d B) · 묶음 합 %d → %d' % (tree, len(freq), len(new.node), TREES[tree][2], tot_old, tot_new))


if __name__ == '__main__':
    selftest()
