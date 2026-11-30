# -*- coding: utf-8 -*-
r"""디스크 이미지 기록 (2026-11-29, docs §17)
원본 롬(D:, 읽기 전용) 사본 → 제자리 쓰기(실행 파일·오버레이·PACKA 파일) + PACKA 끝 새 파일 덧붙이기
  · 새 파일 = PACKA 끝(LBA 94533)부터. 원본 뒤 150섹터(빈 데이터)부터 쓰고 모자라면 이미지를 늘림
  · ISO: PACKA.BIN 디렉터리 레코드 크기(LE/BE) · PVD 볼륨 크기(늘어날 때)
  · 섹터마다 EDC/ECC 다시(cdecc), 새 섹터는 머리(MSF) 새로 · 서브헤더 = 데이터(08), 마지막 = 89
"""
import os, struct, sys, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import cdecc
from iso import Iso

SEC = 2352
EXE_LBA = 67202; PACKA_LBA = 68191; PACKA_SECT = 26342


def write_file(img, lba, data):
    for k in range(0, len(data), 2048):
        s = (lba + k // 2048) * SEC; sec = bytearray(img[s:s + SEC])
        chunk = data[k:k + 2048]; sec[24:24 + len(chunk)] = chunk
        cdecc.fix_any(sec, lba + k // 2048); img[s:s + SEC] = sec


def new_sector(lba, data, last):
    sec = bytearray(SEC); sec[0] = 0; sec[1:11] = b'\xff' * 10; sec[11] = 0
    cdecc.set_header(sec, lba)
    sub = bytes([0, 0, 0x89 if last else 0x08, 0]); sec[16:20] = sub; sec[20:24] = sub
    sec[24:24 + len(data)] = data
    cdecc.fix_sector(sec); return bytes(sec)


def dir_record(img, path_parts):
    """ISO 경로 → (레코드가 있는 바이트 위치(이미지 안)) — 2352 섹터 사용자 데이터 24~"""
    def rd(lba): return img[lba * SEC + 24: lba * SEC + 24 + 2048]
    pvd = rd(16); root = pvd[156:156 + 34]
    lba = struct.unpack_from('<I', root, 2)[0]; ln = struct.unpack_from('<I', root, 10)[0]
    for i, name in enumerate(path_parts):
        found = None
        for k in range((ln + 2047) // 2048):
            d = rd(lba + k); o = 0
            while o < 2048:
                rl = d[o]
                if rl == 0: break
                nm = d[o + 33:o + 33 + d[o + 32]].decode('latin1').split(';')[0]
                if nm == name:
                    found = ((lba + k) * SEC + 24 + o, struct.unpack_from('<I', d, o + 2)[0], struct.unpack_from('<I', d, o + 10)[0]); break
                o += rl
            if found: break
        if not found: raise SystemExit(f'⛔ ISO 에 {name} 없음')
        pos, lba, ln = found
    return pos


def fix_dir_sector(img, pos):
    lba = pos // SEC; s = lba * SEC; sec = bytearray(img[s:s + SEC]); cdecc.fix_any(sec, lba); img[s:s + SEC] = sec


def build_image(src, res, toc_old, title=None):
    img = bytearray(open(src, 'rb').read())
    orig_secs = len(img) // SEC
    write_file(img, EXE_LBA, res['exe'])
    I = Iso(src); files = {f: (l, s) for f, l, s in I.files}
    for name, data in res['overlays'].items():
        l, s = files['/' + name]; assert len(data) == s; write_file(img, l, data)
    for fid, data in res['packa'].items():
        assert len(data) == (toc_old[fid + 1] - toc_old[fid]) * 2048, fid
        write_file(img, PACKA_LBA + toc_old[fid], data)
    if title:
        for fid, data in title.items(): write_file(img, PACKA_LBA + toc_old[fid], data)
    # 새 파일 덧붙이기
    lba = PACKA_LBA + PACKA_SECT; total = sum((len(f) + 2047) // 2048 for f in res['newfiles'])
    k = 0
    for f in res['newfiles']:
        n = (len(f) + 2047) // 2048
        for j in range(n):
            chunk = f[j * 2048:(j + 1) * 2048]; k += 1
            sec = new_sector(lba, chunk, last=(k == total))
            if lba < orig_secs: img[lba * SEC:(lba + 1) * SEC] = sec
            else: assert len(img) == lba * SEC; img += sec
            lba += 1
    if total:
        pos = dir_record(img, ['BIN', 'PACKA.BIN'])
        newsize = (PACKA_SECT + total) * 2048
        struct.pack_into('<I', img, pos + 10, newsize); struct.pack_into('>I', img, pos + 14, newsize)
        fix_dir_sector(img, pos)
        # 원래 PACKA 마지막 섹터의 EOF 표시는 데이터(08)로
        s = (PACKA_LBA + PACKA_SECT - 1) * SEC; sec = bytearray(img[s:s + SEC]); sec[18] = 0x08; sec[22] = 0x08
        cdecc.fix_any(sec, PACKA_LBA + PACKA_SECT - 1); img[s:s + SEC] = sec
        vol = len(img) // SEC
        if vol > orig_secs:
            s = 16 * SEC; sec = bytearray(img[s:s + SEC])
            struct.pack_into('<I', sec, 24 + 80, vol); struct.pack_into('>I', sec, 24 + 84, vol)
            cdecc.fix_any(sec, 16); img[s:s + SEC] = sec
    return bytes(img)
