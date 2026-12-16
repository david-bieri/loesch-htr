#!/usr/bin/env python3
"""Turn the Lösch Briefe edition (.tex) into plain per-letter text for HTR ground truth.

Usage: python tex2text.py <loesch-metropolis dir> <out dir>

Writes <out>/letters.csv (one row per letter: metadata, script class, word count)
and <out>/text/<letter_id>.txt (diplomatic-light body text).

Conventions (edition's _zeichen.tex -> ground truth):
  - footnotes, \\index, \\label, \\footref, citations: removed
  - \\ul, \\so, \\st, \\textsl, \\brv, \\textsuperscript: keep the text only
  - \\emph{...}: editor's text (italic) -> removed
  - <abc> (\\langle..\\rangle, struck text): kept without brackets (it is on the page)
  - \\lceil..\\rceil^{L,R,O,U} (marginal notes): moved to a separate margin block
  - [×], abc^{+}, abc^{~}: kept as markers so align.py can drop those lines from training
  - acronym macros expanded from chapters/_glossary.tex
"""
import csv, os, re, sys, unicodedata

ACCENTS = {'"': '\u0308', "'": '\u0301', '`': '\u0300', '^': '\u0302', '~': '\u0303',
           'v': '\u030c', 'r': '\u030a', 'c': '\u0327', '=': '\u0304', 'u': '\u0306'}
SIMPLE = {r'\ss': 'ß', r'\dh': 'ð', r'\ldots': '…', r'\dots': '…', r'\textcent': '¢',
          r'\Pfund': '£', r'\times': '×', r'\ast': '*', r'\sim': '~', r'\prime': '′',
          r'\quad': ' ', r'\qquad': ' ', r'\hfill': ' ', r'\indent': '', r'\noindent': '',
          r'\bigskip': '', r'\medskip': '', r'\smallskip': '', r'\newpage': '', r'\pagebreak': '',
          r'\clearpage': '', r'\par': '\n\n', r'\upshape': '', r'\itshape': '', r'\normalsize': '',
          r'\nowidow': '', r'\textbar': '|'}
DROP_WITH_ARGS = {'index': 1, 'label': 1, 'footnote': 1, 'footref': 1, 'footnotetext': 1,
                  'fullcite': 1, 'citet': 1, 'citep': 1, 'citeyearpar': 1, 'citeapos': 1,
                  'citepos': 1, 'ref': 1, 'emph': 1, 'hspace': 1, 'vspace': 1,
                  'setstretch': 1, 'textcolor': 1}
KEEP_ARG = {'ul', 'so', 'st', 'textsl', 'textsf', 'texttt', 'textsc', 'textbf', 'textit',
            'textsuperscript', 'brv', 'foreignlanguage', 'enquote', 'mbox', 'fbox', 'sfrac'}


def read_group(s, i):
    """s[i] == '{' (or '['); return (content, index after closing)."""
    open_c = s[i]; close_c = '}' if open_c == '{' else ']'
    depth = 0; j = i
    while j < len(s):
        c = s[j]
        if c == '\\':
            j += 2; continue
        if c == open_c: depth += 1
        elif c == close_c:
            depth -= 1
            if depth == 0: return s[i + 1:j], j + 1
        j += 1
    return s[i + 1:], len(s)


def skip_ws(s, i):
    while i < len(s) and s[i] in ' \t': i += 1
    return i


