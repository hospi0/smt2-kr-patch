# -*- coding: utf-8 -*-
r"""정식 빌더 (2026-11-29~) — 번역 TSV → 트리0·4 재구축 → 대사 묶음·이름 표·시스템 문장·글꼴 → 디스크

  python tools/build.py                 → 검사·크기 보고만(디스크 안 씀)
  python tools/build.py --fake 1.15     → KO 빈 줄을 «가짜 한글»(원문 글자 수 ×1.15)로 채워 용량 시험
  python tools/build.py --write         → work/out/…bin (원본 사본에 제자리 쓰기 · EDC/ECC)
  python tools/build.py --install       → 위 + F: 원래 트랙 덮어쓰기   (★둘 다 하스피 허락 받고)

번역 입력 = my files/tsv/smt2_*.tsv (번호·위치·JP·KO). KO 빈 줄 = 원문 그대로(토큰 그대로 보존).
적재 규칙(쓸 때 강제):
  · 제어 토큰({CR} {@400F} …) 종류·개수가 JP 와 같아야 함 — 다르면 오류 목록
  · 문장부호 뒤 공백 삭제, 반각 → 전각(게임에 반각 글꼴 없음: 반각 코드는 c−0x20 칸 = 엉뚱한 기호), ' " → ’ ”
  · 글자는 완성형 2,350(krcodec 고정 칸) 또는 글꼴 범위 0x8140~0x9872 의 cp932 — 밖이면 오류
"""
import collections, glob, os, re, struct, sys, random
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import smt2tree as T
import nametab as N
import krcodec as K
import export_tsv as X
import exebank as EB
import glossary as GL
import kpunct
GLOG = []
import assemble as AS
import exepatch as XP

TSV_GLOB = os.path.join(ROOT, 'work', 'tr', 'ko_merged.tsv')   # 검수·병합 결과(tools/review.py ← my files/번역 + 032·033)
KO_ATTR0 = 0x0100                 # 한글 잎 속성 = 0x100 + KS 순번(일반 글자 속성은 게임이 안 씀 — 이름 코드는 0xCD 이하)
PUNCT_FW = '、。，．？！…‥'             # 반각→전각 뒤 기준
HALF2FULL = {**{chr(c): chr(c + 0xFEE0) for c in range(0x21, 0x7F)}, ' ': '　', "'": '’', '"': '”', '~': '～'}


# ── 1. 번역 읽기 ─────────────────────────────────────────────
def load_ko():
    ko = {}
    for f in sorted(glob.glob(TSV_GLOB)):
        for ln in open(f, encoding='utf-8').read().splitlines()[1:]:
            p = ln.split('\t')
            if len(p) >= 4 and p[3].strip(): ko[p[1]] = p[3]
    return ko


def normalize(s):
    s = ''.join(HALF2FULL.get(c, c) if not (0xAC00 <= ord(c) <= 0xD7A3) else c for c in s)
    # 토큰 안({..})은 반각으로 되돌림
    s = re.sub(r'｛([^｝]*)｝', lambda m: '{' + m.group(1).translate({k + 0xFEE0: k for k in range(0x21, 0x7F)}) + '}', s)
    return kpunct.fix(s)        # 우리 부호 규칙: 한국식 말줄임 «…»·표준 목록 부호 뒤 공백 1칸 삭제(하스피 11-29, 1·2편 공용 kpunct)


TOK = re.compile(r'\{[^}]*\}')


# ── 2. 글자 → 토큰 ───────────────────────────────────────────
class Enc:
    def __init__(self, exe):
        self.attr = {}                                   # SJIS → 원래 속성(일반 글자, 가장 흔한 것)
        self.ctrl = {0: {}, 4: {}}                       # 표기 → (SJIS, 속성)
        self.extra = []
        for tr in (0, 4):
            t = T.Table.from_exe(exe, tr)
            for (c, a), name in X.ctrl_names(t).items(): self.ctrl[tr][name] = (c, a)
            for (c, a) in t.codes():
                if not a & 0x4000: self.attr.setdefault(c, a)
    def char(self, ch):
        if 0xE000 <= ord(ch) < 0xE005: return (AS.MARK0 + ord(ch) - 0xE000, 0x0D00 + ord(ch) - 0xE000)
        if ch in K.SLOT: return (K.SLOT[ch], KO_ATTR0 + K.SYL.index(ch))
        code = K.enc_char(ch)
        if not (0x8140 <= code <= 0x9872): raise ValueError(f'글꼴 밖 글자 {ch!r} 0x{code:X}')
        if code not in self.attr:                        # 원문에 없던 글자(（ ） 등) — 새 속성(0x0C00~, 게임은 일반 글자 속성을 안 씀)
            self.attr[code] = 0x0C00 + len(self.extra); self.extra.append(code)
        return (code, self.attr[code])
    def tokens(self, s, tr):
        # 조사 짝 «은(는)» 등 → 표식 글자(0x9540+k, 조사 훅이 받침 보고 바꿈)
        s = re.sub(r'([은는이가을를과와])（([은는이가을를과와])）', lambda m: chr(0xE000 + AS.JOSA_TEXT[(m.group(1), m.group(2))]) if (m.group(1), m.group(2)) in AS.JOSA_TEXT else m.group(0), s)
        s = s.replace('（으）', chr(0xE000 + 4))
        out = []; k = 0
        for m in TOK.finditer(s):
            out += [self.char(c) for c in s[k:m.start()]]
            name = m.group(0)
            if name not in self.ctrl[tr]: raise ValueError(f'모르는 제어 토큰 {name}')
            out.append(self.ctrl[tr][name]); k = m.end()
        out += [self.char(c) for c in s[k:]]
        return out


