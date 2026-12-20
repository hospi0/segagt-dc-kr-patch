# -*- coding: utf-8 -*-
r"""배포 묶음(12-21) — dist/SegaGT_HS_KR_<버전>/ : 트랙 15 xdelta + xdelta.exe + readme.txt(CP949) + 한글패치_적용.bat(CP949) + zip
  검증: D: 원본 트랙 15 → xdelta 적용 → md5 = 빌드 트랙 md5(readme 패치md5) · F: 설치본과도 대조
  python tools/make_dist.py"""
import hashlib, os, shutil, subprocess, sys, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VER = 'v0.9'; NAME = 'SegaGT_HS_KR_' + VER
XDELTA = r'C:\claude\utils\xdelta.exe'
GAME = 'Sega GT - Homologation Special (Japan)'
TRK = GAME + ' (Track 15).bin'
ORIG = os.path.join(r'D:\hospi\My Documents\한글패치\dc\dc', GAME, TRK)
BUILT = os.path.join(ROOT, 'work', 'build', TRK)
INST = os.path.join(r'F:\hospi\roms\dc roms', GAME, TRK)


def md5(p):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest().upper()


README = """15개의 트랙으로 이루어진 {game} 의 트랙 15번에 패치하시면 됩니다.

원본md5 : {o}
패치md5 : {d}

입니다.


세가 GT 호몰로게이션 스페셜 (드림캐스트 일본판) 한글 패치 {ver}
============================================================

[ 적용 방법 ]

동봉한 xdelta.exe(xdelta3) 로 원본 트랙 15에 적용합니다. 원본이 다르면 xdelta 가 적용을 거부합니다.

  xdelta.exe -d -s "{trk}" "{name}.xdelta" "결과 파일"

(Delta Patcher 같은 xdelta3 GUI 도구로 적용해도 됩니다.)
또는 원본 트랙 15 파일을 이 폴더에 두고 '한글패치_적용.bat' 을 실행하세요.
만든 결과 파일을 원본 트랙 15 이름으로 바꿔 넣고, 나머지 트랙과 cue/gdi 는 그대로 쓰세요.


[ 바뀌는 것 ]
  - 메뉴 설명 창 글 전체(차고·튜닝 부품·세팅·레이스·라이선스·코스 설명·메이커 소개·차 해설·메모리 카드 등)
  - 확인·안내 메시지(구입·매각·참가 규정·세이브/로드·트레이드 등), 옵션 설명
  - 한글 글꼴(나눔고딕, 원래 글꼴 장의 한자 칸에 그려 넣음)

[ 알려진 점 ]
  - 메뉴 제목(MY GARAGE·LICENSE·RACE 등)과 영어 그림 글자는 원본 그대로입니다. 차 이름의 영문 모델명·형식명은 그대로 둡니다.
  - 비주얼 메모리에 저장되는 파일 이름은 원본 그대로입니다.
"""

BAT = r"""@echo off
chcp 949 >nul
cd /d "%~dp0"
set SRC={trk}
if not exist "%SRC%" (
  echo 원본 "%SRC%" 를 이 폴더에 넣고 다시 실행하세요.
  pause
  exit /b 1
)
echo 한글 패치를 적용합니다...
xdelta.exe -d -f -s "%SRC%" "{name}.xdelta" "%SRC%.kr"
if errorlevel 1 (
  echo 적용에 실패했습니다. 원본 파일이 맞는지 확인하세요.
  pause
  exit /b 1
)
echo 완료: "%SRC%.kr" 를 원본 트랙 15 이름으로 바꿔 쓰세요.
pause
"""


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    d = os.path.join(ROOT, 'dist', NAME)
    if os.path.isdir(d): shutil.rmtree(d)
    os.makedirs(d)
    pp = os.path.join(d, NAME + '.xdelta')
    subprocess.run([XDELTA, '-e', '-9', '-B', '1073741824', '-f', '-s', ORIG, BUILT, pp], check=True)
    chk = os.path.join(d, '_check.bin'); subprocess.run([XDELTA, '-d', '-f', '-s', ORIG, pp, chk], check=True)
    o, want, got = md5(ORIG), md5(BUILT), md5(chk); os.remove(chk)
    assert got == want, ('패치 적용 결과가 빌드와 다름', got, want)
    inst = md5(INST) if os.path.exists(INST) else None
    print('원본md5 %s → 패치md5 %s · xdelta %d B · 되짚기 일치 · F: %s' % (o, want, os.path.getsize(pp), '일치' if inst == want else '다름 %s' % inst))
    shutil.copy2(XDELTA, os.path.join(d, 'xdelta.exe'))
    open(os.path.join(d, 'readme.txt'), 'wb').write(README.format(game=GAME, trk=TRK, o=o, d=want, ver=VER, name=NAME).replace('\n', '\r\n').encode('cp949'))
    open(os.path.join(d, '한글패치_적용.bat'), 'wb').write(BAT.format(trk=TRK, name=NAME).replace('\n', '\r\n').encode('cp949'))
    z = os.path.join(ROOT, 'dist', NAME + '.zip')
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED) as zf:
        for f in sorted(os.listdir(d)): zf.write(os.path.join(d, f), NAME + '/' + f)
    print('zip %s %d B · md5 %s' % (os.path.basename(z), os.path.getsize(z), md5(z)))


if __name__ == '__main__':
    main()
