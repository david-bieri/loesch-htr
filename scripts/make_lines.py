#!/usr/bin/env python3
"""Cut text-line images out of reviewed PAGE XML for training (step 6b).

Usage: python make_lines.py <split.csv> <page_xml_dir> <image_root> <out_dir>

For every page in split.csv whose split is test or pilot, reads <page_xml_dir>/<stem>.page.xml
(the reviewed ground truth), crops each TextLine from the ORIGINAL photo (coordinates are
rescaled from the PAGE imageWidth/imageHeight to the photo's size after EXIF rotation), and writes
  <out_dir>/img/<stem>_l<NNN>.png   grey line images, height 128 px
  <out_dir>/lines.tsv               file, text, split, letter_id
Lines whose text is empty or holds an edition marker for unreadable/emended text (×, ⟨, ~, +)
are skipped. Zip <out_dir> and upload it to ARC.
"""
import csv, os, re, sys
import xml.etree.ElementTree as ET
from PIL import Image, ImageOps

NS = {'p': 'http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15'}
SKIP = re.compile(r'[×⟨⟩~+]')


def ns_of(root):
    m = re.match(r'\{(.*)\}', root.tag)
    return {'p': m.group(1)} if m else NS


def points(s):
    return [tuple(int(float(v)) for v in xy.split(',')) for xy in s.split()]


def main(split_csv, xml_dir, image_root, out_dir, height=128, pad=6):
    os.makedirs(os.path.join(out_dir, 'img'), exist_ok=True)
    rows = [r for r in csv.DictReader(open(split_csv, encoding='utf-8')) if r['split'] in ('test', 'pilot')]
    out = open(os.path.join(out_dir, 'lines.tsv'), 'w', encoding='utf-8', newline='')
    w = csv.writer(out, delimiter='\t'); w.writerow(['file', 'text', 'split', 'letter_id'])
    n = skipped = missing = 0
    for r in rows:
        rel = r['image'].replace('\\', '/')
        stem = os.path.splitext(os.path.basename(rel))[0]
        xml_path = os.path.join(xml_dir, stem + '.page.xml')
        if not os.path.exists(xml_path):
            missing += 1; continue
        root = ET.parse(xml_path).getroot(); ns = ns_of(root)
        page = root.find('.//p:Page', ns)
        im = ImageOps.exif_transpose(Image.open(os.path.join(image_root, rel))).convert('L')
        sx = im.width / float(page.get('imageWidth')); sy = im.height / float(page.get('imageHeight'))
        for i, tl in enumerate(page.iterfind('.//p:TextLine', ns)):
            te = tl.find('p:TextEquiv/p:Unicode', ns)
            text = (te.text or '').strip() if te is not None else ''
            if not text or SKIP.search(text):
                skipped += 1; continue
            pts = points(tl.find('p:Coords', ns).get('points'))
            xs = [x * sx for x, _ in pts]; ys = [y * sy for _, y in pts]
            box = (max(0, min(xs) - pad), max(0, min(ys) - pad), min(im.width, max(xs) + pad), min(im.height, max(ys) + pad))
            crop = im.crop(tuple(int(v) for v in box))
            if crop.height < 8 or crop.width < 16:
                skipped += 1; continue
            crop = crop.resize((max(1, round(crop.width * height / crop.height)), height), Image.LANCZOS)
            name = f'{stem}_l{i:03d}.png'
            crop.save(os.path.join(out_dir, 'img', name))
            w.writerow([f'img/{name}', text, r['split'], r['letter_id']]); n += 1
    out.close()
    print(f'{n} lines written, {skipped} skipped, {missing} pages without PAGE XML')


if __name__ == '__main__':
    main(*sys.argv[1:5])