_CORP = None; _CPOS = [0]
def fake_ko(jp, ratio, rnd, pool):
    """용량 시험용: 제어 토큰은 그대로, 글자는 원문 글자 수 × ratio 만큼 — 실제 한국어 말뭉치(데빌 서머너 번역)를 차례로 잘라 씀"""
    global _CORP
    if _CORP is None:
        _CORP = ''.join(c for c in open(os.path.join(ROOT, 'work', 'tr', 'corpus_ds.txt'), encoding='utf-8').read()
                        if c in K.SLOT or c in '　.,!?…')
    parts = TOK.split(jp); toks = TOK.findall(jp); out = ''
    for i, p in enumerate(parts):
        n = round(len(p) * ratio); a = _CPOS[0] % (len(_CORP) - n - 1); _CPOS[0] = a + n
        out += _CORP[a:a + n] + (toks[i] if i < len(toks) else '')
    return out


# ── 3. 모으기 ────────────────────────────────────────────────
def collect(exe, banks, ko, fake=None):
    """→ items: [(위치, 트리, 원래 토큰, 새 토큰)], errors"""
    enc = Enc(exe); errs = []; items = []
    tabs = {0: T.Table.from_exe(exe, 0), 4: T.Table.from_exe(exe, 4)}
    names = {k: X.ctrl_names(v) for k, v in tabs.items()}
    rnd = random.Random(1); pool = (K.SYL[:400] * 4 + K.SYL[:1400])
    def one(loc, tr, toks):
        r0 = tabs[tr].root_tok(0)
        body = X.strip_end(toks, tr, r0); jp = X.tok_text(body, names[tr])
        tail = toks[len(body):]                          # 원래 끝 토큰 + 패딩
        s = ko.get(loc)
        g, changed = GL.apply(jp, s or '')                   # 데빌 서머너·소울 해커즈 용어 그대로(하스피 11-29)
        if changed: GLOG.append((loc, jp, s or '', g)); s = g
        if s is None and fake and jp.strip('　 '): s = fake_ko(jp, fake, rnd, pool)
        if s is None: items.append((loc, tr, toks, toks)); return
        s = normalize(s)
        a = collections.Counter(TOK.findall(jp)); b = collections.Counter(TOK.findall(s))
        if a != b: errs.append(f'{loc} 제어 토큰 다름 JP {dict(a)} KO {dict(b)}'); items.append((loc, tr, toks, toks)); return
        try: new = enc.tokens(s, tr)
        except ValueError as e: errs.append(f'{loc} {e}'); items.append((loc, tr, toks, toks)); return
        end = [t for t in tail if t[1] in T.TERM][:1]    # 끝 토큰만(패딩은 인코더가)
        items.append((loc, tr, toks, new + end))
    for fid, s0, e0, mode, raw in banks:
        tr = 4 if mode in (4, 5) else 0
        for i, m in enumerate(T.Bank(raw, tabs[tr]).msgs): one(f'M{fid}:{i:04d}', tr, m)
    for nt in N.load_all(exe):
        for i, (p, e) in enumerate(zip(nt.ptrs, nt.entries)):
            if e is not None: one(f'N{nt.name}:{i:03d}', nt.tree, e)
    for bk in EB.load_all(exe):
        for i, m in enumerate(bk.msgs): one(f'M{bk.mode}:{i:04d}', 0, m)
    return items, errs


