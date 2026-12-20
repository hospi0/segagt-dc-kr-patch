# -*- coding: utf-8 -*-
r"""한글 글꼴(12-21) — STR2 VQ 글꼴 장(256×256 ARGB1555, 칸 17×19, 15칸×13줄)에 한글을 그려 다시 VQ 압축
  · 칸 표(1ST_READ 0xC7304~0xC986C, 8바이트 [코드 u16][0][칸 u16][0 u8][장 u8]) 중 «한자 칸(장 3~7)» → 모자라면 «장 2 가나 칸»
  · 한글 음절 → 칸 하나(그 칸의 원래 코드를 번역 글에 씀 = 엔진 수정 없음)
  · 화소: 배경 0x18C6(투명), 글자 = 투명 비트 1 + 회색 8~21(원본 글자와 같은 범위) · 나눔고딕 4배 그려 평균(AA)
"""
import os, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
EXE = os.path.join(ROOT, 'work', 'disc', '1ST_READ.BIN')
STR2 = os.path.join(ROOT, 'work', 'disc', 'STR2.BIN')
TAB_LO, TAB_KANJI, TAB_HI = 0xC7304, 0xC7AB4, 0xC9864
PAGE0, PSTEP = 0x34, 0x4820
CW, CH, COLS, ROWS = 17, 19, 15, 13
BG = 0x18C6
GMIN, GMAX = 8, 21
FONT = r'C:\claude\utils\font\nanum-gothic\NanumGothic.ttf'
SS = 4


def table():
    """[(표 자리, 코드, 장, 칸, 폭, 여백)] — 8바이트 [코드 u16][0 u16][칸 u8][폭 u8][왼쪽 여백 u8][장 u8](폭 0 = 전각 17)"""
    ex = open(EXE, 'rb').read(); out = []
    for o in range(TAB_LO, TAB_HI, 8):
        c, z, cell, w, lx, pg = struct.unpack_from('<HHBBBB', ex, o)
        assert z == 0 and pg < 8, hex(o)
        out.append((o, c, pg, cell, w, lx))
    return out


def slots():
    """한글에 쓸 칸 순서: 한자 칸(장 3~7) 전부 → 장 2 의 히라가나·가타카나 칸(가나는 번역에 안 씀)"""
    T = [x[:4] for x in table()]; k = [x for x in T if x[2] >= 3]
    kana = []
    for o, c, pg, cell in T:
        if pg != 2 or cell >= COLS * ROWS or c < 0x8100: continue
        ch = bytes([c >> 8, c & 0xFF]).decode('cp932')
        if '\u3041' <= ch <= '\u30f6': kana.append((o, c, pg, cell))
    return k + kana


def glyph(ch, size=17, dy=0):
    """한 칸(19×17) u16 — 나눔고딕 SS배 그려 평균"""
    f = ImageFont.truetype(FONT, size * SS)
    im = Image.new('L', (CW * SS, CH * SS), 0); dr = ImageDraw.Draw(im)
    l, t, r, b = dr.textbbox((0, 0), ch, font=f)
    x = (CW * SS - (r - l)) // 2 - l; y = (CH * SS - (b - t)) // 2 - t - SS + dy * SS
    dr.text((x, y), ch, 255, font=f)
    a = np.asarray(im, np.float32).reshape(CH, SS, CW, SS).mean((1, 3)) / 255
    g = np.where(a < 0.10, 0, np.clip(np.round(GMIN + (GMAX - GMIN) * (a - 0.10) / 0.90), GMIN, GMAX)).astype(np.int32)
    return g                                     # 0 = 배경, 8~21 = 회색


def gray_to_u16(g):
    g = np.asarray(g, np.int32)
    return np.where(g == 0, BG, 0x8000 | (g << 10) | (g << 5) | g).astype(np.uint16)


def u16_to_gray(v):
    v = np.asarray(v, np.int32)
    return np.where((v & 0x8000) == 0, 0, v & 31)


# ── VQ ──
def _morton(n):
    idx = np.arange(n * n); x = np.zeros_like(idx); y = np.zeros_like(idx)
    for b in range(int(np.log2(n))):
        y |= ((idx >> (2 * b)) & 1) << b; x |= ((idx >> (2 * b + 1)) & 1) << b
    return x, y


MX, MY = _morton(128)


def vq_decode(buf):
    cb = np.frombuffer(buf[:2048], '<u2').reshape(256, 4); blk = cb[np.frombuffer(buf[2048:2048 + 16384], 'u1')]
    img = np.zeros((256, 256), np.uint16)
    img[2 * MY, 2 * MX] = blk[:, 0]; img[2 * MY + 1, 2 * MX] = blk[:, 1]; img[2 * MY, 2 * MX + 1] = blk[:, 2]; img[2 * MY + 1, 2 * MX + 1] = blk[:, 3]
    return img


def vq_encode(img):
    """256×256 u16 → 코드북 2048 B + 색인 16384 B. 2×2 묶음이 256 종 이하면 그대로, 넘으면 회색값 k-평균(배경은 배경끼리)"""
    blk = np.stack([img[2 * MY, 2 * MX], img[2 * MY + 1, 2 * MX], img[2 * MY, 2 * MX + 1], img[2 * MY + 1, 2 * MX + 1]], 1)
    uniq, inv, cnt = np.unique(blk, axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    if len(uniq) <= 256:
        cb = np.zeros((256, 4), np.uint16); cb[:len(uniq)] = uniq; cb[len(uniq):] = BG
        return cb.astype('<u2').tobytes() + inv.astype(np.uint8).tobytes()
    G = u16_to_gray(uniq).astype(np.float32)                       # (U,4)
    # 시작 = 많이 쓰인 256 종
    order = np.argsort(-cnt); C = G[order[:256]].copy()
    w = cnt.astype(np.float32)
    for _ in range(25):
        dist = ((G[:, None, :] - C[None]) ** 2).sum(2); a = dist.argmin(1)
        for k in range(256):
            m = a == k
            if m.any(): C[k] = (G[m] * w[m, None]).sum(0) / w[m].sum()
    dist = ((G[:, None, :] - C[None]) ** 2).sum(2); a = dist.argmin(1)
    Cq = np.where(C < 4, 0, np.clip(np.round(C), GMIN, GMAX)).astype(np.int32)
    cb = gray_to_u16(Cq)
    return cb.astype('<u2').tobytes() + a[inv].astype(np.uint8).tobytes()


def build_pages(assign, str2):
    """assign: {(장, 칸): 한글} → {장: 새 VQ 0x4800 B}. 안 쓴 칸은 원래 그림 그대로"""
    out = {}
    for pg in sorted({p for p, _ in assign}):
        o = PAGE0 + pg * PSTEP; assert str2[o:o + 4] == b'PVRT'
        img = vq_decode(str2[o + 16:o + 16 + 0x4800]).copy()
        for (p, cell), ch in assign.items():
            if p != pg: continue
            r, c = divmod(cell, COLS)
            img[r * CH:(r + 1) * CH, c * CW:(c + 1) * CW] = gray_to_u16(glyph(ch))
        out[pg] = vq_encode(img)
    return out
