# -*- coding: utf-8 -*-
r"""2편 번역 검수·병합 (2026-11-29, 하스피 «말투 토큰 인물명 아이템 마법명 고유명사 줄넘침 다 확인해서 넣어줘 · DS·SH 통일»)
입력: my files/번역/smt2_*.tsv(하스피) + my files/tsv/smt2_032·033(내 번역) — 읽기만.
손 수정: work/review/manual.tsv (번호	KO) — 원문 기준이라 다시 돌려도 같은 결과.
이름 통일: work/review/names_fix.tsv (원문	기준 표기	바꿀 변형들(|)) — 원문에 그 이름이 있는 줄에서만 변형 → 기준, 뒤 조사 받침 맞춤.
줄 폭: 대사 상자 23칸(스샷 실측) — 넘치면 같은 쪽(WT/PG 사이) 안에서 {CR} 위치만 옮겨 다시 흘림(개수 그대로), 그래도 넘치면 보고.
출력: work/tr/ko_merged.tsv(빌더 입력) · work/review/changes.tsv(자동 수정 사유별) · report_*.tsv
  python tools/review.py [--survey]"""
import os, re, sys, glob, collections, difflib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import kname, kpunct
import glossary as GL
TOK = re.compile(r'\{[^}]*\}')
RV = os.path.join(ROOT, 'work', 'review')
SRC = sorted(glob.glob(os.path.join(ROOT, 'my files', '번역', 'smt2_*.tsv'))) + \
      [os.path.join(ROOT, 'my files', 'tsv', 'smt2_032.tsv'), os.path.join(ROOT, 'my files', 'tsv', 'smt2_033.tsv'),
       os.path.join(ROOT, 'work', 'review', 'extra_rows.tsv')]      # 추출기 오프셋 0 누락 보충(11-29)
NAME_TABLES = ('N악마이름', 'N아이템', 'N마법', 'N종족', 'N인물', 'N지역', 'N칵테일')


def load():
    rows = {}
    for f in SRC:
        for ln in open(f, encoding='utf-8-sig').read().splitlines()[1:]:
            p = (ln.split('\t') + [''] * 4)[:4]; rows[p[0]] = p
    return rows


def plain(s): return TOK.sub('', s).replace('　', '').replace(' ', '')


