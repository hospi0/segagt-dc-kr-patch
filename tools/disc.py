# -*- coding: utf-8 -*-
r"""Sega GT Homologation Special (DC JP) — GD-ROM 고밀도 영역(트랙 03~15 파일을 이어 붙인 것) ISO9660 읽기 (12-20)
  · 고밀도 영역 = LBA 45000 부터 트랙 03, 04~14(오디오, 파일에 앞 틈 포함), 15(데이터, 앞 틈 225섹터 포함)를 차례로 이음
  · 원본은 읽기만(F:\hospi\roms\dc roms\…, 원본 보관 D:\hospi\My Documents\한글패치\dc\…)
  python tools/disc.py list | extract <이름…> (→ work/disc/)"""
import os, struct, sys
SRC = r'F:\hospi\roms\dc roms\Sega GT - Homologation Special (Japan)'
NAME = 'Sega GT - Homologation Special (Japan) (Track %02d).bin'
HD = 45000
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Disc:
    def __init__(self, src=SRC):
        self.parts = []; lba = HD
        for t in range(3, 16):
            p = os.path.join(src, NAME % t); n = os.path.getsize(p) // 2352
            self.parts.append((lba, n, p, t)); lba += n
        self.fh = {}

    def sector(self, lba):
        for s, n, p, t in self.parts:
            if s <= lba < s + n:
                f = self.fh.setdefault(p, open(p, 'rb')); f.seek((lba - s) * 2352 + 16); return f.read(2048)
        raise IndexError(lba)

    def read(self, lba, size):
        out = bytearray()
        while len(out) < size: out += self.sector(lba); lba += 1
        return bytes(out[:size])

    def walk(self, lba=None, size=None, base=''):
        if lba is None:
            pvd = self.sector(HD + 16); assert pvd[1:6] == b'CD001', pvd[:8]
            r = pvd[156:190]; lba, size = struct.unpack_from('<I', r, 2)[0], struct.unpack_from('<I', r, 10)[0]
        d = self.read(lba, size); p = 0
        while p < len(d):
            n = d[p]
            if n == 0: p = (p // 2048 + 1) * 2048; continue
            l, s, fl, nl = struct.unpack_from('<I', d, p + 2)[0], struct.unpack_from('<I', d, p + 10)[0], d[p + 25], d[p + 32]
            nm = d[p + 33:p + 33 + nl]
            if nm not in (b'\0', b'\1'):
                name = base + nm.decode('ascii').split(';')[0]
                if fl & 2: yield from self.walk(l, s, name + '/')
                else: yield name, l, s
            p += n


if __name__ == '__main__':
    D = Disc()
    if sys.argv[1] == 'list':
        for n, l, s in D.walk(): print('%7d %10d %s' % (l, s, n))
    elif sys.argv[1] == 'extract':
        out = os.path.join(ROOT, 'work', 'disc'); os.makedirs(out, exist_ok=True)
        want = set(sys.argv[2:])
        for n, l, s in D.walk():
            if not want or n in want:
                os.makedirs(os.path.dirname(os.path.join(out, n)) or out, exist_ok=True)
                open(os.path.join(out, n), 'wb').write(D.read(l, s))
