# -*- coding: utf-8 -*-
r"""세가 GT HS 한글 빌드(12-21)
  입력: D: 원본 트랙 15(읽기만) · work/disc/STR2.BIN·1ST_READ.BIN(같은 원본에서 뽑은 것) · data/ja_strings.tsv · data/ko.tsv
  ① 글 다듬기: 부호 뒤 공백 삭제(전 프로젝트 규칙) · «·» → 반각 «･»(0xA5) · «…» → «...» · 엔진 이름 줄 «이름|1/2» 은 원문 열에 맞춰 공백
  ② 줄바꿈: 문장마다 원문 가장 긴 줄 폭(전각 1, 반각 0.5)을 상자 폭으로 보고 낱말 단위로 꺾음(설명 묶음은 최소 15)
  ③ 한글 음절 → 칸(kfont.slots: 한자 950 → 가나) · 그 칸 원래 Shift-JIS 코드로 씀
  ④ STR2 MTXT 두 묶음 다시 씀(같은 글은 한 번만) · 글꼴 장 다시 VQ · 1ST_READ 화면 문구 제자리(원래 자리 안)
  ⑤ 트랙 15 사본에서 바뀐 섹터만 다시 쓰고 EDC/ECC 고침 → work/build/
  python tools/build.py [--install]"""
import os, re, sys, struct, shutil, hashlib, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import kfont, extract, cdsector
SRC_DIR = r'D:\hospi\My Documents\한글패치\dc\dc\Sega GT - Homologation Special (Japan)'
INST_DIR = r'F:\hospi\roms\dc roms\Sega GT - Homologation Special (Japan)'
T15 = 'Sega GT - Homologation Special (Japan) (Track 15).bin'
T15_LBA = 394405
FILES = {'STR2.BIN': 534073, '1ST_READ.BIN': 548130}
OUT = os.path.join(ROOT, 'work', 'build')
PUNCT = '.,!?:;'


def width(s):
    """화면 폭(화소) — 전각·한글 17, 반각 공백 9, 그 밖 반각 11(12-21 실기 스샷: 한글 ≈17, 공백 ≈8~9, «SA»«1ST» ≈11)"""
    w = 0
    for ch in s:
        o = ord(ch)
        if o > 0xFF and not 0xFF61 <= o <= 0xFF9F: w += 17
        elif ch == ' ': w += 9
        else: w += 11
    return w


def squeeze(s):
    s = s.replace('…', '...').replace('·', '･')
    return re.sub(r'([%s]) +' % re.escape(PUNCT), r'\1', s)


def wrap_line(line, lim):
    """한 줄을 낱말 단위로 lim 폭 안에 꺾음(들여쓰기 «　»는 첫 줄만)"""
    if width(line) <= lim: return [line]
    out = []; cur = ''
    for tok in re.findall(r'\S+\s*', line) if not line.startswith('　') else ['　'] + re.findall(r'\S+\s*', line[1:]):
        if cur and width((cur + tok).rstrip()) > lim:
            out.append(cur.rstrip()); cur = ''
            while width(tok.rstrip()) > lim:                          # 낱말 하나가 상자보다 길면 글자로 자름
                k = 1
                while width(tok[:k + 1]) <= lim: k += 1
                out.append(tok[:k]); tok = tok[k:]
        cur += tok
    if cur.strip(): out.append(cur.rstrip())
    return out


def layout(ko, ja, floor):
    jl = ja.replace('@e', '').split('@n')
    lim = max(width(l) for l in jl)
    if floor: lim = min(lim, floor)                                    # floor 자리 = 상자 최대 폭(화소)
    body = ko[:-2] if ko.endswith('@e') else ko; end = '@e' if ko.endswith('@e') else ''
    lines = []
    for ln in body.split('@n'):
        if '|' in ln:                                                  # 엔진 이름 줄: 원문 열 맞춤
            a, b = ln.split('|', 1); col = re.match(r'(.*?\S)(\s+)\d/\d', jl[0])
            pad = int(round((width(col.group(1)) + width(col.group(2)) - width(a)) * 2)) if col else 1
            ln = a + ' ' * max(1, pad) + b
        lines += wrap_line(ln, lim)
    return '@n'.join(lines) + end, lim, len(jl), len(lines)


