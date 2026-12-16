#!/usr/bin/env python3
"""Match photos of Lösch's handwritten letters to edition letters and fix the test/pilot split.

Usage: python select_pages.py <letters.csv> <images.tsv> <out split.csv> [--seed 7]

images.tsv: <path relative to Archives\\10_Persons>\\t<WxH>, one image per line, names like
  YYMMDD_LöschSurname[_pN|_front|_back].ext  (as photographed; see ARCHIVES_README).
Split is by letter (never by page). Test set: 8 Harvard, 6 Jena, 6 Heidenheim pages.
Pilot training set: ~60 pages from the remaining letters. Everything else = 'reserve'.
"""
import csv, random, re, sys
from collections import defaultdict

MONTHS = {m: i + 1 for i, m in enumerate(
    'januar februar märz april mai juni juli august september oktober november dezember'.split())}
ARCHIVE = [('Cambridge_Harvard', 'harvard'), ('Jena_ThULB', 'jena'), ('Basel_HS-UniBS', 'basel'),
           ('Heidenheim_StA-HDH', 'hdh'), ('Leipzig_DNB-L', 'dnb'), ('Nürnberg_private', 'private')]


def letter_date(place_date):
    m = re.search(r'(\d{1,2})\.\s*([A-Za-zäöü]+)\s+(\d{4})', place_date)
    if not m or m.group(2).lower() not in MONTHS: return None
    return f'{int(m.group(3)) % 100:02d}{MONTHS[m.group(2).lower()]:02d}{int(m.group(1)):02d}'


def surname(name):
    name = re.sub(r'\b(und|an|die|das|der)\b.*', '', name).strip()
    return name.split()[-1] if name.split() else ''


def approx_months(place_date):
    """(yy, mm) for vague dates like 'Anfang August 1940' or 'Mitte 1935' (mm=None)."""
    y = re.search(r'(19\d\d)', place_date)
    if not y: return None
    mo = next((MONTHS[w] for w in re.findall(r'[A-Za-zäöü]+', place_date.lower()) if w in MONTHS), None)
    return int(y.group(1)) % 100, mo


def find_letter(yymmdd, name, by_key, letters):
    name = name.lower()
    hits = by_key.get((yymmdd, name), [])
    if hits: return hits
    def close(r):
        sn = surname(r['recipient']).lower()
        return sn[:4] == name[:4] or name in r['recipient'].lower()
    same_day = [r for (d, _), v in by_key.items() if d == yymmdd for r in v]
    if len(same_day) == 1: return same_day
    if len([r for r in same_day if close(r)]) == 1: return [r for r in same_day if close(r)]
    yy, mm = int(yymmdd[:2]), int(yymmdd[2:4])
    vague = []
    for r in letters:
        if letter_date(r['place_date']) and yymmdd[4:] != '00': continue
        a = approx_months(r['place_date'])
        if a and a[0] == yy and (mm == 0 or a[1] in (None, mm)) and close(r): vague.append(r)
    return vague


def main(letters_csv, images_tsv, out, seed=7):
    letters = [r for r in csv.DictReader(open(letters_csv, encoding='utf-8'))
               if r['script'] == 'hand' and r['lösch_author'] == '1']
    by_key = defaultdict(list)
    for r in letters:
        d = letter_date(r['place_date'])
        if d: by_key[(d, surname(r['recipient']).lower())].append(r)
    pages = defaultdict(list)
    unmatched = 0; unmatched_names = set(); by_stem = {}; raw = defaultdict(list)
    for line in open(images_tsv, encoding='utf-8'):
        path, size = line.rstrip('\n').split('\t')
        stem = re.split(r'[\\/]', path)[-1].rsplit('.', 1)[0]
        if re.search(r'_front$|umschlag|envelope|_env\b', stem, re.I):
            continue  # picture side of postcards, envelopes
        stem = re.sub(r'-v\d+', '', stem)
        m = re.match(r'(\d{6})_?Lösch([A-ZÄÖÜ][\wäöüß]+?)(?:Postkarte)?(?:_.*)?$', stem)
        if not m: continue
        hits = find_letter(m.group(1), m.group(2), by_key, letters)
        if len(hits) != 1:
            unmatched += 1; unmatched_names.add(stem); continue
        arch = next((a for s, a in ARCHIVE if s in path), 'other')
        exact = letter_date(hits[0]['place_date']) == m.group(1)
        w, h = (int(x) for x in size.split('x'))
        prev = by_stem.get(stem)
        if prev and prev[3] >= w * h: continue           # same photo filed twice: keep the larger
        by_stem[stem] = (hits[0]['letter_id'], path, size, w * h, arch, exact)
    for lid, path, size, _, arch, exact in by_stem.values():
        raw[lid].append((path, size, arch, exact))
    for lid, pg in raw.items():
        if any(e for *_, e in pg):                       # a vague-date photo next to exact ones is
            pg = [x for x in pg if x[3]]                 # probably another draft: leave it out
        pages[lid] = [x[:3] for x in pg]
    meta = {r['letter_id']: r for r in letters}
    rng = random.Random(seed)
    groups = defaultdict(list)
    for lid, pg in pages.items():
        arch = pg[0][2]
        draft = 'entwurf' in meta[lid]['description'].lower()
        groups[arch].append(lid)
    for g in groups.values(): g.sort(); rng.shuffle(g)
    split = {}

    def year(lid):
        y = re.search(r'19(\d\d)', meta[lid]['place_date'])
        return y.group(1) if y else '00'

    def take(arch, n_pages, role):
        """Pick whole letters round-robin over years until n_pages pages are reached."""
        by_year = defaultdict(list)
        for lid in groups.get(arch, []):
            if lid not in split: by_year[year(lid)].append(lid)
        got = 0
        while got < n_pages and any(by_year.values()):
            for y in sorted(by_year):
                if by_year[y] and got < n_pages:
                    lid = by_year[y].pop(0)
                    if role == 'test' and (len(pages[lid]) > 4 or got + len(pages[lid]) > n_pages + 1): continue
                    split[lid] = role; got += len(pages[lid])
        return got

    plan_test = {'harvard': 8, 'jena': 6, 'hdh': 6}
    plan_pilot = {'harvard': 24, 'jena': 14, 'basel': 8, 'hdh': 14}
    got = {a: take(a, n, 'test') for a, n in plan_test.items()}
    got.update({a + '_pilot': take(a, n, 'pilot') for a, n in plan_pilot.items()})
    rows = []
    for lid, pg in sorted(pages.items()):
        for path, size, arch in sorted(pg):
            m = meta[lid]
            rows.append({'split': split.get(lid, 'reserve'), 'archive': arch, 'letter_id': lid,
                         'head': m['head'], 'draft': int('entwurf' in m['description'].lower()),
                         'image': path, 'size': size})
    with open(out, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    from collections import Counter
    c = Counter((r['split'], r['archive']) for r in rows)
    open(out.rsplit('.', 1)[0] + '_unmatched.txt', 'w', encoding='utf-8').write('\n'.join(sorted(unmatched_names)) + '\n')
    print('matched letters:', len(pages), '| images:', len(rows), '| unmatched image names:', unmatched)
    for k in sorted(c): print(k, c[k])


if __name__ == '__main__':
    a = sys.argv[1:]
    main(a[0], a[1], a[2], int(a[4]) if len(a) > 4 else 7)