# ── 4. 트리·크기 ─────────────────────────────────────────────
def build_trees(exe, items):
    out = {}
    for tr in (0, 4):
        old = T.Table.from_exe(exe, tr); freq = collections.Counter()
        for loc, t, o, n in items:
            if t == tr: freq.update(n)
        fixed = {0: old.root_tok(0), 2: old.root_tok(2)}
        for k in fixed.values(): freq.setdefault(k, 1)
        extra = [(T.name_values()[c], s) for c, s in old.name_lookup().items()] if tr == 0 else []
        out[tr] = T.build(dict(freq), fixed, extra)
    return out


def report(exe, banks, items, trees):
    new = {loc: n for loc, t, o, n in items}
    print('── 트리')
    for tr in (0, 4):
        cap = T.TREES[tr][2]; nb = len(trees[tr].node)
        print(f'  트리{tr} 잎 {len(trees[tr].codes())} · 노드표 {nb} B (원래 자리 {cap} B) {"OK" if nb <= cap else "★넘침 → 옮김 필요"}')
    print('── 대사 묶음 (안전 한도 32,768 B · 원래 섹터)')
    for fid, s0, e0, mode, raw in banks:
        tr = 4 if mode in (4, 5) else 0; t = trees[tr]
        bk = T.Bank(raw, T.Table.from_exe(exe, tr))
        msgs = [new[f'M{fid}:{i:04d}'] for i in range(len(bk.msgs))]
        data = bk.encode(t, msgs); sec = (len(data) + 2047) // 2048
        flag = [] if len(data) <= 32768 else ['★32KB 넘침']
        if sec > e0 - s0: flag.append(f'★섹터 {e0 - s0}→{sec}')
        print(f'  #{fid} {len(raw.rstrip(bytes(1)))} → {len(data)} B {" ".join(flag) or "OK"}')
    print('── 실행 파일 묶음 (원래 자리)')
    for bk in EB.load_all(exe):
        code = trees[0].codes(); seen = {}; tot = bk.hdr
        for i, of in enumerate(bk.offs):
            if of in seen: continue
            seen[of] = 1; tot += len(N.encode_entry(code, new[f'M{bk.mode}:{i:04d}']))
        cap = bk.cap_end - bk.start
        print(f'  모드{bk.mode} {cap} → {tot} B {"OK" if tot <= cap else "★넘침 " + str(tot - cap)}')
    print('── 이름 표 (원래 본문 자리)')
    for nt in N.load_all(exe):
        code = trees[nt.tree].codes(); tot = 0
        for i, e in enumerate(nt.entries):
            if e is not None: tot += len(N.encode_entry(code, new[f'N{nt.name}:{i:03d}']))
        cap = nt.end - nt.data0
        print(f'  {nt.name:6s} {cap} → {tot} B {"OK" if tot <= cap else "★넘침 " + str(tot - cap)}')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    exe, banks = T.load_banks()
    ko = load_ko()
    fake = float(sys.argv[sys.argv.index('--fake') + 1]) if '--fake' in sys.argv else None
    items, errs = collect(exe, banks, ko, fake)
    print(f'번역 {len(ko)}줄 읽음 · 항목 {len(items)} · 바뀐 항목 {sum(1 for x in items if x[2] != x[3])} · 오류 {len(errs)} · 용어집 적용 {len(GLOG)}')
    with open(os.path.join(ROOT, 'work', 'tr', 'glossary_applied.tsv'), 'w', encoding='utf-8', newline=chr(10)) as f:
        f.write(chr(9).join(['위치', 'JP', '원래 KO', '용어집 KO']) + chr(10))
        for r in GLOG: f.write(chr(9).join(r) + chr(10))
    for e in errs[:30]: print('  ⛔', e)
    trees = build_trees(exe, items)
    report(exe, banks, items, trees)
    if errs: raise SystemExit('⛔ 적재 오류가 있어 조립 안 함')
    import buildasm
    res = buildasm.assemble_all(exe, banks, items, trees, ko, normalize)
    print('── 조립'); [print('  ' + l) for l in res['log']]
    import verify_build
    if verify_build.run(res, items, banks): raise SystemExit('⛔ 검산 실패')
    import emu_hooks
    print('── 훅 흉내(unicorn)')
    if emu_hooks.test_josa(res['exe']) + emu_hooks.test_font10(res['exe']) + (emu_hooks.test_bank(res['exe'], res['vtab'], res['split']) if res.get('bankhook') else 0): raise SystemExit('⛔ 훅 흉내 실패')
    if '--write' in sys.argv or '--install' in sys.argv:
        if fake: raise SystemExit('⛔ 가짜 번역으로는 디스크를 만들지 않음')
        write_disc('--install' in sys.argv, res)
    elif '--dry-image' in sys.argv:                  # 이미지를 메모리에서만 만들어 다시 읽기 검산(파일 안 씀)
        write_disc(False, res, dry=True)
    return exe, banks, items, trees, res


