# -*- coding: utf-8 -*-
r"""진여신 1·2편 번역 전수 검사 (2026-11-30, 하스피 «진여신 1 2편 둘다 명사 인물 용어 줄넘침 등등 검사해»)
입력 = 빌더가 읽는 최종 번역(1편 work/tr/ko_merged.tsv + work/review/extra_rows.tsv · 2편 work/tr/ko_merged.tsv) — 읽기만.
검사:
  이름갈림   원문 가타카나 이름(3자+, 2줄+)마다 번역 표기가 갈렸나(가나→자모 근사, tengai4 name_survey 방식)
  용어집     DS·SH 용어집 낱말이 «문장 안»에 있는데 번역에 그 표기가 없음
  교차       1편·2편 이름 줄(히라가나 없는 짧은 줄)이 같은 원문인데 번역이 다름
  화자       화자 이름표(«…：») 원문 같은데 번역 갈림
  조사       {816}사전 낱말·이름 뒤 을/를·이/가·은/는·와/과·로/으로 받침 틀림, 일반 낱말 뒤 을/를 틀림
  남은원문   번역에 가나·한자 남음(토큰 인자 빼고)
  폭         1편 설명문(T9b) 고정 폭 자동 줄바꿈에서 낱말 중간 끊김·원문 공백 맞춤 찌꺼기 / 1편 표 줄 원문 최대 폭 넘침 / 2편 review.py 보고
  말투       같은 화자가 존댓말·반말 섞음(보고만)
출력 = 각 프로젝트 work/review/qa12_<종류>.tsv · 요약 출력
  python tools/qa12.py"""
import os, re, sys, glob, collections, difflib
HERE = os.path.dirname(os.path.abspath(__file__)); P2 = os.path.dirname(HERE); P1 = os.path.join(os.path.dirname(P2), 'smt1-kr-patch')
sys.path.insert(0, HERE)
import glossary as GL
import kpunct
TOK = re.compile(r'\{8(?:01|16|2[0-3])\}.|\{[^}]*\}')            # 1편 «토큰+인자 한 글자» 포함
HIRA = re.compile(r'[ぁ-ゟ]')
KATA = re.compile(r'[ァ-ヶ][ァ-ヶー・＝]{2,}')
JPCH = re.compile(r'[ぁ-ゟァ-ヺ一-鿿々]')


# ── 읽기 ─────────────────────────────────────────────────────
def rows1():
    R = {}
    for l in open(os.path.join(P1, 'work', 'tr', 'ko_merged.tsv'), encoding='utf-8').read().splitlines()[1:]:
        p = l.split('\t')
        if len(p) >= 4 and p[3].strip(): R[p[1]] = (p[0], p[2], p[3])
    for l in open(os.path.join(P1, 'work', 'review', 'extra_rows.tsv'), encoding='utf-8').read().splitlines()[1:]:
        p = l.split('\t')
        if len(p) >= 4: R[p[1]] = (p[0], p[2], p[3])
    for loc, (i, jp, ko) in list(R.items()):                         # 빌더와 같게 용어집 적용
        g, ch = GL.apply(jp, ko)
        if ch: R[loc] = (i, jp, g)
    return R


def rows2():
    R = {}
    for l in open(os.path.join(P2, 'work', 'tr', 'ko_merged.tsv'), encoding='utf-8').read().splitlines()[1:]:
        p = l.split('\t')
        if len(p) >= 4 and p[3].strip(): R[p[1]] = (p[0], p[2], p[3])
    return R


def plain(s): return TOK.sub('', s).replace('　', '').replace(' ', '')


# ── 자모 근사(tengai4 name_survey) ────────────────────────────
K2H = dict(zip('アイウエオカキクケコサシスセソタチツテトナニヌネノハヒフヘホマミムメモヤユヨラリルレロワヲガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポヴ',
               '아이우에오카키쿠케코사시스세소타치츠테토나니누네노하히후헤호마미무메모야유요라리루레로와오가기구게고자지즈제조다지즈데도바비부베보파피푸페포부'))
