#!/usr/bin/env python3
r"""Step 3: run Transkribus Text Titan II over the test + pilot pages, robustly.

Wraps the project's htr_transkribus.py (research:photo-ingest) and builds in the API lessons
of 21 Dec 2026 (project memory: transkribus-procedure.md):
  * only /processing/v1 + textRecognition.htrId works (handled by htr_transkribus.submit)
  * the PAGE download can return HTTP 500 right after FINISHED: retried here (0/5/15/30/60 s),
    never resubmitted, so no extra credits; the process id is saved first so --fetch-only can
    collect it later
  * layout flags can make a job FAILED with no reason (seen on small card crops): a FAILED job is
    resubmitted ONCE without layout flags and marked "fallback" (costs one more page)
  * test one page first (--limit 1) before the batch

PowerShell, TK_* variables set:
  cd C:\Users\bieri\OneDrive\Archives\10_Persons\Lösch\Heidenheim_StA-HDH\_derived\htr_gt
  python run_titan.py --limit 1          # one page, check the .txt it prints
  python run_titan.py                    # the other 88 pages (resumable: rerun after any stop)
  python run_titan.py --fetch-only       # only collect pages whose download failed earlier
"""
import argparse, csv, os, sys, time
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
ARCH = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))            # ...\10_Persons
SCRIPTS = os.path.join(ARCH, 'Lösch', 'Heidenheim_StA-HDH', '_catalogue', 'scripts')
LETTER_LAYOUT = {'numTextRegions': -1, 'maxDistForMerging': 500}           # --regions one --merge-dist 500


def fetch_page(h, headers, pid):
    for wait in (0, 5, 15, 30, 60):
        time.sleep(wait)
        r = requests.get(f'{h.BASE}/processes/{pid}/page', headers=headers, timeout=120)
        if r.ok:
            return r.text
        print(f'     download HTTP {r.status_code}, retrying')
    return None


def wait_done(h, headers, pid):
    while True:
        st = h.status(headers, pid)
        if st in ('FINISHED', 'COMPLETED', 'FAILED'):
            return st
        time.sleep(h.POLL_SECONDS)


def save(manifest, rows, fields):
    with open(manifest, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore'); w.writeheader(); w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--manifest', default=os.path.join(HERE, 'titan2_manifest.csv'))
    ap.add_argument('--image-root', default=ARCH)
    ap.add_argument('--out', default=os.path.join(HERE, 'titan2'))
    ap.add_argument('--scripts', default=SCRIPTS, help='folder holding htr_transkribus.py')
    ap.add_argument('--model', default='579509')
    ap.add_argument('--no-layout', action='store_true', help='skip --regions one --merge-dist 500 from the start')
    ap.add_argument('--no-prep', action='store_true', help='upload the photo as is (default: red channel, flatten, 2x)')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--fetch-only', action='store_true')
    a = ap.parse_args()

    sys.path.insert(0, a.scripts)
    import htr_transkribus as h
    h.LANG_MODEL = True
    h.PREP = not a.no_prep
    h.LAYOUT.clear()
    if not a.no_layout:
        h.LAYOUT.update(LETTER_LAYOUT)

    rows = list(csv.DictReader(open(a.manifest, encoding='utf-8-sig')))
    fields = list(rows[0])
    for c in ('htr_process_id', 'htr_status', 'htr_note'):
        if c not in fields: fields.append(c)
    os.makedirs(a.out, exist_ok=True)
    headers = {'Authorization': f'Bearer {h.get_token()}'}
    done = n = 0
    for r in rows:
        stem = os.path.splitext(os.path.basename(r['rel_path']))[0]
        xml_path = os.path.join(a.out, stem + '.page.xml')
        if os.path.exists(xml_path):
            continue
        pid = r.get('htr_process_id') or ''
        if a.fetch_only and not pid:
            continue
        if a.limit and n >= a.limit:
            break
        n += 1
        print(f'== {stem}')
        if not pid:
            pid = h.submit(headers, os.path.join(a.image_root, r['rel_path']), a.model)
            r['htr_process_id'], r['htr_status'] = pid, 'SUBMITTED'; save(a.manifest, rows, fields)
        st = wait_done(h, headers, pid)
        if st == 'FAILED' and h.LAYOUT and not a.fetch_only:
            print('     FAILED with layout flags: resubmitting once without them')
            saved = dict(h.LAYOUT); h.LAYOUT.clear()
            pid = h.submit(headers, os.path.join(a.image_root, r['rel_path']), a.model)
            h.LAYOUT.update(saved)
            r['htr_process_id'], r['htr_note'] = pid, 'fallback: no layout flags'; save(a.manifest, rows, fields)
            st = wait_done(h, headers, pid)
        r['htr_status'] = st
        if st != 'FAILED':
            xml = fetch_page(h, headers, pid)
            if xml is None:
                r['htr_status'] = 'FINISHED_NO_DOWNLOAD'
                print('     still no PAGE XML: run again later with --fetch-only (no credits)')
            else:
                open(xml_path, 'w', encoding='utf-8').write(xml)
                txt = h.plain_text(xml)
                open(os.path.join(a.out, stem + '.txt'), 'w', encoding='utf-8').write(txt)
                r['htr_status'] = 'FINISHED'; done += 1
                if a.limit == 1:
                    print(txt[:1500])
        save(a.manifest, rows, fields)
        if n % 40 == 0:
            headers = {'Authorization': f'Bearer {h.get_token()}'}
    left = sum(not os.path.exists(os.path.join(a.out, os.path.splitext(os.path.basename(r['rel_path']))[0] + '.page.xml')) for r in rows)
    print(f'done: {done} pages saved this run, {left} of {len(rows)} still missing; output in {a.out}')


if __name__ == '__main__':
    main()
