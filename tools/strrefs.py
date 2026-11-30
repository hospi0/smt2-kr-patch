# -*- coding: utf-8 -*-
"""코드·데이터 안의 주소 참조 모으기 (2026-11-29)
  · 코드: lui rX,hi 뒤 32명령 안의 addiu/ori/lX/sX rY, lo(rX) → hi<<16 + lo  (rX 가 다시 쓰이면 끊음)
  · 데이터: 4바이트 정렬 워드가 주소 범위 안
반환 = {주소: [참조 위치(RAM)…]}"""
import struct
from collections import defaultdict

MEMOPS = {0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B, 0x22, 0x26, 0x2A, 0x2E, 0x32, 0x3A}


def refs(blob, base, lo, hi, window=32):
    n = len(blob) // 4; W = struct.unpack_from('<%dI' % n, blob, 0)
    out = defaultdict(list)
    for k, w in enumerate(W):                                      # 워드 포인터
        if lo <= w < hi: out[w].append(base + 4 * k)
    for k, w in enumerate(W):                                      # lui 짝
        if w >> 26 != 0x0F: continue
        rx = (w >> 16) & 31; up = (w & 0xFFFF) << 16
        for j in range(k + 1, min(n, k + 1 + window)):
            v = W[j]; op = v >> 26; rs = (v >> 21) & 31; rt = (v >> 16) & 31; imm = v & 0xFFFF
            if op in (0x09, 0x0D) or op in MEMOPS:
                if rs == rx:
                    a = (up | imm) if op == 0x0D else (up + (imm - 0x10000 if imm & 0x8000 else imm)) & 0xFFFFFFFF
                    if lo <= a < hi: out[a].append(base + 4 * j)
                if op in (0x09, 0x0D) or op in (0x20, 0x21, 0x23, 0x24, 0x25, 0x22, 0x26):
                    if rt == rx: break                              # rX 덮임
            elif op == 0x0F and rt == rx: break
            elif op == 0 and ((v >> 11) & 31) == rx and v != 0: break   # R형 rd = rX
    return out
