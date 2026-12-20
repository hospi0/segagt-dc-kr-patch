# -*- coding: utf-8 -*-
r"""번역용 TSV(12-21) — data/ja_strings.tsv 의 일본어 든 고유 문장 → my files/tsv/segagt_NNN.tsv (UTF-8, 머리줄 포함 18 KB 이하)
  열: id · 일본어 · 한국어(빈 칸) · 제어 코드: @n = 줄바꿈, @e = 끝(그대로 둘 것), %d·%s·%3d·@1·@2·@6 = 값 자리(그대로)
  빼는 것: 같은 글(첫 id 번역을 함께 씀) · 일본어 없는 줄(차 이름·영문 코스명 등)
  python tools/write_tsv.py"""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIMIT = 18 * 1024
JP = re.compile(r'[\u3040-\u30ff\u4e00-\u9fff\uff66-\uff9f]')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rows = [l.rstrip('\n').split('\t') for l in list(open(os.path.join(ROOT, 'data', 'ja_strings.tsv'), encoding='utf-8'))[1:]]
    rows = [r for r in rows if JP.search(r[1])]
    out = os.path.join(ROOT, 'my files', 'tsv'); os.makedirs(out, exist_ok=True)
    head = 'id\t일본어\t한국어\n'; files = []; cur = head
    for r in rows:
        line = '%s\t%s\t\n' % (r[0], r[1])
        if len((cur + line).encode('utf-8')) > LIMIT and cur != head: files.append(cur); cur = head
        cur += line
    if cur != head:
        if files and len((files[-1] + cur[len(head):]).encode('utf-8')) <= LIMIT: files[-1] += cur[len(head):]
        else: files.append(cur)
    for i, t in enumerate(files, 1):
        open(os.path.join(out, 'segagt_%03d.tsv' % i), 'w', encoding='utf-8', newline='\n').write(t)
    print('문장 %d · 파일 %d개 · 가장 큰 %d B' % (len(rows), len(files), max(len(t.encode('utf-8')) for t in files)))


if __name__ == '__main__':
    main()
