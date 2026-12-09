#!/usr/bin/env python3
"""Build the NL/DE layers for GA Forum from the English pages, with a translation store and per-language sitemaps.

    python3 scripts/build_i18n.py                 # translate missing strings, write NL/DE pages and sitemaps
    python3 scripts/build_i18n.py --sitemaps-only # only rewrite sitemap-nl.xml / sitemap-de.xml

The English build stays the source. `data/i18n-plan.json` lists the 50 pages that get a twin per language.
Translations live in data/<lang>/strings.json, keyed by the English text; a missing string is translated
through the public Google Translate endpoint and stored. Chrome, titles, meta descriptions, alt text and
the language switch are localized; internal links point to the local twin when one exists.
"""
import glob, html, json, os, re, sys, time, urllib.parse, urllib.request
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data')
SITE = json.load(open(os.path.join(D, 'site.json'), encoding='utf-8'))
DOMAIN = SITE['domain']
PLAN = json.load(open(os.path.join(D, 'i18n-plan.json'), encoding='utf-8'))['pages']
LANGS = ('nl', 'de')
LOCALE = {'en': 'en_US', 'nl': 'nl_NL', 'de': 'de_DE'}
LANG_NAME = {'en': 'English', 'nl': 'Nederlands', 'de': 'Deutsch'}
SEP = ' §GAF§ '
BATCH = 3500
CACHE = {}
STORE = {}
SKIP = {'script', 'style', 'code', 'pre', 'textarea', 'svg'}
OVERRIDE = {
    'nl': {
        'Software Reviews': 'Softwarerecensies', 'Compare': 'Vergelijken', 'Guides': 'Gidsen',
        'Research': 'Onderzoek', 'About': 'Over ons', 'Home': 'Home', 'Search': 'Zoeken',
        'Contact': 'Contact', 'partners': 'partners', 'Breadcrumb': 'Kruimelpad',
        'disclosure page': 'openheidspagina', 'GA Forum home': 'GA Forum startpagina',
        'Main': 'Hoofd', 'Mobile': 'Mobiel', 'Skip to content': 'Naar de inhoud',
    },
    'de': {
        'Software Reviews': 'Software-Bewertungen', 'Compare': 'Vergleichen', 'Guides': 'Ratgeber',
        'Research': 'Studien', 'About': 'Über uns', 'Home': 'Startseite', 'Search': 'Suche',
        'Contact': 'Kontakt', 'partners': 'Partner', 'Breadcrumb': 'Brotkrumen',
        'disclosure page': 'Offenlegungsseite', 'GA Forum home': 'GA Forum Startseite',
        'Main': 'Hauptmenü', 'Mobile': 'Mobil', 'Skip to content': 'Zum Inhalt springen',
    },
}


def local_url(en, lang):
    if en == '/':
        return f'/{lang}/'
    return f'/{lang}{en}'


def en_file(en):
    return os.path.join(ROOT, 'index.html') if en == '/' else os.path.join(ROOT, en.strip('/') + '.html')


def tool_names():
    names = {'GA Forum', 'G-Cas B.V.', 'G-Cas', 'FreeVector', 'KvK 42008661', 'KvK'}
    for f in glob.glob(os.path.join(D, 'categories', '*.json')) + glob.glob(os.path.join(D, 'alternatives', '*.json')):
        try:
            d = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        for t in d.get('tools', []) or []:
            if t.get('name'):
                names.add(t['name'])
    return sorted(names, key=len, reverse=True)


PROTECT = tool_names()


def protect(s):
    ph = []
    def sub(m):
        ph.append(m.group(0))
        return f'⟦{len(ph)-1}⟧'
    s = re.sub(r'https?://\S+|\{[^}]+\}|\[[^\]]+\]\([^)]+\)|&[a-zA-Z]+;|&#\d+;', sub, s)
    # protect product and brand names with tokens so the translator keeps them
    names = sorted(PROTECT, key=len, reverse=True)
    if names:
        # one pass, word-bounded: "Wwise" inside "Wwise's" is protected, and no brand is protected inside another
        s = re.sub(r'(?<![A-Za-z0-9])(' + '|'.join(re.escape(n) for n in names) + r')(?![A-Za-z0-9])', sub, s)
    return s, ph


