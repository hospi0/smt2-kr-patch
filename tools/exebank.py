# -*- coding: utf-8 -*-
r"""실행 파일 안 메시지 묶음 (2026-11-29, docs §15)
메시지 번호 0x6000~0x6FFF → 모드 6 = 0x80115BD8, 0x7000~ → 모드 7 = 0x80116F2C (0x80056B10~, 트리0).
모양은 PACKA 묶음과 같음(u16 머리 h · u16 오프셋표 · 니블 본문) — 단 오프셋이 차례대로가 아니고 각 메시지는 {ED} 에서 끝.
참조: 0x80056B1C/B34(모드6) · 0x80056B54/B70(모드7)."""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import smt2tree as T

BASE = 0x80010000
BANKS = {6: (0x80115BD8, 0x80116F2C), 7: (0x80116F2C, 0x801171D8)}     # (시작, 원래 자리 끝 — 모드7 뒤는 다른 자료)


def dec_until_term(tab, B, q):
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


class ExeBank:
    def __init__(self, exe, mode):
        B = exe[0x800:]; tab = T.Table.from_exe(exe, 0)
        self.mode = mode; self.start, self.cap_end = BANKS[mode]
        o = self.start - BASE; self.hdr = struct.unpack_from('<H', B, o)[0]; n = (self.hdr - 2) // 2
        self.offs = [struct.unpack_from('<H', B, o + 2 + 2 * i)[0] for i in range(n)]
        self.msgs = []; self.end = 0
        for of in self.offs:
            toks, q = dec_until_term(tab, B, o + self.hdr + of); self.msgs.append(toks); self.end = max(self.end, q + BASE)


def load_all(exe):
    return [ExeBank(exe, 6), ExeBank(exe, 7)]
