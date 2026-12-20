# -*- coding: utf-8 -*-
r"""글 추출(12-21) → data/ja_strings.tsv (id · 원문 · 위치들)
  · STR2 MTXT 두 묶음: 'MTXT' u32 개수, (u32 번호, u32 위치)×개수, 문장 구역(NUL 끝, 위치 = 구역 시작 기준)
    id = M<묶음 순번>_<번호 16진> · 같은 글은 «첫 id» 한 줄로(같은 글 칸 목록은 위치 열)
  · 1ST_READ 화면 문구: 0xCA3C8~0xCE8B8 의 NUL 끝 Shift-JIS 문자열(일본어 든 것, 잡음 제외) id = E_<파일 위치 16진>
  TSV 표기: 원문 그대로(@n·@e·%d 등 유지), 탭·줄바꿈 없음
"""
import os, re, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
DISC = os.path.join(ROOT, 'work', 'disc')


def mtxt_blocks(d):
    out = []
    for m in re.finditer(b'MTXT', d):
        p = m.start(); n = struct.unpack_from('<I', d, p + 4)[0]
        if not 0 < n < 20000: continue
        ds = p + 8 + 8 * n; ents = [struct.unpack_from('<II', d, p + 8 + 8 * i) for i in range(n)]
        strs = []
        for idn, o in ents:
            e = d.find(b'\0', ds + o); strs.append((idn, o, d[ds + o:e]))
        end = max(ds + o + len(s) + 1 for _, o, s in strs)
        out.append(dict(pos=p, n=n, data=ds, end=end, ents=strs))
    return out


EXE_LO, EXE_HI = 0xCA3C8, 0xCE8B8
EXE_FORCE = {0xCC7C8}                                     # 앞이 포인터 표라 «NUL 뒤» 조건에 걸리는 진짜 문구(« 取得ライセンス», 12-21 실기 «캠得»)
EXE_SHORT = {0xCA3C8, 0xCC730, 0xCCBB4, 0xCD05C}          # 한자만 두 글자인 진짜 문구(車名·現在) — 거름에서 빠지는 것
EXE_SKIP = {0xCDE93, 0xCDEC5, 0xCDED5, 0xCDEE5, 0xCDF63, 0xCE093, 0xCE216, 0xCE293,   # 표 잡음
            0xCE828, 0xCE838, 0xCE858}                                              # 비주얼 메모리 파일 이름(BIOS 가 찍음 — 그대로)
JP = re.compile(r'[\u3040-\u30ff\u4e00-\u9fff\uff66-\uff9f]')


def exe_strings(d):
    out = []
    for m in re.finditer(rb'(?:[\x81-\x9f\xe0-\xea][\x40-\xfc]|[\x20-\x7e\xa1-\xdf])+\x00', d[EXE_LO:EXE_HI]):
        a = EXE_LO + m.start(); s = m.group()[:-1]
        if a > EXE_LO and d[a - 1] != 0 and a not in EXE_FORCE: continue                         # 문자열 중간부터 잡힌 것
        try: t = s.decode('cp932')
        except UnicodeDecodeError: continue
        if not JP.search(t) or a in EXE_SKIP: continue
        if len(t) <= 2 and not re.search(r'[\u3040-\u30ff]', t) and a not in EXE_SHORT: continue  # 한두 글자 한자 = 표 잡음
        out.append((a, s))
    return out


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    d = open(os.path.join(DISC, 'STR2.BIN'), 'rb').read()
    rows = []; seen = {}
    for bi, b in enumerate(mtxt_blocks(d)):
        for idn, o, s in b['ents']:
            key = s; rid = 'M%d_%08X' % (bi, idn)
            if key in seen: seen[key][2].append(rid); continue
            seen[key] = [rid, s, [rid]]; rows.append(seen[key])
    ex = open(os.path.join(DISC, '1ST_READ.BIN'), 'rb').read()
    for a, s in exe_strings(ex):
        rid = 'E_%05X' % a
        if s in seen: seen[s][2].append(rid); continue
        seen[s] = [rid, s, [rid]]; rows.append(seen[s])
    with open(os.path.join(ROOT, 'data', 'ja_strings.tsv'), 'w', encoding='utf-8') as f:
        f.write('id\t원문\t같은글\n')
        for rid, s, ids in rows:
            f.write('%s\t%s\t%s\n' % (rid, s.decode('cp932'), ','.join(ids[1:])))
    nb = sum(len(s) for _, s, _ in rows)
    print('고유 문장', len(rows), '· 원문 바이트', nb, '· MTXT 고유', sum(1 for r in rows if r[0][0] == 'M'), '· 실행 파일', sum(1 for r in rows if r[0][0] == 'E'))


if __name__ == '__main__':
    main()