def restore(s, ph):
    for i, v in enumerate(ph):
        s = s.replace(f'⟦{i}⟧', v)
    return s


def translate_batch(texts, lang):
    q = SEP.join(texts)
    if len(q) > 4200 and len(texts) > 1:
        mid = len(texts) // 2
        return translate_batch(texts[:mid], lang) + translate_batch(texts[mid:], lang)
    url = ('https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=' + lang +
           '&dt=t&q=' + urllib.parse.quote(q))
    for attempt in range(3):
        try:
            data = urllib.request.urlopen(url, timeout=30).read().decode()
            out = ''.join(x[0] for x in json.loads(data)[0] if x[0])
            parts = out.split(SEP.strip())
            if len(parts) == len(texts):
                return [p.strip() for p in parts]
        except Exception as e:
            print('translate batch failed', str(e)[:80], file=sys.stderr, flush=True)
        time.sleep(1 + attempt * 2)
    return [None] * len(texts)


def translate_many(strings, lang):
    todo = [s for s in strings if s not in STORE]
    for i in range(0, len(todo), 20):
        chunk = todo[i:i + 20]
        while chunk:
            cur, size = [], 0
            while chunk and size + len(chunk[0]) < BATCH:
                cur.append(chunk.pop(0)); size += len(cur[-1]) + len(SEP)
            prot, phs = zip(*(protect(s) for s in cur))
            out = translate_batch(list(prot), lang)
            for s, ph, t in zip(cur, phs, out):
                if t:
                    STORE[s] = restore(t, ph)
                else:
                    STORE[s] = s
            save_store(lang)
            print(lang, 'translated', len(STORE), 'of', len(strings), flush=True)
            time.sleep(0.25)


def tr(s, lang):
    if not isinstance(s, str) or not s.strip() or len(re.findall(r'[A-Za-z]', s)) < 2:
        return s
    return STORE.get(s, s)


class Collector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.skip = 0
        self.strings = []

    def handle_starttag(self, tag, attrs):
        if tag in SKIP: self.skip += 1
        for k, v in attrs:
            if v and k in ('alt', 'aria-label', 'title', 'placeholder'):
                self.strings.append(v)

    def handle_startendtag(self, tag, attrs):
        for k, v in attrs:
            if v and k in ('alt', 'aria-label', 'title', 'placeholder'):
                self.strings.append(v)

    def handle_endtag(self, tag):
        if tag in SKIP and self.skip: self.skip -= 1

    def handle_data(self, data):
        if not self.skip and data.strip():
            self.strings.append(data)


class Localizer(HTMLParser):
    def __init__(self, lang, en, links):
        super().__init__(convert_charrefs=False)
        self.lang, self.en, self.links = lang, en, links
        self.out = []
        self.skip = 0

    def handle_decl(self, decl): self.out.append(f'<!{decl}>')
    def handle_comment(self, data): self.out.append(f'<!--{data}-->')
    def handle_entityref(self, name): self.out.append(f'&{name};')
    def handle_charref(self, name): self.out.append(f'&#{name};')

    def handle_starttag(self, tag, attrs):
        if tag in SKIP: self.skip += 1
        self.out.append(self.tag(tag, attrs, False))

    def handle_startendtag(self, tag, attrs):
        self.out.append(self.tag(tag, attrs, True))

    def handle_endtag(self, tag):
        if tag in SKIP and self.skip: self.skip -= 1
        self.out.append(f'</{tag}>')

    def handle_data(self, data):
        if self.skip or not data.strip():
            self.out.append(data)
        else:
            self.out.append(html.escape(tr(data, self.lang), quote=False))

    def tag(self, tag, attrs, void):
        bits = []
        for k, v in attrs:
            if v is None:
                bits.append(f' {k}')
                continue
            if k == 'href' and v.startswith('/') and not v.startswith('//'):
                base = v.split('#', 1)[0].split('?', 1)[0]
                if base in self.links:
                    v = self.links[base] + (('#' + v.split('#', 1)[1]) if '#' in v else '')
            elif k in ('alt', 'aria-label', 'title', 'placeholder'):
                v = tr(v, self.lang)
            bits.append(f' {k}="{html.escape(v, quote=True)}"')
        return f'<{tag}{"".join(bits)}{" /" if void else ""}>'

    def result(self):
        return ''.join(self.out)


