"""Writes Σύνταγμα/notes.json (default) or, with --part treaty, Annex D of the Treaty of Establishment (see
TREATY_DOC below): status notes and the official consolidation notes of the Constitution of the
Republic of Cyprus, and commits it (Kind: documentation).

Run from the repository root with standard-library Python 3.9 or later:

    python tools/constitution/append.py --src DIR            # write Σύνταγμα/notes.json
    python tools/constitution/append.py --src DIR --check    # compare the file in HEAD with the rebuilt one
    python tools/constitution/append.py --src DIR --commit   # write, add a line to Σύνταγμα/README.md, commit

Source. CyLaw's consolidated text of the Constitution (PAGE_URL, the Cyprus Bar Association's legal database).
The site answers scripts with a challenge page, so the page is read from the Internet Archive's capture
CAPTURE_URL, saved as DIR/syntagma-full.html (sha256 PAGE_SHA256; the capture is stored zstd-compressed and must be
decompressed first, e.g. with Python 3.14's compression.zstd or the zstd tool). It is decoded as windows-1253.

What it writes (the work order's notes.json schema):

- "notes": (1) for every Article whose CyLaw amendment history lists an amending Law, the list as CyLaw prints it
  ("ΣΥΝΤΑΓΜΑ" being the original text); (2) the seven notes CyLaw prints at the end of the text, each a
  transitional or commencement provision of an amending Law, with the Articles that Law amends.
- "status": (1) Article 63 as amended by Law 67(I)/2025 is not yet in force: that Law comes into force on
  1 July 2027 (its section 3, quoted in CyLaw's note); (2) the provisions on the Supreme Constitutional Court and the
  High Court of Justice could not operate after the events of 1963-64; the Administration of Justice
  (Miscellaneous Provisions) Law 1964 (33/1964), in operation from its publication on 9 July 1964, vested their
  jurisdiction in a Supreme Court, and the Supreme Court upheld it under the doctrine of necessity in
  Attorney-General of the Republic v. Mustafa Ibrahim and others (1964) C.L.R. 195 (10 November 1964). Text of the
  Law's preamble from CyLaw, LAW33_URL (capture LAW33_CAPTURE).
"""
import argparse
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

PAGE_URL = 'https://www.cylaw.org/nomoi/enop/non-ind/syntagma/full.html'
CAPTURE_URL = 'https://web.archive.org/web/20261118001518id_/' + PAGE_URL
PAGE_SHA256 = '8a349a97bc310c608c8c8d8afb64c764172abdd4f25453e669a67ed37f20622f'
LAW33_URL = 'https://www.cylaw.org/nomoi/enop/non-ind/1964_1_33/full.html'
LAW33_CAPTURE = 'https://web.archive.org/web/20260417194625id_/' + LAW33_URL
OUT = Path('Σύνταγμα/notes.json')
README = Path('Σύνταγμα/README.md')
README_LINE = ('\nStatus and official notes (CyLaw amendment history per Article, the notes on amending Laws, provisions not '
               'yet in force or suspended since 1964): [notes.json](notes.json).\n')


def clean(fragment):
    fragment = re.sub(r'<sup>(.*?)</sup>', r'\1', fragment, flags=re.S)
    text = html.unescape(re.sub(r'<[^>]+>', '\n', fragment))
    text = re.sub(r'[ \t ]+', ' ', text)
    return '\n'.join(l.strip() for l in text.split('\n') if l.strip())


def article_name(header):
    m = re.fullmatch(r'ΑΡΘΡΟΝ (\d+)([Α-Ω]?)', clean(header))
    if not m:
        sys.exit('unexpected section header: ' + clean(header))
    return 'Άρθρο %s%s' % m.groups()


