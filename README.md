# 진 여신전생 II (PS1 일본판 Rev 1) 한글 패치

- 원본: `Shin Megami Tensei II (Japan) (Rev 1).bin` (1트랙, MD5 5082E5B110F05D55440A44E01AA10CC9)
- 배포 파일은 릴리즈의 zip(xdelta + 적용 bat + readme)을 쓰세요.
- 빌드: `tools/review.py`(번역 검수·병합 → work/tr/ko_merged.tsv) → `tools/build.py --write`(허프만 트리·대사 묶음·이름 표·시스템 문장·글꼴·훅·그림 → 디스크) → `../smt1-kr-patch/tools/make_dist.py 2`(배포 묶음)
- 번역 표: `my files/번역/smt2_*.tsv`, 손 수정: `work/review/manual*.tsv`
- 1·2편 공용: 용어집 `tools/glossary.py`(data/glossary_ds_sh.tsv, data/names12.tsv), 문장부호 규칙 `tools/kpunct.py`
- 조사·결정 기록: `docs/00_초기조사.md`
