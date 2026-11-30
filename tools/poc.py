# -*- coding: utf-8 -*-
r"""PoC (2026-11-29) — 트리0 그대로, 거의 안 쓰는 한자 잎 8개의 글꼴 칸에 한글을 그리고 첫 대사(#2104 0x1C8)만 그 부호로.
  python tools/poc.py            → 검사만(왕복·크기)
  python tools/poc.py --write    → work/out/…bin(원본 사본에 제자리 쓰기·EDC/ECC) + 미리보기
  python tools/poc.py --install  → 위 + F: 트랙 덮어쓰기
  --title 을 붙이면 타이틀 로고 한글(titlegfx) 도 넣음"""
import os, shutil, struct, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import cdecc
from iso import Iso

SRC = r'D:/hospi/My Documents/한글패치/PS1/ps/Shin Megami Tensei II (Japan) (Rev 1)/Shin Megami Tensei II (Japan) (Rev 1).bin'
DST_F = r'F:/hospi/roms/ps roms/Shin Megami Tensei II (Japan) (Rev 1)/Shin Megami Tensei II (Japan) (Rev 1).bin'
EXE_LBA = 67202; PACKA_LBA = 68191
NODE, LEAF = 0x80117EC4, 0x801187A4                 # 트리0
OTOKO = 0x800E2663                                   # 男 글자 그림 RAM 주소(JIS 35구 43점)
MAP = dict(zip('남자목소리일어나', '奪丹弾断段宙忠遅'))   # 男 과 같은 35구(칸 위치 확인됨) · 첫 장면에 안 나오는 잎
NEW_1C8 = '자：……일어나！'      # #2104 가 15섹터를 꽉 채워 원문 크기 안에 맞춤(정식 빌드는 새 트리·묶음 옮김)
GAL = ImageFont.truetype(r'C:\claude\utils\font\Galmuri-v2.40.3\Galmuri11.ttf', 12)


def fontidx(ch):
    """글꼴 칸 번호 = 실행 파일 0x800484AC 공식: (리드−0x81 또는 −0xC1)×189 + (트레일−0x40). 0x7F 빈 칸까지 셈(JIS 94칸과 다른 이유)."""
    s1, s2 = ch.encode('cp932')
    return (s1 - 0x81 if s1 < 0xA0 else s1 - 0xC1) * 189 + s2 - 0x40


def glyph_addr(ch): return OTOKO + 18 * (fontidx(ch) - fontidx('男'))   # 칸 시작 = 글꼴 구조체 0x800D4188 − 12비트 (+ 번호×144비트)


class Tree:
    def __init__(self, exe):
        self.exe = exe
        self.u = lambda a: struct.unpack_from('<H', exe, a - 0x80010000 + 0x800)[0]
        self.code = {}; self._walk(0, [])
    def _walk(self, a, path):
        for n in range(16):
            o = (a & 0xFFFE) + 2 * n; v = self.u(NODE + o)
            if v == 0x7FFF: self.code.setdefault(('END',), path + [n]); continue
            if v & 0x8000: self.code.setdefault((self.u(LEAF + o), v & 0x7FFF), path + [n])
            else: self._walk(v, path + [n])
    def decode(self, data, p, end):
        half = 0; toks = []
        while True:
            if end is not None and p >= end and half == 0: break
            a3 = 0
            while True:
                b = data[p]
                if half: n = b & 15; p += 1; half = 0
                else: n = b >> 4; half = 1
                o = (a3 & 0xFFFE) + 2 * n; a3 = self.u(NODE + o)
                if a3 == 0x7FFF: return toks, p, True
                if a3 & 0x8000: toks.append((self.u(LEAF + o), a3 & 0x7FFF)); break
            if end is None and len(toks) > 5000: break
        return toks, p, False


def bank_decode(T, f):
    hdr = struct.unpack_from('<H', f, 0)[0]; n = (hdr - 2) // 2
    offs = [struct.unpack_from('<H', f, 2 + 2 * i)[0] for i in range(n)]
    msgs = []
    for i in range(n - 1):
        toks, p, e = T.decode(f, hdr + offs[i], hdr + offs[i + 1])
        msgs.append(toks)
    last = f[hdr + offs[n - 1]:].rstrip(b'\0')   # 마지막 메시지는 끝 길이를 몰라 날 바이트 그대로(안 고침) · 파일 끝 0 채움은 뺌
    return hdr, offs, msgs, last


def bank_encode(T, hdr, msgs, last):
    out = bytearray(); offs = []
    for toks in msgs:
        offs.append(len(out)); nib = []
        for t in toks: nib += T.code[t]
        if len(nib) % 2: nib.append(0)
        out += bytes((nib[k] << 4) | nib[k + 1] for k in range(0, len(nib), 2))
    offs.append(len(out))
    head = struct.pack('<H', hdr) + b''.join(struct.pack('<H', o) for o in offs)
    assert len(head) == hdr and max(offs) < 0x10000
    return head + out + last


def sjis_val(ch): return int.from_bytes(ch.encode('cp932'), 'big')


def render(ch):
    im = Image.new('L', (16, 16), 0); d = ImageDraw.Draw(im); d.fontmode = '1'; d.text((0, 0), ch, font=GAL, fill=255)
    a = (np.array(im) > 0)[:12, :12]
    return int(''.join('1' if b else '0' for b in a.ravel()), 2).to_bytes(18, 'big'), a