def build(src):
    raw = (Path(src) / 'syntagma-full.html').read_bytes()
    if hashlib.sha256(raw).hexdigest() != PAGE_SHA256:
        sys.exit('unexpected source file: sha256 ' + hashlib.sha256(raw).hexdigest())
    page = raw.decode('windows-1253')
    notes, amended_by = [], {}
    sections = re.findall(r'<div class="full-section-header">(.*?)</div>.*?'
                          r'<div class="full-section-history">(.*?)</div>\s*</div>', page, re.S)
    if len(sections) < 190:
        sys.exit('too few sections found: %d' % len(sections))
    for header, history in sections:
        laws = [clean(x) for x in re.findall(r'toc-instrument-enum">(.*?)</span>', history, re.S)]
        if laws == ['ΣΥΝΤΑΓΜΑ']:
            continue
        name = article_name(header)
        for law in laws:
            amended_by.setdefault(law.replace('Ι', 'I'), []).append(name)
        notes.append({'provision': name, 'note': 'Ιστορικό τροποποιήσεων: ' + ', '.join(laws), 'source': PAGE_URL})
    tail = page[page.index('<div class="footnote-title">'):]
    parts = re.findall(r'<div class="footnote-(title|text)">(.*?)</div>', tail, re.S)
    i = 0
    while i < len(parts):
        if parts[i] != ('title', 'Σημείωση'):
            sys.exit('unexpected note layout: %r' % (parts[i],))
        title, text = clean(parts[i + 1][1]), clean(parts[i + 2][1])
        m = re.match(r'(\d+) του (Ν\.\s?[\d()ΙI]+/\d{4})(.*)$', title)
        if not m or parts[i + 2][0] != 'text':
            sys.exit('unexpected note title: ' + title)
        law = re.sub(r'Ν\.\s?', '', m.group(2)).replace('Ι', 'I')
        where = amended_by.get(law, [])
        provision = 'Ν. %s, άρθρο %s%s' % (law, m.group(1), (' (τροποποιεί: %s)' % ', '.join(where)) if where else '')
        notes.append({'provision': provision, 'note': '%s — %s\n%s' % (
            'Σημείωση: %s του %s' % (m.group(1), m.group(2)), m.group(3).strip(), text), 'source': PAGE_URL})
        i += 3
    if len(notes) - len([n for n in notes if n['provision'].startswith('Άρθρο')]) != 7:
        sys.exit('expected seven notes')
    commencement_2027 = [n for n in notes if '67(Ι)/2025' in n['note'] and '1η Ιουλίου 2027' in n['note']]
    if not commencement_2027 or 'Άρθρο 63' not in amended_by.get('67(I)/2025', []):
        sys.exit('the 2027 commencement note for Law 67(I)/2025 is missing')
    law33 = (Path(src) / 'law-33-1964-full.html')
    if law33.exists():
        text = clean(law33.read_bytes().decode('windows-1253'))
        if 'κατέστησαv αδύvατov τηv λειτoυργίαv τoυ Αvωτάτoυ Συvταγματικoύ Δικαστηρίoυ' not in text:
            sys.exit('Law 33/1964 preamble not found')
    status = [
        {'provision': 'Άρθρο 63 (όπως τροποποιείται από τον Ν. 67(I)/2025)', 'state': 'not-in-force',
         'by': 'Ν. 67(I)/2025, άρθρο 3: τίθεται σε ισχύ την 1η Ιουλίου 2027', 'date': '2027-07-01',
         'source': PAGE_URL},
        {'provision': 'Μέρος IX (Ανώτατον Συνταγματικόν Δικαστήριον) και Μέρος X (Ανώτατον Δικαστήριον, High Court), '
                      'ως προς τη σύνθεση και λειτουργία των δύο δικαστηρίων',
         'state': 'suspended',
         'by': 'Ο περί Απονομής της Δικαιοσύνης (Ποικίλες Διατάξεις) Νόμος του 1964 (33/1964), σε λειτουργία από τη '
               'δημοσίευσή του στις 9 Ιουλίου 1964, που αναθέτει τη δικαιοδοσία τους σε Ανώτατο Δικαστήριο (κατά το '
               'προοίμιό του, πρόσφατα γεγονότα κατέστησαν αδύνατη τη λειτουργία των δύο δικαστηρίων)· δίκαιο της ανάγκης: '
               'Attorney-General of the Republic v. Mustafa Ibrahim and others (1964) C.L.R. 195, 10 Νοεμβρίου 1964',
         'date': '1964-07-09', 'source': LAW33_URL},
    ]
    return json.dumps({'status': status, 'notes': notes}, ensure_ascii=False, indent=1) + '\n'