def load_tsv(p, k=1):
    d = {}
    for l in open(p, encoding='utf-8'):
        r = l.rstrip('\n').split('\t')
        if len(r) > k: d[r[0]] = r[k]
    return d


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    install = '--install' in sys.argv
    ja_rows = [l.rstrip('\n').split('\t') for l in list(open(os.path.join(ROOT, 'data', 'ja_strings.tsv'), encoding='utf-8'))[1:]]
    ko = load_tsv(os.path.join(ROOT, 'data', 'ko.tsv'))
    kx = load_tsv(os.path.join(ROOT, 'data', 'ko_exe.tsv'))          # 실행 파일 자리가 좁은 문구의 짧은 번역(이 id 에만)
    # 같은 글 id → 대표 id
    rep = {}
    ja = {}
    for rid, src, same in ja_rows:
        ja[rid] = src; rep[rid] = rid
        for x in filter(None, same.split(',')): rep[x] = rid; ja[x] = src
    # ① ② 다듬고 꺾기
    text = {}; warn = []
    for rid in ja:
        r = rep[rid]
        src_ko = kx.get(rid) or ko.get(r)
        if not src_ko: continue
        floor = 244 if r.startswith('M0') else 0                       # 12-21 실측: 설명 창 글 시작 x≈380, 창 끝 ≈626 → 쓸 폭 246화소(한글 14.5칸), 원문 최대 줄과 이것 중 작은 쪽
        if rid.startswith('E_') and '@n' not in ja[rid]:              # 한 줄 문구(실행 파일)는 꺾지 않음 — 원문에 줄바꿈 없음
            t = squeeze(src_ko); text[rid] = t; continue
        t, lim, n0, n1 = layout(squeeze(src_ko), ja[rid], floor)
        text[rid] = t
        if n1 > n0 + 2 and not r.startswith('E'): warn.append((rid, n0, n1))
    # ②-2 차 이름 목록(STR2 0x1036000, 반각 가타카나 230개) — data/carname_ko.tsv 낱말 사전으로 한글(12-21 실기 «ｶﾌﾟﾁｰﾉ»)
    CAR = 0x1036000; CAR_END = 0x1037000
    s2o = open(os.path.join(ROOT, 'work', 'disc', 'STR2.BIN'), 'rb').read()
    ncar = struct.unpack_from('<I', s2o, CAR)[0]; coff = struct.unpack_from('<%dI' % ncar, s2o, CAR + 4)
    cdict = sorted(load_tsv(os.path.join(ROOT, 'data', 'carname_ko.tsv')).items(), key=lambda x: -len(x[0]))
    cars = []
    for o in coff:
        t = s2o[CAR + o:s2o.index(b'@e', CAR + o)].decode('cp932')
        for k, v in cdict: t = t.replace(k, v)
        assert not re.search('[\uff66-\uff9f]', t.replace('･', '')), ('사전에 없는 가타카나', t)
        cars.append(t)
    text['_cars'] = '@n'.join(cars)                                    # 음절 셈용
    # ③ 음절 → 칸
    cnt = collections.Counter(ch for t in set(text.values()) for ch in t if '\uac00' <= ch <= '\ud7a3')
    S = kfont.slots()
    sy = sorted(cnt, key=lambda c: (-cnt[c], c))                      # 빈도 순, 같으면 글자 순(빌드마다 같은 결과)
    assert len(sy) <= len(S), ('한글 음절이 칸보다 많음', len(sy), len(S))
    cmap = {ch: S[i] for i, ch in enumerate(sy)}                    # ch → (표 자리, 코드, 장, 칸)
    T = {c: x for x in kfont.table() for c in [x[1]]}

    def enc(t):
        b = bytearray()
        for ch in t:
            if ch in cmap: c = cmap[ch][1]; b += bytes([c >> 8, c & 0xFF])
            elif ch == '･': b.append(0xA5)
            elif ord(ch) < 0x80: b.append(ord(ch))
            else:
                c = int.from_bytes(ch.encode('cp932'), 'big')
                assert c in T or ch in '　', ('글꼴에 없는 글자', ch, hex(c))
                b += ch.encode('cp932')
        return bytes(b)
    # ④-1 STR2 MTXT
    str2 = bytearray(open(os.path.join(ROOT, 'work', 'disc', 'STR2.BIN'), 'rb').read())
    lim_end = {0xFF8000: 0x1030000, 0x1030000: 0x1033800}
    for bi, b in enumerate(extract.mtxt_blocks(bytes(str2))):
        p = b['pos']; ds = b['data']; pool = bytearray(); seen = {}; ents = []
        for idn, o, s in b['ents']:
            rid = 'M%d_%08X' % (bi, idn)
            data = enc(text[rid]) if rid in text else s
            if data not in seen: seen[data] = len(pool); pool += data + b'\0'
            ents.append((idn, seen[data]))
        end = lim_end[p]; need = ds + len(pool)
        print('MTXT %d: 문장 %d · 글 %d B · 자리 %d B · 여유 %d B' % (bi, len(ents), len(pool), end - ds, end - need))
        assert need <= end, ('MTXT 넘침', bi, need - end)
        for i, (idn, o) in enumerate(ents): struct.pack_into('<II', str2, p + 8 + 8 * i, idn, o)
        str2[ds:end] = pool + bytes(end - need)
    # ④-1b 차 이름 목록 다시 씀(같은 이름 한 번만)
    pool = bytearray(); seen = {}; offs = []
    hdr = 4 + 4 * ncar
    for t in cars:
        data = enc(t) + b'@e'
        if data not in seen: seen[data] = hdr + len(pool); pool += data + b'\0'
        offs.append(seen[data])
    need = CAR + hdr + len(pool)
    print('차 이름: %d개 · 글 %d B · 여유 %d B' % (ncar, len(pool), CAR_END - need))
    assert need <= CAR_END, ('차 이름 넘침', need - CAR_END)
    struct.pack_into('<I%dI' % ncar, str2, CAR, ncar, *offs)
    str2[CAR + hdr:CAR_END] = pool + bytes(CAR_END - need)
    # ④-2 글꼴 장
    assign = {(x[2], x[3]): ch for ch, x in cmap.items()}
    for pg, buf in kfont.build_pages(assign, bytes(str2)).items():
        o = kfont.PAGE0 + pg * kfont.PSTEP + 16; str2[o:o + 0x4800] = buf
    # ④-3 1ST_READ 제자리
    exe = bytearray(open(os.path.join(ROOT, 'work', 'disc', '1ST_READ.BIN'), 'rb').read())
    over = []
    for rid, t in text.items():
        if not rid.startswith('E_'): continue
        a = int(rid[2:], 16); s0 = exe[a:exe.index(b'\0', a)]
        k = a + len(s0)
        while k < len(exe) and exe[k] == 0: k += 1
        room = k - a - 1; data = enc(t)
        if len(data) > room: over.append((rid, len(data), room, t)); continue
        exe[a:a + room + 1] = data + bytes(room + 1 - len(data))
    for x in over: print('  ✗ 실행 파일 자리 넘침', x)
    assert not over
    print('한글 음절 %d / 칸 %d · 문장 %d · 줄 많이 늘어난 문장 %d' % (len(sy), len(S), len(text), len(warn)))
    for w in warn[:12]: print('   줄 늘어남', w)
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, 'STR2.BIN'), 'wb').write(str2); open(os.path.join(OUT, '1ST_READ.BIN'), 'wb').write(exe)
    open(os.path.join(ROOT, 'data', 'char_map.tsv'), 'w', encoding='utf-8').write(''.join('%s\t%04X\t%d\t%d\n' % (ch, x[1], x[2], x[3]) for ch, x in cmap.items()))
    # ⑤ 트랙 15
    src = os.path.join(SRC_DIR, T15); dst = os.path.join(OUT, T15)
    shutil.copyfile(src, dst)
    nsec = 0
    with open(dst, 'r+b') as f:
        for name, lba in FILES.items():
            new = open(os.path.join(OUT, name), 'rb').read(); old = open(os.path.join(ROOT, 'work', 'disc', name), 'rb').read()
            assert len(new) == len(old)
            for k in range(0, len(new), 2048):
                if new[k:k + 2048] == old[k:k + 2048]: continue
                sec = lba - T15_LBA + k // 2048; f.seek(sec * 2352); raw = bytearray(f.read(2352))
                assert raw[16:16 + 2048] == old[k:k + 2048].ljust(2048, b'\0')[:2048] or len(old) - k < 2048, (name, k)
                chunk = new[k:k + 2048]; raw[16:16 + len(chunk)] = chunk
                cdsector.fix_sector(raw); f.seek(sec * 2352); f.write(raw); nsec += 1
    h = hashlib.md5(open(dst, 'rb').read()).hexdigest()
    print('트랙 15: 바뀐 섹터 %d · md5 %s' % (nsec, h))
    if install:
        shutil.copyfile(dst, os.path.join(INST_DIR, T15)); print('F: 설치 →', os.path.join(INST_DIR, T15))


if __name__ == '__main__':
    main()