def convert(s, acr):
    out = []; i = 0
    while i < len(s):
        c = s[i]
        if c == '%':  # comment to end of line
            j = s.find('\n', i); i = len(s) if j < 0 else j + 1; continue
        if c == '\\':
            if i + 1 < len(s) and s[i + 1] == '\\':  # line break \\ or \\[8pt]
                i += 2
                if i < len(s) and s[i] == '[': _, i = read_group(s, i)
                out.append('\n'); continue
            if i + 1 < len(s) and s[i + 1] in ACCENTS and not s[i + 1].isalpha() or \
               (i + 2 < len(s) and s[i + 1] in 'vrcu=' and s[i + 2] in '{ '):
                acc = ACCENTS[s[i + 1]]; i += 2
                if i < len(s) and s[i] == '{':
                    arg, i = read_group(s, i)
                else:
                    i = skip_ws(s, i); arg, i = s[i], i + 1
                arg = convert(arg, acr)
                out.append(unicodedata.normalize('NFC', arg[:1] + acc + arg[1:])); continue
            if i + 1 < len(s) and s[i + 1] in ',;:! ':
                out.append(' ' if s[i + 1] != ',' else '\u202f'); i += 2; continue
            if i + 1 < len(s) and s[i + 1] in '&%$#_{}':
                out.append(s[i + 1]); i += 2; continue
            m = re.match(r'\\([A-Za-z]+)\*?', s[i:])
            if not m:
                i += 1; continue
            name = m.group(1); i += m.end()
            full = '\\' + name
            if full in SIMPLE:
                out.append(SIMPLE[full])
                if i < len(s) and s[i:i + 2] == '{}': i += 2
                continue
            if name in ('begin', 'end'):
                env, i = read_group(s, i)
                if i < len(s) and s[i] == '[': _, i = read_group(s, i)
                if name == 'begin' and env in ('linenumbers', 'linenumbers*') and i < len(s) and s[i] == '{':
                    _, i = read_group(s, i)
                out.append('\n'); continue
            if name in ('lceil', 'rceil', 'langle', 'rangle'):
                out.append({'lceil': '⌈', 'rceil': '⌉', 'langle': '⟨', 'rangle': '⟩'}[name]); continue
            if name in ('acrshort', 'acrlong', 'acrfull', 'acrlongpl', 'acrshortpl', 'gls'):
                key, i = read_group(s, skip_ws(s, i))
                short, long_ = acr.get(key, (key, key))
                out.append({'acrshort': short, 'acrshortpl': short, 'gls': short,
                            'acrlong': long_, 'acrlongpl': long_}.get(name, f'{long_} ({short})'))
                continue
            if name in DROP_WITH_ARGS:
                while i < len(s) and s[i] == '[': _, i = read_group(s, i)
                for _ in range(DROP_WITH_ARGS[name] + (1 if name in ('textcolor', 'foreignlanguage') else 0)):
                    i2 = skip_ws(s, i)
                    if i2 < len(s) and s[i2] == '{': _, i = read_group(s, i2)
                if name == 'textcolor':  # keep coloured text
                    pass
                continue
            if name in KEEP_ARG:
                if name == 'foreignlanguage':
                    _, i = read_group(s, skip_ws(s, i))
                args = []
                while i < len(s) and s[i] == '{':
                    a, i = read_group(s, i); args.append(convert(a, acr))
                if name == 'enquote':
                    out.append('„' + ''.join(args) + '“')
                elif name == 'sfrac':
                    out.append('/'.join(args))
                else:
                    out.append(''.join(args))
                continue
            # unknown command: drop the name, keep any brace args' text
            continue
        if c == '{' or c == '}':
            i += 1; continue
        if c == '$':
            i += 1; continue
        if c == '~':
            out.append(' '); i += 1; continue
        if s.startswith('---', i):
            out.append('—'); i += 3; continue
        if s.startswith('--', i):
            out.append('–'); i += 2; continue
        if s.startswith('``', i) or s.startswith("''", i):
            out.append('"'); i += 2; continue
        out.append(c); i += 1
    return ''.join(out)


def tidy(t):
    t = re.sub(r'[ \t]+', ' ', t)
    t = re.sub(r' *\n *', '\n', t)
    t = re.sub(r'\n{3,}', '\n\n', t)
    return t.strip()


def load_acronyms(root):
    acr = {}
    p = os.path.join(root, 'chapters', '_glossary.tex')
    if not os.path.exists(p): return acr
    for line in open(p, encoding='utf-8'):
        m = re.match(r'\s*\\newacronym(?:\[[^\]]*\])?\{([^}]*)\}', line)
        if not m: continue
        rest = line[m.end():]
        try:
            short, j = read_group(rest, rest.index('{'))
            long_, _ = read_group(rest, rest.index('{', j))
        except ValueError:
            continue
        acr[m.group(1)] = (convert(short, {}), convert(long_, {}))
    return acr