# ---------------------------------------------------------------------------------------------------------------
# --part treaty: Annex D (citizenship) of the Treaty concerning the Establishment of the Republic of Cyprus (1960)
# ---------------------------------------------------------------------------------------------------------------
TREATY_DOC = """Treaty concerning the Establishment of the Republic of Cyprus (Nicosia, 16 August 1960), Annex D, which
Article 198(1)(a) of the Constitution names for who is a citizen of the Republic. Source: United Nations Treaty
Series, vol. 382, No. 5476, pp. 116-128 (English text on the even pages; TREATY_URL). The volume is a scan with a
text layer; that layer (read with `pdftotext -layout -enc UTF-8`) is used with the corrections in TREATY_FIXES, each
checked against the page images and a second, independent OCR of them: list letters and the figure 1 that the layer
misreads, and dashes the layer prints as hyphens. Running heads, page numbers and the volume's footnote line are
dropped. A word broken at a line end is closed up unless the same word is printed with its hyphen elsewhere in the
Annex (sub-paragraph). The table in Section 4 paragraph 7 is set as a Markdown table. The printed spelling is kept
("calender", "everry"). Files: international/treaty-of-establishment-1960/annex-d-section-N.md (Sections 1 to 8)
and README.md."""
TREATY_URL = 'https://treaties.un.org/doc/Publication/UNTS/Volume%20382/v382.pdf'
TREATY_SHA256 = '6149a24b9cda968a0ce4dc9ae81ac6b11c3af017dec51c36132776882628b609'
TREATY_OUT = Path('international/treaty-of-establishment-1960')
TREATY_PAGES = (136, 138, 140, 142, 144, 146, 148)
TREATY_FIXES = [
    ('(I) a person born in a protectorate', '(f) a person born in a protectorate'),
    ("(') a person who was immediately", '(j) a person who was immediately'),
    ('referred to in paragraph I of this Section are', 'referred to in paragraph 1 of this Section are'),
    ('paragraph I of this Section were satisfied', 'paragraph 1 of this Section were satisfied'),
    ('ratio of I to 4', 'ratio of 1 to 4'),
    ('sub-paragraph (c) of paragraph I of this Section may', 'sub-paragraph (c) of paragraph 1 of this Section may'),
    ('7.-(a)', '7.\u2014(a)'),
]
TREATY_TABLE = """TABLE
| Application | Column A: Persons who are to become members of the Greek Community including those persons who are to be associated with it | Column B: Persons who are to become members of the Turkish Community |
| --- | ---: | ---: |
| I On the basis of such residence as is referred to in sub-paragraph (a) of paragraph 1 | 1,200 | 300 |
| II On the basis of such residence as is referred to in sub-paragraph (b) of paragraph 1 | 160 | 40 |
| III On the basis of such Cypriot origin as is referred to in paragraph 2 | 560 | 140 |"""
TREATY_README = """# Treaty concerning the Establishment of the Republic of Cyprus (1960): Annex D

Reference text named by the Constitution. Article 198(1)(a) of the Constitution provides that, until a law of
citizenship is made, a person who would be a citizen of the Republic under Annex D of the Treaty of Establishment
is to be treated as one.

- Treaty concerning the Establishment of the Republic of Cyprus between the United Kingdom, Greece, Turkey and the
  Republic of Cyprus, signed at Nicosia on 16 August 1960 and in force on that day.
- Held here: Annex D (citizenship), Sections 1 to 8, in English. The other parts of the Treaty are not reproduced.
- Source: United Nations Treaty Series, vol. 382, No. 5476, pp. 116 to 128, <{url}> (sha256 `{sha}`), retrieved
  2026-12-10. The volume's text layer is corrected against the page images where it misreads the print; the
  printed spelling is kept.

Rebuilt by `tools/constitution/append.py --part treaty`.
"""