_ABBR = ('e.g.', 'i.e.', 'vs.', 'U.S.', 'Inc.', 'Ltd.', 'approx.', 'etc.', 'No.', 'St.', 'Dr.', 'B.V.', 'Co.', 'v.', 'Corp.')


def split_sentences(text):
    """Same rule as build.py's chunk(): a string collected here is never cut by a <strong> or link."""
    parts = re.split(r'(?<=[.!?])\s+(?=[A-Z0-9"\'(\[*])', ' '.join(str(text).split()))
    out = []
    for x in parts:
        if out and out[-1].endswith(_ABBR):
            out[-1] += ' ' + x
        else:
            out.append(x)
    return out


def collect_page(en, with_segments=True):
    h = open(en_file(en), encoding='utf-8').read()
    c = Collector(); c.feed(h)
    vals = list(c.strings)
    for m in re.findall(r'<title>(.*?)</title>', h, re.S):
        vals.append(html.unescape(m))
    for m in re.findall(r'<meta (?:name="description"|property="og:(?:title|description)") content="([^"]*)"', h):
        vals.append(html.unescape(m))
    vals = [v for v in vals if v and v.strip()]
    # A data paragraph is rendered as chunk() segments of two sentences; translate each segment,
    # not only the full paragraph, or the segments of long paragraphs stay English on the twin.
    for v in (list(vals) if with_segments else []):
        sents = split_sentences(v)
        if len(sents) > 2:
            vals += [' '.join(sents[i:i + 2]) for i in range(0, len(sents), 2)]
    return list(dict.fromkeys(vals))


def localize(en, lang, links):
    h = open(en_file(en), encoding='utf-8').read()
    loc = local_url(en, lang)
    h = re.sub(r'<span class="lang-switch">.*?</span>', '', h, flags=re.S)
    h = h.replace('<html lang="en">', f'<html lang="{lang}">')
    h = re.sub(r'<link rel="canonical" href="[^"]*">', f'<link rel="canonical" href="{DOMAIN}{loc}">', h, count=1)
    h = re.sub(r'<title>(.*?)</title>', lambda m: f'<title>{html.escape(tr(html.unescape(m.group(1)), lang))}</title>', h, count=1, flags=re.S)
    h = re.sub(r'(<meta name="description" content=")([^"]*)(">)',
               lambda m: m.group(1) + html.escape(tr(html.unescape(m.group(2)), lang), quote=True) + m.group(3), h, count=1)
    h = re.sub(r'(<meta property="og:title" content=")([^"]*)(">)',
               lambda m: m.group(1) + html.escape(tr(html.unescape(m.group(2)), lang), quote=True) + m.group(3), h, count=1)
    h = re.sub(r'(<meta property="og:description" content=")([^"]*)(">)',
               lambda m: m.group(1) + html.escape(tr(html.unescape(m.group(2)), lang), quote=True) + m.group(3), h, count=1)
    h = h.replace(f'<meta property="og:url" content="{DOMAIN}{en}">', f'<meta property="og:url" content="{DOMAIN}{loc}">')
    versions = {'en': en, 'nl': local_url(en, 'nl'), 'de': local_url(en, 'de')}
    alts = ''.join(f'<link rel="alternate" hreflang="{l}" href="{DOMAIN}{u}">\n' for l, u in versions.items())
    alts += f'<link rel="alternate" hreflang="x-default" href="{DOMAIN}{en}">\n'
    alts += f'<meta property="og:locale" content="{LOCALE[lang]}">' + ''.join(
        f'<meta property="og:locale:alternate" content="{LOCALE[l]}">' for l in ('en', 'nl', 'de') if l != lang)
    h = h.replace('</head>', alts + '\n</head>', 1)
    p = Localizer(lang, en, links)
    p.feed(h)
    h = p.result()
    switcher = '<span class="lang-switch">' + ''.join(
        f'<a href="{versions[l]}"{ " aria-current=\"true\"" if l == lang else ""}>{l.upper()}</a>' for l in ('en', 'nl', 'de')) + '</span>'
    h = re.sub(r'(<nav class="nav"[^>]*>.*?)(</nav>)', lambda m: m.group(1) + switcher + m.group(2), h, count=1, flags=re.S)
    h = re.sub(r'(<nav class="mobile-nav"[^>]*>.*?)(</nav>)', lambda m: m.group(1) + switcher + m.group(2), h, count=1, flags=re.S)
    return h


