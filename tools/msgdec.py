# -*- coding: utf-8 -*-
r"""진여신2 메시지 복호 (2026-11-29, 실행 파일 0x80057FE4 역분석)
  니블(상위 먼저) 16갈래 트리: 노드표[현재+니블*2] → 0x7FFF 끝 · 0x8000 비트 = 잎(글자표 같은 자리 = SJIS/제어) · 아니면 다음 노드 오프셋
  표 두 벌: 모드 4·5 = 노드 0x8010130C·글자 0x80101978, 그 밖 = 0x80117EC4·0x801187A4
  메시지: 묶음=[0x801D16D0], 시작 = 묶음 + u16[묶음] + u16[묶음+2+번호*2]"""
import struct


class Dec:
    def __init__(self, mem, base=0x80000000):
        self.m = mem; self.b = base
    def u16(self, a): return struct.unpack_from('<H', self.m, a - self.b)[0]
    def u32(self, a): return struct.unpack_from('<I', self.m, a - self.b)[0]
    def char(self, p, half, node, leaf):
        a3 = 0
        for _ in range(1000):
            byte = self.m[p - self.b]
            if half: n = byte & 15; p += 1; half = 0
            else: n = byte >> 4; half = 1
            o = (a3 & 0xFFFE) + n * 2
            a3 = self.u16(node + o)
            if a3 == 0x7FFF: return None, p, half, 0
            if a3 & 0x8000: return self.u16(leaf + o), p, half, a3 & 0x7FFF
        return None, p, half, 0
    def message(self, p, mode=4, limit=400):
        node, leaf = (0x8010130C, 0x80101978) if mode in (4, 5) else (0x80117EC4, 0x801187A4)
        out = []; half = 0
        for _ in range(limit):
            c, p, half, at = self.char(p, half, node, leaf)
            if c is None: break
            out.append(c)
        return out, p


def text(codes):
    s = ''
    for v in codes:
        if v >= 0x8140:
            try: s += bytes([v >> 8, v & 255]).decode('cp932'); continue
            except UnicodeDecodeError: pass
        s += '{%04X}' % v
    return s