def write_file(img, lba, data):
    for k in range(0, len(data), 2048):
        s = (lba + k // 2048) * 2352; sec = bytearray(img[s:s + 2352])
        chunk = data[k:k + 2048]; sec[24:24 + len(chunk)] = chunk
        cdecc.fix_any(sec, lba + k // 2048); img[s:s + 2352] = sec


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    I = Iso(SRC)
    exe = bytearray(I.read_file('/SLPM_869.24')); pk = I.read_file('/BIN/PACKA.BIN')
    T = Tree(bytes(exe))
    tab = [struct.unpack_from('<H', exe, x)[0] for x in range(0xd911a, 0xda1e0, 2)]
    s, e = tab[2104], tab[2105]; f = pk[s * 2048:e * 2048]
    hdr, offs, msgs, last = bank_decode(T, f)
    re_ = bank_encode(T, hdr, msgs, last)
    h2, o2, m2, l2 = bank_decode(T, re_ + bytes(16))
    ok = m2 == msgs and l2[:len(last)] == last
    print('#2104 메시지 %d · 다시 복호 토큰 일치 %s · 크기 %d → %d' % (len(msgs) + 1, ok, len(f), len(re_)))
    if not ok: return
    # 0x1C8 바꾸기: 원문 뒤 제어 코드는 그대로
    old = msgs[0x1C8]; tail = [t for t in old if t[1] & 0x4000][-3:]
    body = [(sjis_val(MAP.get(c, c)), next(a for (v, a) in T.code if v == sjis_val(MAP.get(c, c)) and not a & 0x4000)) for c in NEW_1C8]
    msgs[0x1C8] = body + tail
    nb = bank_encode(T, hdr, msgs, last)
    h3, o3, m3, l3 = bank_decode(T, nb + bytes(16))
    bad = [i for i in range(len(msgs)) if m3[i][:len(msgs[i])] != msgs[i] or len(m3[i]) - len(msgs[i]) > 1]   # 홀수 니블 채움 0 이 «　» 하나로 더 읽힐 수 있음(게임은 {ED} 에서 멈춤)
    if bad: print('왕복 다른 메시지', bad[:5], msgs[bad[0]], m3[bad[0]]); return
    print('새 묶음 %d B / 파일 %d B' % (len(nb), len(f)))
    assert len(nb) <= len(f)
    newf = nb + bytes(len(f) - len(nb))
    # 글꼴
    prev = []
    for ko, kj in MAP.items():
        a = glyph_addr(kj) - 0x80010000 + 0x800
        g, arr = render(ko)
        # ★게임은 이 주소 + 12비트(1.5 B)부터 144비트를 한 글자로 읽는다(실기: 윗줄 잘림·아랫줄에 다음 칸 첫 줄) → 비트 단위로 씀
        seg = int.from_bytes(exe[a:a + 20], 'big'); sh = 160 - 12 - 144
        old_g = ((seg >> sh) & ((1 << 144) - 1)).to_bytes(18, 'big')
        seg = (seg & ~(((1 << 144) - 1) << sh)) | (int.from_bytes(g, 'big') << sh)
        exe[a:a + 20] = seg.to_bytes(20, 'big'); prev.append((kj, old_g, ko, arr))
    # 미리보기: 원래 한자 | 한글
    can = np.zeros((14, 14 * 2 * len(prev)), np.uint8)
    for k, (kj, og, ko, arr) in enumerate(prev):
        ob = np.unpackbits(np.frombuffer(og, np.uint8)).reshape(12, 12)
        can[1:13, 28 * k:28 * k + 12] = ob * 255; can[1:13, 28 * k + 14:28 * k + 26] = arr * 255
    os.makedirs(os.path.join(ROOT, 'work', 'out'), exist_ok=True)
    Image.fromarray(can).resize((can.shape[1] * 6, 84), Image.NEAREST).save(os.path.join(ROOT, 'work', 'out', 'poc_글꼴_한자원본_한글.png'))
    if '--write' not in sys.argv and '--install' not in sys.argv: return
    img = bytearray(open(SRC, 'rb').read())
    write_file(img, EXE_LBA, bytes(exe))
    write_file(img, PACKA_LBA + s, newf)
    if '--title' in sys.argv:                       # 타이틀 로고 한글(tools/titlegfx.py, 하스피 시안 2026-11-29)
        import titlegfx2 as titlegfx          # 2026-11-29 v2: 1편 글자 이식(II 원본)
        A, B, P, idx, new, info = titlegfx.make()
        for k, t, cols in ((1997, A, slice(0, 256)), (1998, B, slice(256, 320))):
            ts, te = tab[k], tab[k + 1]; fd = bytearray(pk[ts * 2048:te * 2048])
            assert fd[:len(t['raw'])] == t['raw']
            px = new[:, cols].tobytes(); fd[t['pix_off']:t['pix_off'] + len(px)] = px
            diff = sum(1 for a, b in zip(fd, pk[ts * 2048:te * 2048]) if a != b)
            print('타이틀 #%d 바뀐 바이트 %d' % (k, diff))
            write_file(img, PACKA_LBA + ts, bytes(fd))
    out = os.path.join(ROOT, 'work', 'out', os.path.basename(SRC)); open(out, 'wb').write(img)
    import hashlib; print('결과', out, hashlib.md5(img).hexdigest())
    if '--install' in sys.argv:
        shutil.copyfile(out, DST_F); print('설치', hashlib.md5(open(DST_F, 'rb').read()).hexdigest())


if __name__ == '__main__':
    main()