def write_pages(lang):
    links_l = {en: local_url(en, lang) for en in PLAN}
    for en in PLAN:
        h = localize(en, lang, links_l)
        out = local_url(en, lang)
        path = os.path.join(ROOT, out.strip('/'), 'index.html') if out.endswith('/') else os.path.join(ROOT, out.strip('/') + '.html')
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, 'w', encoding='utf-8').write(h)


def load_store(lang):
    p = os.path.join(D, lang, 'strings.json')
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}


def save_store(lang):
    os.makedirs(os.path.join(D, lang), exist_ok=True)
    json.dump(STORE, open(os.path.join(D, lang, 'strings.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def revealed(lang):
    p = os.path.join(D, 'i18n-drip.json')
    if not os.path.exists(p):
        return list(PLAN)
    try:
        state = json.load(open(p, encoding='utf-8'))
        return [u for u in state.get(lang, {}).get('revealed', []) if u in PLAN]
    except Exception:
        return list(PLAN)


def sitemaps():
    for lang in LANGS:
        rows = []
        for en in revealed(lang):
            loc = local_url(en, lang)
            versions = {'en': en, 'nl': local_url(en, 'nl'), 'de': local_url(en, 'de')}
            alts = ''.join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{DOMAIN}{u}"/>' for l, u in versions.items())
            alts += f'<xhtml:link rel="alternate" hreflang="x-default" href="{DOMAIN}{en}"/>'
            rows.append(f'<url><loc>{DOMAIN}{loc}</loc><lastmod>2026-12-03</lastmod>{alts}</url>')
        xml = ('<?xml version="1.0" encoding="UTF-8"?>\n'
               '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
               + '\n'.join(rows) + '\n</urlset>\n')
        open(os.path.join(ROOT, f'sitemap-{lang}.xml'), 'w', encoding='utf-8').write(xml)
    rb = os.path.join(ROOT, 'robots.txt')
    if os.path.exists(rb):
        s = open(rb, encoding='utf-8').read()
        for l in LANGS:
            line = f'Sitemap: {DOMAIN}/sitemap-{l}.xml'
            if line not in s:
                s = s.rstrip() + '\n' + line + '\n'
        open(rb, 'w', encoding='utf-8').write(s)


def main():
    global STORE
    if '--sitemaps-only' in sys.argv:
        sitemaps(); print('sitemaps written'); return
    allv = []
    for en in PLAN:
        allv += collect_page(en, with_segments=False)
    allv = list(dict.fromkeys(allv))
    for lang in LANGS:
        STORE = load_store(lang)
        print(lang, 'strings', len(allv), 'missing', len([s for s in allv if s not in STORE]), flush=True)
        translate_many(allv, lang)
        STORE.update(OVERRIDE.get(lang, {}))
        save_store(lang)
        write_pages(lang)
    sitemaps()
    print('done: 50 pages per language, sitemaps written')


if __name__ == '__main__':
    main()
