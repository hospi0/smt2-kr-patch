# -*- coding: utf-8 -*-
"""SJIS 평문 후보 훑기: 글꼴에 있는 2바이트 글자(0x8140~0x9872)·반각 ASCII 가 이어진 구간 (2026-11-29 조사용)"""
import re, sys, glob, os
def ok2(a, b):
    return (0x81 <= a <= 0x98) and (0x40 <= b <= 0xFC) and b != 0x7F and (a << 8 | b) <= 0x9872
def scan(d, minw=2):
    out = []; i = 0; n = len(d)
    while i < n:
        j = i; w = 0
        while j < n:
            if j + 1 < n and ok2(d[j], d[j + 1]): j += 2; w += 1
            elif 0x20 <= d[j] < 0x7F and w: j += 1
            else: break
        if w >= minw: out.append((i, d[i:j])); i = j
        else: i += 1
    return out
if __name__ == '__main__':
    for p in sys.argv[1:]:
        d = open(p, 'rb').read(); r = scan(d)
        print(f'{os.path.basename(p)}: {len(r)}구간 {sum(len(b) for _, b in r)}B')