def survey(rows):
    """가타카나 낱말(3자+, 2줄+) → 번역 속 변형 · 이름 표 최종 표기(용어집 적용)와 비교"""
    table = {}
    for p in rows.values():
        if p[1].split(':')[0] in NAME_TABLES:
            k = GL.key(p[2]); g, _ = GL.apply(p[2], p[3])
            if len(k) >= 2 and GL.key(g): table.setdefault(k, GL.key(g))
    J = {i: TOK.sub(' ', p[2]) for i, p in rows.items() if p[3].strip()}
    K = {i: TOK.sub(' ', p[3]) for i, p in rows.items() if p[3].strip()}
    ids = collections.defaultdict(set)
    for i, t in J.items():
        for w in set(re.findall(r'[ァ-ヶー・]{3,}', t)): ids[w.strip('・')].add(i)
    for w in table:
        if not re.fullmatch(r'[ァ-ヶー・]+', w):
            for i, t in J.items():
                if w in t: ids[w].add(i)
    out = []
    for w, S in ids.items():
        ref = table.get(w) or table.get(w.replace('・', '')) or kname.translit(w.replace('・', ''))
        refp = ref.replace('　', '').replace(' ', '')
        if len(refp) < 2: continue
        var = collections.Counter(); where = collections.defaultdict(list)
        for i in S:
            kp = K[i]
            if refp in kp.replace('　', '').replace(' ', ''): var[ref] += 1; where[ref].append(i); continue
            best = None
            for x in re.findall(r'[가-힣]+(?:[　 ・][가-힣]+)?', kp):
                for n in range(max(1, len(refp) - 2), len(refp) + 3):
                    y = x[:n]; r = difflib.SequenceMatcher(None, y.replace('　', '').replace(' ', ''), refp).ratio()
                    if best is None or r > best[0]: best = (r, y)
            if best and best[0] >= 0.6: var[best[1]] += 1; where[best[1]].append(i)
            else: var['?'] += 1; where['?'].append(i)
        real = [v for v in var if v != '?']
        if len(real) > 1 or (real and real[0] != ref and w in table):
            out.append((w, ref, 'T' if w in table else '', len(S), var.most_common(8), {v: where[v][:4] for v in var}))
    out.sort(key=lambda x: -x[3])
    with open(os.path.join(RV, 'survey_names.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('원문\t기준(표=이름 표·용어집, 아니면 음역)\t표\t줄\t변형\t예시 번호\n')
        for r in out: f.write('\t'.join(map(str, r)) + '\n')
    return out


# ── 이름 기준 ─────────────────────────────────────────────────
# 화자 이름표·이름 표: 대사에서 많이 쓴 표기로(이름 표 줄도 같이) — 용어집(DS·SH)에 없는 것만
NAME_OVR = {'うさんくさい男': '수상쩍은 남자', 'よっぱらい': '취객', '年老いた男': '나이 든 남자', 'イカれた女': '맛이 간 여자',
            'おやかたドワーフ': '장인 드워프', 'テンプルナイト': '템플 나이트', '上品な男': '점잖은 남자', 'ブロンドの男': '금발 남자',
            'レッド・ベアー': '레드 베어'}
# 문장 속 변형 → 기준 (원문에 그 낱말이 있는 줄에서만; 변형은 정규식, 공백은 반각·전각 모두)
SENT_FIX = [('アタバク', '아타박', ['아타바쿠']), ('国津神', '국신', ['쿠니츠카미']), ('天津神', '천신', ['아마츠카미']),
            ('メシアン', '메시안', ['메시아인']), ('ベリアー', '브리아', ['베리아']), ('岡本ジム', '오카모토 짐', ['오카모토 체육관']),
            ('プラズマソード', '플라스마 소드', ['플라즈마 소드']), ('メギド', '메기도', ['메기드']), ('ツァバト', '차바트', ['차바오트']),
            ('クズリュウ', '구즈류', ['쿠즈류']), ('眠る人形', '잠든 인형', ['잠자는 인형']), ('ルキフグス', '루키푸게스', ['루키푸구스']),
            ('アヌーン', '아누운', ['아눈']), ('エリア', '에리어', ['에어리어']), ('声', '목소리', ['음성(?=[：:])']),
            ('防具屋', '방어구점', ['방어구점 주인(?=[：:])']), ('武器屋', '무기점', ['무기점 주인(?=[：:])']),
            ('うさんくさい男', '수상쩍은 남자', ['수상한 남자']), ('ブロンドの男', '금발 남자', ['금발의 남자']),
            ('レッド・ベアー', '레드 베어', ['레드・베어']), ('テンプルナイト', '템플 나이트', ['템플나이트'])]
# 표 문구 줄이기(하스피 «원문 칸 수에 맞춰 다듬기» 11-29) — 내성 설명 8칸: 조사 빼고 명사형
PHRASE_FIX = {'N내성설명': [('파마・물리에 강함', '파마・물리 강함'), ('파마・물리에 강하다', '파마・물리 강함'), ('주살・마력에 약하고', '주살・마력 약함'),
                          ('타격계 기술 반사', '타격 기술 반사'), ('마력・긴박에 강함', '마력・긴박 강함'), ('마력・긴박에 강하다', '마력・긴박 강함'),
                          ('화염・파마에 약하고', '화염・파마 약함'), ('물리 공격에 강함', '물리 공격 강함'), ('물리 공격에 강하다', '물리 공격 강함'),
                          ('다른 물리는 무효', '다른 물리 무효'), ('정신계 마법 반사', '정신 마법 반사'), ('충격・돌격에 강함', '충격・돌격 강함'),
                          ('화염・빙결에 강하고', '화염・빙결 강함'), ('주살이 잘 듣지 않는다', '주살 효과 적음')]}
JOSA_PAIRS = [('이', '가'), ('을', '를'), ('은', '는'), ('과', '와'), ('으로', '로'), ('이나', '나'), ('이라', '라'), ('이란', '란')]


def batchim(ch):
    if not '가' <= ch <= '힣': return None
    f = (ord(ch) - 0xAC00) % 28; return 0 if f == 0 else (2 if f == 8 else 1)


def fix_josa(word, rest):
    """word 바로 뒤 rest 의 조사를 word 끝 받침에 맞춤 (짝 표기 «은(는)» 꼴은 그대로)"""
    b = batchim(word[-1]) if word else None
    if b is None or rest[:1] in '(（': return rest
    for a, c in JOSA_PAIRS:
        for x in (a, c):
            if rest.startswith(x) and not rest[len(x):len(x) + 1] in '(（':
                want = c if b == 0 else a
                if a == '으로' and b == 2: want = '로'
                return want + rest[len(x):]
    return rest


def name_final(rows):
    """원문 이름 → 최종 표기: 이름 표(용어집 적용) + NAME_OVR"""
    fin = {}
    for p in rows.values():
        if p[1].split(':')[0] in NAME_TABLES:
            k = GL.key(p[2]); g, _ = GL.apply(p[2], p[3])
            if k and GL.key(g): fin.setdefault(k, GL.key(g))
    fin.update(NAME_OVR); return fin


# ── 줄 폭 ─────────────────────────────────────────────────────
BOX = 22                                     # 대사 상자 = 22칸 자동 줄바꿈(원문 22칸 넘는 줄 4개 전부 22칸째까지 공백을 채워 다음 낱말을 넘김 · {CR} 앞 원문 최대 21)
LINE = 21                                    # 줄 내용 한계({CR}·쪽 끝 앞) — 22칸이면 자동 줄바꿈과 겹쳐 빈 줄 위험
BOX_BATTLE = 23                              # 전투 상자(M6·M7) — 원문 M6:0000 = 23칸
MAXL = 5                                     # WT 조각 하나 최대 줄 수(원문 최대 5)
NAMEW = {'{AL}': 8, '{AG}': 8, '{MG}': 8, '{MN}': 8, '{ZK}': 5, '{ZO}': 5, '{IT}': 8, '{MH}': 6, '{SY}': 8, '{FI}': 8, '{NI}': 8,
         '{FO}': 8, '{SN}': 8, '{KO}': 8, '{@4005}': 8, '{@4071}': 3, '{@4076}': 3,
         '{@4063}': 8, '{@4064}': 5, '{@406B}': 8, '{@406E}': 8, '{@4069}': 5, '{@4062}': 8, '{@406F}': 8}
JOSA_PAIR_RE = re.compile(r'([은는이가을를과와])（([은는이가을를과와])）|（으）')
DIALOG = re.compile(r'^M(2104|2105|2106|2107|6|7):')


def width(seg):
    seg = JOSA_PAIR_RE.sub('J', seg); w = 0
    for m in re.split(r'(\{[^}]*\})', seg):
        w += NAMEW.get(m, 0) if m.startswith('{') else len(m)
    return w


def body_tail(s):
    """{ED} 뒤 찌꺼기(원문 패딩 사본)는 폭·흘리기에서 뺌"""
    ks = [k for k in (s.find('{ED}'), s.find('{@400F}')) if k >= 0]
    k = min(ks) if ks else -1; return (s, '') if k < 0 else (s[:k], s[k:])


JOSA_END = re.compile(r'[은는이가을를과와][（(][은는이가을를과와][）)]$|[（(]으[）)]$')
VARTOK = re.compile(r'\{(?:AL|AG|MG|MN|ZK|ZO|IT|MH|SY|FI|NI|FO|SN|KO|@40[0-9A-F]{2})\}')


def wrap_segment(text, ncr, box, line):
    """WT 조각 하나(text, {CR} ncr 개) → 다시 흘린 text 또는 None.
    줄 = 낱말(띄어쓰기) 단위. 끝 종류: CR(내용 ≤ line, {CR} 하나 씀) · 부드러운 끊김(공백을 box 칸까지 채워 자동 줄바꿈 — 이름 토큰 없는 줄만,
    부호 뒤 공백 1칸 채움은 빌더가 지우므로 금지) · 마지막(≤ line). {CR} 은 정확히 ncr 개, 줄 수 ≤ MAXL. 비용 = 부드러운 끊김 1000 + 빈칸²."""
    words = [w for w in text.split('　') if w != '']
    W = len(words)
    def join(ws):                                  # 부호 뒤는 띄어쓰기 없이(빌더 부호 규칙과 같게)
        r = ''
        for w in ws: r += ('' if not r or (r[-1] in kpunct.PUNCT and r[-1] != '}' and not JOSA_END.search(r)) else '　') + w   # «}» = 토큰 끝(부호 아님)
        return r
    if W == 0: return None
    lab = 0                                        # 화자 이름표(«퍽의 목소리：») 안에서는 끊지 않음
    for k, w in enumerate(words):
        if '：' in w and width(join(words[:k + 1])) <= 16: lab = k + 1; break
        if width(join(words[:k + 1])) > 16: break
    lw = {}
    def wid(i, j):
        if (i, j) not in lw: lw[(i, j)] = width(join(words[i:j]))
        return lw[(i, j)]
    INF = 10 ** 12; best = {(0, 0, 0): (0, None)}
    for L in range(1, MAXL + 1):
        for (i, c, l), (cost, _) in sorted(best.items()):
            if l != L - 1 or i >= W: continue
            for j in range(i + 1, W + 1):
                w = wid(i, j); seg = join(words[i:j])
                if w > box: break
                if j < lab: continue
                opts = []
                if j == W and c == ncr and w <= line: opts.append(('END', 0))
                if j < W and c < ncr and w <= line: opts.append(('CR', (line - w) ** 2))
                if j < W and not VARTOK.search(seg):
                    pad = box - w                         # 채움 ≥ 1칸(낱말 사이 띄어쓰기 자리) — 0칸이면 낱말이 붙어 버림
                    if pad >= 1 and not (pad == 1 and seg[-1] in kpunct.PUNCT and seg[-1] != '}' and not JOSA_END.search(seg)): opts.append(('SOFT', 1000 + pad * pad))
                for kind, cc in opts:
                    key = (j, c + (kind == 'CR'), L)
                    if cost + cc < best.get(key, (INF,))[0]: best[key] = (cost + cc, (i, c, l, kind))
    ends = [(v[0], k) for k, v in best.items() if k[0] == W and k[1] == ncr and v[1] and v[1][3] == 'END']
    if not ends: return None
    _, key = min(ends); out = []
    while best[key][1]:
        i, c, l, kind = best[key][1]; j = key[0]; seg = join(words[i:j])
        if kind == 'END': out.append(seg)
        elif kind == 'CR': out.append(seg + '{CR}')
        else: out.append(seg + '　' * (box - width(seg)))
        key = (i, c, l)
    out = out[::-1]
    # 부드러운 끊김 채움이 0칸이면 낱말을 붙여 씀(22칸 꽉 → 다음 글자가 다음 줄)
    return ''.join(out)


def fit_dialog(s, loc):
    """대사 한 줄(문장 전체) → (새 문장, 못 고친 조각 수, 고친 조각 수)"""
    box = BOX_BATTLE if re.match(r'^M[67]:', loc) else BOX; line = box if box == BOX_BATTLE else LINE
    body, tail = body_tail(s)
    parts = re.split(r'(\{WT\}|\{PG\}|\{TW\})', body); bad = 0; fixed = 0
    for k in range(0, len(parts), 2):
        seg = parts[k]
        lines = seg.split('{CR}')
        if all(width(l) <= line for l in lines): continue
        lead = re.match(r'^　*', seg).group(0)
        tailcr = seg.endswith('{CR}')                 # ★끝의 {CR}(다음 문장이 새 줄에서 시작) 은 제자리 고정 — 옮기면 다음 문장이 붙음(2026-11-30 «젊은이이쪽이라네»)
        body_ = seg[len(lead):len(seg) - (4 if tailcr else 0)]
        nl = wrap_segment(body_.replace('{CR}', '　'), len(lines) - 1 - (1 if tailcr else 0), box, line)
        if nl is None: bad += 1; continue
        parts[k] = lead + nl + ('{CR}' if tailcr else ''); fixed += 1
    return ''.join(parts) + tail, bad, fixed


# ── 병합 ─────────────────────────────────────────────────────
def load_manual():
    m = {}
    for f in sorted(glob.glob(os.path.join(RV, 'manual*.tsv'))):          # manual.tsv(토큰 등) · manual_short.tsv(줄이기) · manual_sys*.tsv
        for ln in open(f, encoding='utf-8').read().splitlines():
            if ln and not ln.startswith('#'):
                i, ko = ln.split('\t', 1); m[i] = ko
    return m


def merge(rows):
    import build as Bd
    man = load_manual(); fin = name_final(rows); log = []; out = {}
    sent = [(jp, ko, [re.compile(v.replace(' ', '[ 　]')) for v in vs]) for jp, ko, vs in SENT_FIX]
    for i, (no, loc, jp, ko) in rows.items():
        if i in man: log.append((i, loc, '손 수정', ko, man[i])); ko = man[i]
        if not ko.strip(): continue
        if ko == jp: log.append((i, loc, '원문과 같음 → 원문 유지', ko, '')); continue
        k = GL.key(jp)
        if k and not GL.HIRA.search(k) and (k in fin or k.replace('・', '') in fin):     # 이름만 있는 줄 → 최종 표기
            head = re.match(r'^(?:\{[^}]*\}|　)*', jp).group(0); tail = re.search(r'(?:\{[^}]*\}|　)*$', jp).group(0)
            new = head + fin.get(k, fin.get(k.replace('・', ''))).replace(' ', '　') + tail
            if new != ko: log.append((i, loc, '이름 최종 표기', ko, new)); ko = new
        else:
            g, ch = GL.apply(jp, ko)
            if ch: log.append((i, loc, '용어집', ko, g)); ko = g
            for tj, canon, pats in sent:
                if tj not in TOK.sub('', jp): continue
                for pt in pats:
                    while True:
                        m = pt.search(ko)
                        if not m or canon.replace(' ', '') in m.group(0).replace(' ', '').replace('　', '') and m.group(0).replace('　', ' ') == canon: break
                        new = ko[:m.start()] + canon + fix_josa(canon, ko[m.end():])
                        log.append((i, loc, f'이름 통일 {tj}', m.group(0), canon)); ko = new
        for a, b in PHRASE_FIX.get(loc.split(':')[0], []):
            pa = re.compile(a.replace(' ', '[ 　]'))
            if pa.search(ko): n_ = pa.sub(b.replace(' ', '　'), ko); log.append((i, loc, '표 문구 줄이기', ko, n_)); ko = n_
        if '口' in ko:                                                    # 버튼 기호로 쓴 한자 口 = 한글 «뫙» 칸(0x8CFB) → □(0x81A0)  (2026-11-30 qa12)
            n_ = ko.replace('口', '□'); log.append((i, loc, '버튼 기호 口→□', ko, n_)); ko = n_
        if DIALOG.match(loc):
            n2, bad, fx = fit_dialog(Bd.normalize(ko), loc)
            if fx: log.append((i, loc, f'줄 다시 흘림 {fx}쪽', ko, n2)); ko = n2
        out[i] = (no, loc, jp, ko)
    return out, log


def simulate(seg, box):
    """WT 조각 하나를 box 칸 자동 줄바꿈으로 찍어 봄(이름 토큰 = 최대 폭) → (줄 수, 낱말 중간 끊김 수, 토큰 탓 끊김 수, {CR} 이 box 칸 꽉 찬 뒤 온 수)"""
    items = []
    for m in re.split(r'(\{[^}]*\})', seg):
        if not m: continue
        if m == '{CR}': items.append(('CR', 0))
        elif m.startswith('{'): items.append(('T', NAMEW.get(m, 0)))
        else:
            m = JOSA_PAIR_RE.sub('J', m); items += [('C', ch) for ch in m]
    lines = 1; col = 0; mid = 0; tokmid = 0; crfull = 0; prev = None
    for kind, v in items:
        if kind == 'CR':
            if col >= box: crfull += 1
            lines += 1; col = 0; prev = None; continue
        w = v if kind == 'T' else 1
        if w == 0: continue
        if col + w > box:
            lines += 1
            if prev not in (None, '　') and not (kind == 'C' and v == '　'):
                if kind == 'T' or prev == 'T': tokmid += 1
                else: mid += 1
            col = 0
            if kind == 'C' and v == '　': prev = '　'; continue
        col += w; prev = 'T' if kind == 'T' else v
    return lines, mid, tokmid, crfull


def checks(rows, out):
    """토큰·폭 보고. 대사 = 자동 줄바꿈 흉내(낱말 중간 끊김·줄 수), 그 밖 = 칸 한계"""
    import build as Bd
    rep = []
    SEPR = r'\{CR\}|\{WT\}|\{PG\}|\{TW\}|\{@4065\}|\{@4066\}|\{@4067\}|\{@4014\}|δ'
    tmax = collections.Counter()                     # 이름 표(N)는 표 전체 원문 최대 폭 = 메뉴 칸 폭
    for p in rows.values():
        if p[1][0] == 'N':
            t = p[1].split(':')[0]; tmax[t] = max(tmax[t], max(width(x) for x in re.split(SEPR, body_tail(p[2])[0])))
    for i, (no, loc, jp, ko) in out.items():
        s = Bd.normalize(ko)
        a = collections.Counter(TOK.findall(jp)); b = collections.Counter(TOK.findall(s))
        if a != b: rep.append(('토큰', i, loc, f'JP-KO {dict(a - b)} KO-JP {dict(b - a)}', ko))
        body, _ = body_tail(s); jb, _ = body_tail(jp)
        if DIALOG.match(loc):
            box = BOX_BATTLE if re.match(r'^M[67]:', loc) else BOX
            jsegs = [x for x in re.split(r'\{WT\}|\{PG\}|\{TW\}', jb) if x]
            jbad = any(simulate(x, box)[2] or simulate(x, box)[1] for x in jsegs)     # 원문도 이름 최대 폭이면 넘치는 줄
            for seg in re.split(r'\{WT\}|\{PG\}|\{TW\}', body):
                if not seg: continue
                n, mid, tm, cf = simulate(seg, box)
                if jbad and VARTOK.search(seg): mid = 0; tm = 0
                if mid: rep.append(('대사 낱말 끊김', i, loc, f'{mid}곳', seg))
                if tm: rep.append(('대사 이름 길면 끊김', i, loc, f'{tm}곳(이름 최대 폭 가정)', seg))
                if cf: rep.append(('대사 22칸 뒤 CR', i, loc, f'{cf}곳', seg))
                if n > MAXL: rep.append(('대사 줄 수', i, loc, f'{n}>{MAXL}', seg))
            continue
        segs = re.split(SEPR, body)
        jw = max(width(x) for x in re.split(SEPR, jb))
        lim = BOX if loc[0] == 'M' else (tmax[loc.split(':')[0]] if loc[0] == 'N' else max(jw, 1))
        for x in segs:
            if width(x) > lim: rep.append(('폭', i, loc, f'{width(x)}>{lim}', x)); break
    return rep


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); os.makedirs(RV, exist_ok=True)
    rows = load()
    if '--survey' in sys.argv:
        out = survey(rows)
        print('보고', len(out))
        for r in out: print(r[0], '|', r[1], r[2], r[3], r[4])
        raise SystemExit
    out, log = merge(rows)
    with open(os.path.join(RV, 'changes.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('번호\t위치\t사유\t전\t후\n'); [f.write('\t'.join(map(str, r)) + '\n') for r in log]
    rep = checks(rows, out)
    with open(os.path.join(RV, 'report.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('종류\t번호\t위치\t내용\tKO\n'); [f.write('\t'.join(map(str, r)) + '\n') for r in rep]
    mf = os.path.join(ROOT, 'work', 'tr', 'ko_merged.tsv')
    with open(mf, 'w', encoding='utf-8', newline='\n') as f:
        f.write('번호\t위치\tJP\tKO\n'); [f.write('\t'.join(v) + '\n') for k, v in sorted(out.items())]
    print('병합', len(out), '· 자동 수정', collections.Counter(r[2].split(' ')[0] for r in log))
    print('남은 문제', sorted(collections.Counter((r[0], r[2].split(':')[0][:5]) for r in rep).items()))