def script_class(desc):
    d = desc.lower()
    if re.search(r'masch|typoskript|durchschlag|telegram', d): return 'type'
    if 'eigenhänd' in d or "löschs hand" in d or 'handschrift' in d: return 'hand'
    return 'other'


def included_letters(root):
    main = open(os.path.join(root, 'main.tex'), encoding='utf-8').read()
    return [m.group(1) for m in re.finditer(r'^\s*\\include\{(letters/[^}]+)\}', main, re.M)]


def split_letters(tex):
    tex = re.sub(r'(?m)(?<!\\)%.*$', '', tex)
    parts = re.split(r'\\section\*?(?=\{)', tex)[1:]
    for p in parts:
        head, i = read_group(p, 0)
        yield head, p[i:]


def parse_head(head, acr):
    lab = re.search(r'\\label\{([^}]*)\}', head)
    h = tidy(convert(head, acr)).replace('\n', ' ')
    m = re.match(r'(.+?) an (.+?)\.\s*(.*)$', h)
    sender, recip, place_date = (m.group(1), m.group(2), m.group(3)) if m else ('', '', h)
    return h, (lab.group(1) if lab else ''), sender, recip, place_date


def main(root, outdir):
    acr = load_acronyms(root)
    os.makedirs(os.path.join(outdir, 'text'), exist_ok=True)
    rows = []; seen = {}
    for inc in included_letters(root):
        path = os.path.join(root, inc + '.tex')
        tex = open(path, encoding='utf-8').read()
        for head, body in split_letters(tex):
            h, label, sender, recip, place_date = parse_head(head, acr)
            # description + provenance = the \noindent lines before the text body starts
            m = re.search(r'\\begin\{linenumbers\*?\}', body)
            pre, main_ = (body[:m.start()], body[m.start():]) if m else ('', body)
            pre_lines = [tidy(convert(l, acr)) for l in pre.split('\\\\') if l.strip()]
            pre_lines = [l for l in pre_lines if l]
            desc = pre_lines[0] if pre_lines else ''
            prov = ' | '.join(pre_lines[1:])
            text = tidy(convert(main_, acr))
            margins = re.findall(r'⌈(.*?)⌉', text, re.S)
            text = re.sub(r'⌈(.*?)⌉\s*(L|R|O|U|L, R|[LROU, ]+)?', '', text, flags=re.S)
            # editor's expansions glued to a word, e.g. "Rep.[arationen]" -> "Rep." (not on the page)
            text = re.sub(r'(?<=[\w.])\[(?![×?]|\u2026)[^\]\n]{1,40}\]', '', text)
            struck = text.count('⟨')
            text_gt = text.replace('⟨', '').replace('⟩', '')
            slug = label or re.sub(r'\W+', '_', h)[:60].strip('_')
            if slug in seen:
                seen[slug] += 1; slug = f'{slug}_{seen[slug]}'
            else:
                seen[slug] = 1
            with open(os.path.join(outdir, 'text', slug + '.txt'), 'w', encoding='utf-8') as f:
                f.write(text_gt + '\n')
                if margins:
                    f.write('\n=== margin ===\n' + '\n'.join(tidy(x) for x in margins) + '\n')
            rows.append({
                'letter_id': slug, 'chapter': inc.split('/')[-1], 'head': h,
                'sender': sender, 'recipient': recip, 'place_date': place_date,
                'script': script_class(desc), 'lösch_author': int(sender.startswith('Lösch') or 'August' in sender and 'Lösch' in sender),
                'description': desc, 'provenance': prov, 'words': len(text_gt.split()),
                'illegible_marks': text_gt.count('×'), 'emendations': len(re.findall(r'\+', text_gt)),
                'uncertain': text_gt.count('~'), 'struck': struck, 'margins': len(margins)})
    with open(os.path.join(outdir, 'letters.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f'{len(rows)} letters -> {outdir}')


if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