def treaty_lines(src):
    pdf = Path(src) / 'unts-v382.pdf'
    if not pdf.exists():
        import urllib.request
        req = urllib.request.Request(TREATY_URL, headers={'User-Agent': 'Mozilla/5.0'})
        pdf.write_bytes(urllib.request.urlopen(req, timeout=120).read())
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != TREATY_SHA256:
        sys.exit('unexpected source file: ' + pdf.name)
    out = subprocess.run(['pdftotext', '-layout', '-enc', 'UTF-8', str(pdf), '-'], capture_output=True, check=True)
    pages = out.stdout.decode('utf-8').replace('\r\n', '\n').split('\f')
    lines = []
    for n in TREATY_PAGES:
        page = pages[n - 1]
        if n == TREATY_PAGES[0]:
            page = page[page.index('ANNEX D') + len('ANNEX D'):]
        for l in page.split('\n'):
            t = re.sub(r'\s+', ' ', l).strip()
            if not t or re.match(r'^\d+ United Nations - Treaty Series', t) or t in ('No. 5476', 'N* 5476') \
                    or t.startswith('1 See p.'):
                continue
            lines.append(t)
    text = '\n'.join(lines)
    for old, new in TREATY_FIXES:
        if text.count(old) != 1:
            sys.exit('fix not found exactly once: ' + old)
        text = text.replace(old, new)
    start, end = text.index('\nTABLE\n'), text.index('\n(b) The numbers in the Table')
    text = text[:start] + '\n@TABLE@' + text[end:]
    return text.split('\n')