def write_disc(install, res, dry=False):
    import imgwrite, hashlib, shutil
    import titlegfx2 as titlegfx          # 2026-11-29 v2: 1편 글자 이식(II 원본, 하스피 ㄱㄱ)
    from poc import SRC, DST_F
    E0 = open(os.path.join(ROOT, 'work', 'SLPM_869.24'), 'rb').read()
    tab = [struct.unpack_from('<H', E0, x)[0] for x in range(0xd911a, 0xda1e0, 2)]     # 내 tab 번호
    pk = open(os.path.join(ROOT, 'work', 'PACKA.BIN'), 'rb').read()
    # 타이틀 로고(하스피 시안, 2026-11-29 실기 OK)
    A, B, P, idx, newpx, info = titlegfx.make(); title = {}
    for k, t, cols in ((1997, A, slice(0, 256)), (1998, B, slice(256, 320))):
        fd = bytearray(pk[tab[k] * 2048:tab[k + 1] * 2048]); px = newpx[:, cols].tobytes()
        fd[t['pix_off']:t['pix_off'] + len(px)] = px; title[k] = bytes(fd)
    # 스테이터스 화면 라벨 그림(하스피 ㄱ 11-30, tools/statusgfx.py)
    import statusgfx
    new = statusgfx.patch(pk, res['exe'])                               # 2071 시트(그 밖 범례 포함)
    new, rep = statusgfx.patch_others(new, res['exe'], orig=pk)                   # 2061·2072 시트(실제 스테이터스 화면, 11-30 «이건 2»)
    import namebrdgfx                                                   # 이름 입력판 그림(PACKA 2068, 11-30) — 실행 파일 표와 같은 배치
    new = namebrdgfx.patch(new)
    for tim in [statusgfx.TIM] + [t for t, m, sh in statusgfx.OTHER] + [namebrdgfx.TIM]:
        k = max(i for i in range(len(tab) - 1) if tab[i] * 2048 <= tim)
        assert k not in title and tim < tab[k + 1] * 2048
        title[k] = new[tab[k] * 2048:tab[k + 1] * 2048]; print(f'  스테이터스 라벨 그림 → PACKA {k}번')
    assert sum(1 for i in range(len(pk)) if pk[i] != new[i]) == sum(1 for k in title if k >= 2061 for i in range(tab[k] * 2048, tab[k + 1] * 2048) if pk[i] != new[i])
    img = imgwrite.build_image(SRC, res, tab, title)
    # 다시 읽어 검산: 실행 파일 · 새 파일(새 목차로)
    out = os.path.join(ROOT, 'work', 'out', os.path.basename(SRC))
    if dry:
        import tempfile; fd, out = tempfile.mkstemp(suffix='.bin'); os.close(fd)
    else: os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'wb').write(img)
    from iso import Iso
    I = Iso(out); ex2 = I.read_file('/SLPM_869.24'); assert ex2 == res['exe'], '실행 파일 다시 읽기 다름'
    if res['newfiles']:
        import exepatch as XP
        X2 = XP.Exe(ex2); ta = ((X2.r32(0x80021B8C) & 0xFFFF) << 16) + ((X2.r32(0x80021B90) & 0xFFFF) ^ 0x8000) - 0x8000
        toc = [X2.r16(ta + 2 * i) for i in range(2146 + len(res['newfiles']))]
        for j, f in enumerate(res['newfiles']):
            s0 = toc[2145 + j]; n = toc[2146 + j] - s0
            got = b''.join(I.sector(imgwrite.PACKA_LBA + s0 + i) for i in range(n))
            assert got[:len(f)] == f and n == (len(f) + 2047) // 2048, f'새 파일 {2145 + j} 다시 읽기 다름'
    pk2 = I.read_file('/BIN/PACKA.BIN'); print(f'  ISO 의 PACKA 크기 {len(pk2) // 2048}섹터')
    md5 = hashlib.md5(img).hexdigest()
    print(f'결과 {"(메모리 시험 — 지움)" if dry else out} {len(img) // 2352}섹터 md5 {md5}')
    if dry: I.f.close(); os.remove(out); return
    if install:
        shutil.copyfile(out, DST_F); print('설치', DST_F, hashlib.md5(open(DST_F, 'rb').read()).hexdigest())


if __name__ == '__main__':
    main()