SMALL = {'ャ': 'ㅑ', 'ュ': 'ㅠ', 'ョ': 'ㅛ', 'ァ': 'ㅏ', 'ィ': 'ㅣ', 'ゥ': 'ㅜ', 'ェ': 'ㅔ', 'ォ': 'ㅗ'}
CHO = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ'; JUNG = 'ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ'; JONG = ' ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ'


def jamo(s):
    o = []
    for c in s:
        n = ord(c) - 0xAC00
        if 0 <= n < 11172: o += [CHO[n // 588], JUNG[n % 588 // 28]] + ([JONG[n % 28]] if n % 28 else [])
        else: o.append(c)
    return ''.join(o)


def approx(k):
    o = []
    for c in k:
        if c in K2H: o.append(jamo(K2H[c]))
        elif c in SMALL and o: o[-1] = o[-1][:-1] + SMALL[c]
        elif c == 'ン': o.append('ㄴ')
        elif c == 'ッ': o.append('ㅅ')
    return ''.join(o)


def grams(t):
    out = set()
    for seg in re.findall(r'[가-힣A-Za-zＡ-Ｚ]+(?:[ 　][가-힣A-Za-zＡ-Ｚ]+){0,2}', TOK.sub(' ', t)):
        w = re.split(r'[ 　]', seg)
        for a in range(len(w)):
            for b in range(a + 1, len(w) + 1):
                s = ' '.join(w[a:b])
                if len(s.replace(' ', '')) >= 2: out.add(s)
                if b == a + 1 and len(w[a]) > 2: out.add(w[a][:-1])
                if b == a + 1 and len(w[a]) > 3: out.add(w[a][:-2])
    return out


def name_split(R):
    """이름 갈림: [(원문, 줄 수, {표기: [위치…]})]"""
    occ = collections.defaultdict(list)
    for loc, (i, jp, ko) in R.items():
        for k in set(KATA.findall(TOK.sub(' ', jp))):
            k = k.strip('・＝')
            if len(k.replace('ー', '').replace('・', '')) >= 3: occ[k].append(loc)
    out = []
    for k, locs in sorted(occ.items(), key=lambda x: -len(x[1])):
        if len(locs) < 2: continue
        ap = approx(k.replace('・', '').replace('＝', ''))
        if len(ap) < 3: continue
        pick = collections.defaultdict(list)
        for loc in locs:
            best = (0, None)
            for g in grams(R[loc][2]):
                r = difflib.SequenceMatcher(None, jamo(g.replace(' ', '')), ap).ratio()
                if r > best[0]: best = (r, g)
            if best[0] >= 0.6: pick[best[1].replace(' ', '')].append(loc)
        order = sorted(pick, key=lambda v: -len(pick[v]))
        for v in order[1:]:
            for u in order:
                if u != v and u in pick and v in pick and len(pick[u]) >= len(pick[v]) and (v.startswith(u) or u.startswith(v)):
                    pick[u] += pick.pop(v); break
        if len(pick) >= 2: out.append((k, len(locs), dict(pick)))
    return out


# ── 이름 줄(히라가나 없는 짧은 줄) ─────────────────────────────
def is_name_row(jp):
    k = GL.key(jp)
    return k and not HIRA.search(k) and len(k) <= 12 and not re.search(r'[。、！？：＞]', k) and not re.fullmatch(r'[０-９Ａ-Ｚ　・－]+', k)


def name_map(R):
    m = collections.defaultdict(collections.Counter)
    for loc, (i, jp, ko) in R.items():
        if is_name_row(jp): m[GL.key(jp)][GL.key(ko).replace('　', ' ')] += 1
    return m


# ── 용어집 문장 안 ───────────────────────────────────────────
def gloss_in_sentence(R):
    """가타카나 용어(3자+)가 원문 «낱말 전체»(앞뒤 가타카나 아님)로 나오는데 번역에 용어집 표기 없음. 한자 용어는 일반 낱말이 섞여 뺌."""
    tb = {k: v for k, v in GL.table().items() if len(k) >= 3 and re.fullmatch(r'[ァ-ヶー・]+', k)}
    out = []
    for loc, (i, jp, ko) in R.items():
        if is_name_row(jp): continue                              # 이름 줄은 빌더가 통째로 용어집 적용
        J = TOK.sub(' ', jp); K = plain(ko)
        for run in set(re.findall(r'[ァ-ヶー・]+', J)):
            for k in {run, run.strip('・')} | set(run.split('・')):
                if k in tb and tb[k].replace(' ', '') not in K: out.append((loc, k, tb[k], ko)); break
    return out


# ── 화자 이름표 ─────────────────────────────────────────────
LABEL = re.compile(r'^(?:\{[^}]*\}|　)*([^：{}　]{1,12})：')


def speakers(R):
    m = collections.defaultdict(lambda: collections.defaultdict(list))
    for loc, (i, jp, ko) in R.items():
        a = LABEL.match(jp); b = LABEL.match(ko)
        if a: m[a.group(1)][b.group(1) if b else '(이름표 없음)'].append(loc)
    return {k: v for k, v in m.items() if len(v) >= 2}


# ── 조사 ─────────────────────────────────────────────────────
def bat(ch):
    if not '가' <= ch <= '힣': return None
    f = (ord(ch) - 0xAC00) % 28; return 0 if f == 0 else (2 if f == 8 else 1)


PAIRS = {'을': 1, '를': 0, '이': 1, '가': 0, '은': 1, '는': 0, '과': 1, '와': 0}
WORD_EUL_OK = ('마을', '가을', '고을', '이을', '그을', '끌어')


def josa(R, dict_ko=None):
    out = []
    for loc, (i, jp, ko) in R.items():
        # ① {816}X 사전 낱말 뒤(1편)
        if dict_ko:
            for m in re.finditer(r'\{816\}(.)([을를이가은는과와]|으로|로)(?![(（])', ko):
                w = dict_ko.get(m.group(1))
                if not w: continue
                b = bat(w.rstrip(' 　')[-1:] or ' ')
                if b is None: continue
                j = m.group(2)
                if j in ('로', '으로'):
                    if (j == '로') != (b in (0, 2)): out.append((loc, f'{{816}}{m.group(1)}={w} + {j}', ko))
                elif PAIRS[j] != (1 if b else 0): out.append((loc, f'{{816}}{m.group(1)}={w} + {j}', ko))
        # ② 일반 낱말 뒤 을/를(을/를 은 낱말 일부가 거의 아님)
        for m in re.finditer(r'([가-힣]+)(을|를)(?=[ 　,.!?…、。！？{]|$)', ko):
            w = m.group(1); b = bat(w[-1])
            if (w + m.group(2)).endswith(WORD_EUL_OK): continue
            if (m.group(2) == '을') != bool(b): out.append((loc, f'{w}+{m.group(2)}', ko))
    return out


# ── 남은 원문 ────────────────────────────────────────────────
ANYARG = re.compile(r'\{[^}]*\}[^{]?|^[^{]＞')                      # 토큰 바로 뒤 한 글자·줄머리 «X＞» = 인자·코드일 수 있음(원문과 같은 자리)


def leftover(R):
    out = []
    for loc, (i, jp, ko) in R.items():
        k = ANYARG.sub('', re.split(r'\{ED\}|\{@400F\}', ko)[0])          # 2편 {ED} 뒤 = 원문 패딩 사본
        if JPCH.search(k): out.append((loc, ''.join(sorted(set(JPCH.findall(k)))), ko))
    return out


# ── 말투(보고만) ────────────────────────────────────────────
POLITE = re.compile(r'(니다|니까|세요|에요|예요|해요|어요|아요|지요|죠|군요|네요|나요|가요|래요|게요|까요|십시오|시오)[!?.…！？。]*$')


def tone(R):
    sp = collections.defaultdict(lambda: [0, 0, []])
    for loc, (i, jp, ko) in R.items():
        a = LABEL.match(ko)
        if not a: continue
        body = ko[a.end():]
        for seg in re.split(r'\{80[05]\}|\{CR\}|\{WT\}|\{PG\}', body):
            s = TOK.sub('', seg).strip(' 　')
            if not re.search(r'[가-힣][!?.…！？。]*$', s): continue
            if POLITE.search(s): sp[a.group(1)][0] += 1
            else: sp[a.group(1)][1] += 1; sp[a.group(1)][2].append(loc) if len(sp[a.group(1)][2]) < 6 else None
    return {k: v for k, v in sp.items() if min(v[0], v[1]) >= 3 and min(v[0], v[1]) / (v[0] + v[1]) >= 0.2}


# ── 1편 설명문 고정 폭 ────────────────────────────────────────
def t9b_width(R1x):
    global R1, DKX
    sys.path.insert(0, os.path.join(P1, 'tools')); import smt1text as T
    import review1 as R1
    R1x_ = R1x
    cm = T.charmap(); inv = {}
    for c, ch in sorted(cm.items()): inv.setdefault(ch, c)
    DJ = {}; DK = {}
    for loc, (i, jp, ko) in R1x_.items():
        if loc.startswith('T25:'): n = int(loc.split(':')[1]); DJ[n] = jp; DK[n] = ko
    DKX = {cm[n]: v for n, v in DK.items() if n in cm}
    def exp(s, D): return TOK.sub('', re.sub(r'\{816\}(.)', lambda m: D.get(inv.get(m.group(1), -1), '□□□□'), s))
    out = []
    for loc, (i, jp, ko) in R1x_.items():
        if loc[0] == 'S' or loc.startswith(('T25:', 'T9a:')): continue
        if '{800}' in jp: continue                                    # 줄바꿈 코드 쓰는 줄은 공백 맞춤 아님
        j = exp(jp, DJ); k = exp(ko, DK)
        ends = [m.end() for m in re.finditer(r'　+', j) if m.end() < len(j) and m.end() - m.start() >= 1]
        W = None
        for w in (8, 10, 22):
            if ends and all(e % w == 0 for e in ends): W = w; break
        if W is None:
            if loc.startswith('T9b:') and len(k) > 22: out.append((loc, '폭 미상(원문에 맞춤 공백 없음)', f'{len(k)}칸', '|'.join(k[x:x + 10] for x in range(0, len(k), 10)), ko))
            continue
        kj = re.sub(r'([은는이가을를과와])[（(]([은는이가을를과와])[）)]', r'', k)        # 조사 짝 = 화면 1칸
        lines = [kj[x:x + W] for x in range(0, len(kj), W)]
        junk = [l for l in lines[1:] if l.startswith(('　', ' '))]
        prob = []
        if junk: prob.append('줄머리 공백')
        # 낱말 단위 배치·창 최대 줄 수는 review1.relayout 이 병합 때 강제·검사(보고 = 1편 work/review/report.tsv)
        if prob:
            out.append((loc, f'{W}칸 줄바꿈', ' '.join(prob), '|'.join(lines), ko))
    return out


def table_width1(R1):
    """1편 S 대사 = review1(21칸) 이미 검사 · 나머지 표 줄: 같은 표 원문 최대 줄 폭 넘침"""
    SEP = r'\{80[05]\}'
    tmax = collections.Counter()
    for loc, (i, jp, ko) in R1.items():
        t = loc.split(':')[0] if ':' in loc else loc[:1]
        tmax[t] = max(tmax[t], max(len(TOK.sub('', x)) for x in re.split(SEP, jp)))
    out = []
    for loc, (i, jp, ko) in R1.items():
        if loc.startswith(('S', 'T9b', 'T25', 'T9a')) or loc[0] in 'XO': continue      # X·O 는 빌더 바이트 예산 검사, T9b 위
        t = loc.split(':')[0] if ':' in loc else loc[:1]
        lim = max(tmax[t], 21) if re.match(r'T(2[7-9]|3[89]|4[0-3])$|U3[01]$', t) else tmax[t]   # 전투 대화창 = 스샷 실측 약 22칸 → 21까지 허용
        if lim == 0: continue
        for x in re.split(SEP, kpunct.fix(ko)):
            if re.search(r'　{3,}', x): continue                        # 공백 맞춤 줄은 폭_설명문에서
            w = len(TOK.sub('', re.sub(r'([은는이가을를과와])（([은는이가을를과와])）', 'J', x)))
            if w > lim: out.append((loc, f'{w}>{lim}', x, ko)); break
    return out


# ── 출력 ─────────────────────────────────────────────────────
def write(proj, name, head, rows):
    p = os.path.join(proj, 'work', 'review', f'qa12_{name}.tsv')
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\t'.join(head) + '\n')
        for r in rows: f.write('\t'.join(str(x).replace('\t', ' ') for x in r) + '\n')
    return p


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    R1 = rows1(); R2 = rows2()
    sys.path.insert(0, os.path.join(P1, 'tools')); import smt1text as T
    cm = T.charmap()
    dict_ko = {}
    for loc, (i, jp, ko) in R1.items():
        if loc.startswith('T25:'):
            n = int(loc.split(':')[1]); ch = cm.get(n)
            if ch and n not in (11,): dict_ko[ch] = TOK.sub('', ko)
    inv = {}
    for c, ch in sorted(cm.items()): inv.setdefault(ch, c)
    R1x = {loc: (i, jp, re.sub(r'\{816\}(.)', lambda m: dict_ko.get(m.group(1), m.group(0)), ko)) for loc, (i, jp, ko) in R1.items()}   # 화면에 보이는 꼴(사전 낱말 펼침)
    S = collections.OrderedDict()
    for tag, R, proj in (('1편', R1, P1), ('2편', R2, P2)):
        RX = R1x if tag == '1편' else R
        ns = name_split(RX)
        write(proj, '이름갈림', ['원문', '줄', '표기별(줄 수: 위치…)'],
              [(k, n, ' · '.join(f'{v}({len(x)}: {",".join(x[:6])})' for v, x in sorted(d.items(), key=lambda y: -len(y[1])))) for k, n, d in ns])
        gs = gloss_in_sentence(RX); write(proj, '용어집', ['위치', '원문 낱말', '용어집', 'KO'], gs)
        sp = speakers(RX)
        spl = [(k, sum(len(x) for x in v.values()), ' · '.join(f'{a}({len(b)}: {",".join(b[:4])})' for a, b in sorted(v.items(), key=lambda y: -len(y[1])))) for k, v in sp.items()]
        write(proj, '화자', ['원문 이름표', '줄', '표기별'], spl)
        js = josa(R, dict_ko if tag == '1편' else None); write(proj, '조사', ['위치', '내용', 'KO'], js)
        lo = leftover(R); write(proj, '남은원문', ['위치', '남은 글자', 'KO'], lo)
        tn = tone(RX); write(proj, '말투', ['화자', '존댓말', '반말', '반말 예'], [(k, a, b, ','.join(c)) for k, (a, b, c) in sorted(tn.items(), key=lambda x: -sum(x[1][:2]))])
        S[tag] = {'줄': len(R), '이름갈림': len(ns), '용어집': len(gs), '화자갈림': len(spl), '조사': len(js), '남은원문': len(lo), '말투섞임': len(tn)}
    w9 = t9b_width(R1); write(P1, '폭_설명문', ['위치', '창', '문제', '줄(|=줄바꿈)', 'KO'], w9)
    tw = table_width1(R1); write(P1, '폭_표', ['위치', '폭', '줄', 'KO'], tw)
    S['1편'].update({'설명문 폭': len(w9), '표 폭': len(tw)})
    r2 = [l.split('\t') for l in open(os.path.join(P2, 'work', 'review', 'report.tsv'), encoding='utf-8').read().splitlines()[1:]]
    S['2편']['review.py 폭'] = len(r2)
    # 교차
    m1 = name_map(R1); m2 = name_map(R2); cx = []
    for k in sorted(set(m1) & set(m2)):
        a = m1[k].most_common(1)[0][0]; b = m2[k].most_common(1)[0][0]
        if a.replace(' ', '') != b.replace(' ', ''): cx.append((k, a, b, 'O' if k in GL.table() else ''))
    write(P2, '교차_1편2편', ['원문', '1편', '2편', '용어집에 있음'], cx); S['교차'] = len(cx)
    for k, v in S.items(): print(k, v)


if __name__ == '__main__':
    main()