def treaty_build(src):
    lines = treaty_lines(src)
    flat = ' '.join(lines)
    sections, cur, paras = {}, None, []
    for t in lines:
        m = re.fullmatch(r'Section (\d)', t)
        if m:
            cur = int(m.group(1))
            sections[cur] = []
            continue
        if cur is None:
            sys.exit('text before Section 1: ' + t)
        para = sections[cur]
        if t == '@TABLE@':
            para.extend(TREATY_TABLE.split('\n'))
            para.append('')
            continue
        if not para or para[-1] == '' or re.match(r'^(\d+\.(\u2014\([a-z]\))? |\([a-z]\) |For the purposes)', t) \
                or para[-1].startswith('|'):
            para.append(t)
            continue
        prev = para[-1]
        if prev.endswith('-') and not prev.endswith('--'):
            head = re.search(r'(\S+)-$', prev).group(1)
            tail = re.match(r'(\S+)', t).group(1).rstrip('.,;:)')
            keep = re.search(re.escape(head + '-' + tail) + r'(?!\S*-$)', flat.replace(prev, ''))
            para[-1] = prev + t if keep else prev[:-1] + t
        else:
            para[-1] = prev + ' ' + t
    files = {}
    for n, para in sections.items():
        body = [re.sub(r' ([;:])', r'\1', re.sub(r'(\S)--?$', '\\1\u2014', p)) if not p.startswith('|') else p
                for p in para if p != '']
        body = [re.sub(r'(is|if|are)-(?= |$)', '\\1\u2014', p) for p in body]
        files['annex-d-section-%d.md' % n] = '# Annex D, Section %d\n' % n + '\n'.join(body) + '\n'
    files['README.md'] = TREATY_README.format(url=TREATY_URL, sha=TREATY_SHA256)
    return files


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', required=True)
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--commit', action='store_true')
    ap.add_argument('--part', choices=['notes', 'treaty'], default='notes')
    args = ap.parse_args()
    if args.part == 'treaty':
        return treaty_main(args)
    text = build(args.src)
    if args.check:
        held = subprocess.run(['git', 'show', 'HEAD:' + OUT.as_posix()], capture_output=True).stdout.decode('utf-8')
        print('notes.json matches HEAD' if held == text else 'notes.json differs from HEAD')
        return
    OUT.write_bytes(text.encode('utf-8'))
    data = json.loads(text)
    print('%d status entries, %d notes' % (len(data['status']), len(data['notes'])))
    if args.commit:
        readme = README.read_bytes().decode('utf-8')
        if README_LINE.strip() not in readme:
            README.write_bytes((readme.rstrip('\n') + '\n' + README_LINE).encode('utf-8'))
        head = int(subprocess.run(['git', 'log', '-1', '--format=%ct'], capture_output=True, text=True).stdout)
        now = '@%d +0000' % max(int(time.time()), head + 1)
        env = dict(os.environ, GIT_AUTHOR_NAME='Lexifina', GIT_AUTHOR_EMAIL='cyprus-law@lexifina.com',
                   GIT_AUTHOR_DATE=now, GIT_COMMITTER_DATE=now)
        subprocess.run(['git', 'add', '--sparse', '--', OUT.as_posix(), README.as_posix(),
                        'tools/constitution/append.py'], check=True)
        msg = ('Σύνταγμα/notes.json: status and official notes of the Constitution\n\n'
               'CyLaw amendment history for each amended Article, the seven notes on amending Laws, Article 63 as '
               'amended by Law 67(I)/2025 (in force 2027-07-01), and the courts provisions suspended under '
               'Law 33/1964.\n\nIn-force: %s\nSource: %s\nKind: documentation\n') % (
            time.strftime('%Y-%m-%d', time.gmtime()), PAGE_URL)
        subprocess.run(['git', '-c', 'user.name=Lexifina', '-c', 'user.email=cyprus-law@lexifina.com',
                        'commit', '-q', '-m', msg], check=True, env=env)


def treaty_main(args):
    files = treaty_build(args.src)
    if args.check:
        ok = sum(subprocess.run(['git', 'show', 'HEAD:%s/%s' % (TREATY_OUT.as_posix(), name)],
                                capture_output=True).stdout.decode('utf-8') == text for name, text in files.items())
        print('%d/%d files match HEAD' % (ok, len(files)))
        return
    TREATY_OUT.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (TREATY_OUT / name).write_bytes(text.encode('utf-8'))
    print(len(files), 'files written')
    if args.commit:
        head = int(subprocess.run(['git', 'log', '-1', '--format=%ct'], capture_output=True, text=True).stdout)
        env = dict(os.environ, GIT_AUTHOR_NAME='Treaty of Establishment 1960',
                   GIT_AUTHOR_EMAIL='treaty-of-establishment-1960@treaties.un.invalid',
                   GIT_AUTHOR_DATE='1970-01-01T12:00:00+02:00',
                   GIT_COMMITTER_DATE='@%d +0000' % max(int(time.time()), head + 1))
        subprocess.run(['git', 'add', '--sparse', '--', TREATY_OUT.as_posix(), 'tools/constitution/append.py'],
                       check=True)
        msg = ('Treaty of Establishment 1960, Annex D (citizenship): reference text named by the Constitution '
               '(Article 198)\n\nEnglish text from the United Nations Treaty Series, vol. 382, No. 5476. Signed '
               'and in force 1960-08-16; dated 1970-01-01, the earliest date the history can carry.\n\n'
               'In-force: 1960-08-16\nSource: %s\nKind: reference\n') % TREATY_URL
        subprocess.run(['git', '-c', 'user.name=Lexifina', '-c', 'user.email=cyprus-law@lexifina.com',
                        'commit', '-q', '-m', msg], check=True, env=env)


if __name__ == '__main__':
    main()
