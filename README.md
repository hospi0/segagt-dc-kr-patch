# 세가 GT 호몰로게이션 스페셜 (드림캐스트 일본판) 한글 패치

Sega GT - Homologation Special (Japan) 드림캐스트판의 한글 패치(v0.9)입니다. 배포 묶음(트랙 15 xdelta)은 릴리즈에 있습니다.

## 바뀌는 것

- 메뉴 설명 창 글 전체(STR2.BIN 의 MTXT 묶음 두 개) — 차고·튜닝·세팅·레이스·라이선스·코스·메이커·차 해설·메모리 카드 등
- 실행 파일(1ST_READ.BIN) 화면 문구 — 메모리 카드·옵션 설명·클래스 안내 등(원래 자리 안)
- 한글 글꼴: STR2 의 VQ 압축 글꼴 장(256×256, 칸 17×19)의 한자 칸에 나눔고딕 한글을 그려 다시 VQ 압축 · 번역 글에는 그 칸의 원래 Shift-JIS 코드를 씀(글자 코드 → 칸 표 1ST_READ 0xC7304~0xC986C 를 그대로 둠)

## 폴더

- `tools/` — 디스크 읽기(`disc.py`)·추출(`extract.py`)·번역 TSV(`write_tsv.py`)·글꼴(`kfont.py`)·빌드(`build.py`)·섹터 EDC/ECC(`cdsector.py`)·배포(`make_dist.py`)
- `docs/` — 조사·작업 기록

원본 게임 데이터(디스크 이미지·그림·대사 원문)는 들어 있지 않습니다.
