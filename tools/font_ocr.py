# -*- coding: utf-8 -*-
r"""글꼴 장 칸 판독(12-21) — STR2 VQ 글꼴 8장의 각 칸(17×19)이 어떤 글자인지 일본어 고딕 글꼴과 맞대어 정함.
  엔진의 «코드 → 칸» 계산을 몰라도, 칸 그림만 한글로 바꾸고 번역 글에는 그 칸 원래 글자의 Shift-JIS 코드를 쓰면 된다.
  python tools/font_ocr.py → data/font_cells.tsv(장·줄·칸·글자·점수·2등 차) + work/font/ocr_check_<장>.png
"""
import os, sys, struct, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
STR2 = os.path.join(ROOT, 'work', 'disc', 'STR2.BIN')
PAGE0, PSTEP, NPAGE = 0x34, 0x4820, 8
CW, CH, COLS, ROWS = 17, 19, 15, 13


def morton(n):
    idx = np.arange(n * n); x = np.zeros_like(idx); y = np.zeros_like(idx)
    for b in range(int(np.log2(n))):
        y |= ((idx >> (2 * b)) & 1) << b; x |= ((idx >> (2 * b + 1)) & 1) << b
    return x, y


X, Y = morton(128)


def vq_decode(buf):
    """VQ(코드북 256×2×2 ARGB1555 + 트위들 색인 128×128) → 256×256 u16"""
    cb = np.frombuffer(buf[:2048], '<u2').reshape(256, 4); blk = cb[np.frombuffer(buf[2048:2048 + 16384], 'u1')]
    img = np.zeros((256, 256), np.uint16)
    img[2 * Y, 2 * X] = blk[:, 0]; img[2 * Y + 1, 2 * X] = blk[:, 1]; img[2 * Y, 2 * X + 1] = blk[:, 2]; img[2 * Y + 1, 2 * X + 1] = blk[:, 3]
    return img


def pages():
    d = open(STR2, 'rb').read(); out = []
    for k in range(NPAGE):
        o = PAGE0 + k * PSTEP; assert d[o:o + 4] == b'PVRT', hex(o)
        img = vq_decode(d[o + 16:o + 16 + 0x4800])
        out.append(((((img >> 10) & 31) + ((img >> 5) & 31) + (img & 31)) / 93.0).astype(np.float32))
    return out


def cells(pg):
    return [(r, c, pg[r * CH:(r + 1) * CH, c * CW:(c + 1) * CW]) for r in range(ROWS) for c in range(COLS)]


def candidates(kind):
    """kind: kanji(JIS 1·2 수준) / kana / ascii"""
    out = []
    for hi in range(0x81, 0xF0):
        if 0xA0 <= hi < 0xE0: continue
        for lo in list(range(0x40, 0x7F)) + list(range(0x80, 0xFD)):
            try: ch = bytes([hi, lo]).decode('cp932')
            except UnicodeDecodeError: continue
            if kind == 'kanji' and not ('\u4e00' <= ch <= '\u9fff'): continue
            if kind == 'kana' and not ('\u3000' <= ch <= '\u30ff' or '\uff00' <= ch <= '\uffef' or '\u2000' <= ch <= '\u27ff'): continue
            out.append(ch)
    return out


def render(ch, font, off):
    im = Image.new('L', (CW, CH), 0); dr = ImageDraw.Draw(im); dr.text(off, ch, 255, font=font)
    return np.asarray(im, np.float32) / 255.0


def norm(a):
    a = a - a.mean(); n = np.sqrt((a * a).sum()); return a / n if n > 0 else a


def feat(a, thr):
    """잉크 범위로 잘라 20×20 으로 맞추고 흐림 → 정규화 벡터(글꼴마다 다른 위치·크기 차이를 지움)"""
    from PIL import ImageFilter
    m = a > thr
    if not m.any(): return None
    ys, xs = np.where(m); a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    a = (a - a.min()) / (a.max() - a.min() + 1e-6)
    im = Image.fromarray((a * 255).astype(np.uint8)).resize((20, 20), Image.BILINEAR).filter(ImageFilter.GaussianBlur(1.2))
    return norm(np.asarray(im, np.float32)).ravel()


def tmpl(ch, f):
    im = Image.new('L', (40, 40), 0); ImageDraw.Draw(im).text((4, 4), ch, 255, font=f)
    return feat(np.asarray(im, np.float32) / 255, 0.3)


FONTS = ('msgothic.ttc', 'BIZ-UDGothicR.ttc')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    P = pages(); kanji = candidates('kanji')
    TK = os.path.join(ROOT, 'work', 'text_kanji.txt')        # 게임 대사(@n·@e 든 문장)에 나오는 한자만 후보로(글꼴엔 쓰는 한자만 있음)
    if os.path.exists(TK): S = set(open(TK, encoding='utf-8').read()); kanji = [k for k in kanji if k in S]
    print('후보 한자', len(kanji))
    Ts = []
    for fn in FONTS:
        f = ImageFont.truetype('C:/Windows/Fonts/' + fn, 24)
        Ts.append(np.stack([tmpl(ch, f) for ch in kanji]))
    known = {(3, 0, 4): '排', (6, 5, 13): '気', (3, 6, 7): '量', (6, 5, 2): '車', (4, 2, 12): '種'}
    rows = []
    for p in range(3, NPAGE):
        for r, c, cell in cells(P[p]):
            if cell.max() - cell.min() < 0.2: rows.append((p, r, c, '', 0, 0)); continue
            v = feat(cell, cell.min() + 0.15); sc = sum(T @ v for T in Ts) / len(Ts); o = np.argsort(sc)[::-1]
            rows.append((p, r, c, kanji[o[0]], float(sc[o[0]]), float(sc[o[0]] - sc[o[1]])))
    for (p, r, c), ch in known.items():
        got = [x for x in rows if x[:3] == (p, r, c)][0][3]; print('검산', ch, got, '✓' if ch == got else '✗')
    os.makedirs(os.path.join(ROOT, 'data'), exist_ok=True)
    with open(os.path.join(ROOT, 'data', 'font_cells.tsv'), 'w', encoding='utf-8') as fo:
        fo.write('장\t줄\t칸\t글자\t점수\t2등차\n')
        for x in rows: fo.write('%d\t%d\t%d\t%s\t%.3f\t%.3f\n' % x)
    used = [x for x in rows if x[3]]; dup = {}
    for x in used: dup.setdefault(x[3], []).append(x[:3])
    print('한자 칸', len(used), '· 점수<0.8', sum(1 for x in used if x[4] < 0.8), '· 2등차<0.03', sum(1 for x in used if x[5] < 0.03), '· 겹침', sum(1 for v in dup.values() if len(v) > 1))


if __name__ == '__main__':
    main()
