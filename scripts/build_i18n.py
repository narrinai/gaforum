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


LANG_NAMES = {'en': 'English', 'nl': 'Nederlands', 'de': 'Deutsch'}


def lang_dropdown(versions, lang):
    """One language control instead of loose EN/NL/DE links (Seb, 23 Dec 2026)."""
    label = {'en': 'Language', 'nl': 'Taal', 'de': 'Sprache'}[lang]
    items = ''.join(f'<a href="{u}" hreflang="{l}" lang="{l}" translate="no" title="{LANG_NAMES[l]}">{l.upper()}<span>{LANG_NAMES[l]}</span></a>'
                    for l, u in versions.items() if l != lang)
    return (f'<details class="nav-lang-select" translate="no"><summary aria-label="{label}" title="{LANG_NAMES[lang]}">{lang.upper()}</summary>'
            f'<div class="nav-lang-menu">{items}</div></details>')



def localize(en, lang, links):
    h = open(en_file(en), encoding='utf-8').read()
    loc = local_url(en, lang)
    h = re.sub(r'<details class="nav-lang-select"[^>]*>.*?</details>', '', h, flags=re.S)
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
    h = h.replace('data-src="/data/quiz-en.json"', f'data-src="/data/quiz-{lang}.json"')
    p = Localizer(lang, en, links)
    p.feed(h)
    h = p.result()
    switcher = lang_dropdown(versions, lang)
    h = re.sub(r'(<nav class="nav"[^>]*>.*?)(</nav>)', lambda m: m.group(1) + switcher + m.group(2), h, count=1, flags=re.S)
    h = re.sub(r'(<nav class="mobile-nav"[^>]*>.*?)(</nav>)', lambda m: m.group(1) + switcher + m.group(2), h, count=1, flags=re.S)
    return h


# Tool finder on the home page (Seb, 15 Dec 2026): hand-written NL (je/jij) and DE (Sie) strings for the quiz UI.
# Only the strings in the quiz HTML on the home page go into the translation store; the rest is used for
# data/quiz-<lang>.json only, so short shared strings ("Free plan", "Open source") keep their page translations.
QUIZ_UI = {
    'nl': {
        'Which tool fits your game, stream or event?': 'Welke tool past bij je game, stream of event?',
        'Five short questions. You get the tools that fit your situation, not simply the highest scores, with links to the reviews, rankings, guides and comparisons.':
            'Vijf korte vragen. Je krijgt de tools die bij jouw situatie passen, niet simpelweg de hoogste scores, met links naar de reviews, rankings, gidsen en vergelijkingen.',
        'Question 1 of 5': 'Vraag 1 van 5', 'Question {i} of {n}': 'Vraag {i} van {n}',
        'What are you working on?': 'Waar werk je aan?', 'Which job comes closest?': 'Welke taak komt het dichtst in de buurt?',
        'Who will use it?': 'Wie gaat het gebruiken?', 'What is your budget?': 'Wat is je budget?', 'What matters most to you?': 'Wat vind je het belangrijkst?',
        'Build the game': 'De game bouwen', 'Engines, art, audio, version control, builds': 'Engines, art, audio, versiebeheer, builds',
        'Run an online game': 'Een online game draaien', 'Backends, servers, netcode, anti-cheat, LiveOps': 'Backends, servers, netcode, anti-cheat, LiveOps',
        'Test, measure and support': 'Testen, meten en ondersteunen', 'QA, playtests, analytics, localization, player care': 'QA, playtests, analytics, lokalisatie, spelerssupport',
        'Publish, market and earn': 'Uitgeven, promoten en verdienen', 'Publishing, user acquisition, ads, web shops': 'Publishing, user acquisition, advertenties, webshops',
        'Players, mods and community': 'Spelers, mods en community', 'Discord, modding, launchers, cloud play, PC tuning': 'Discord, modding, launchers, cloudgaming, pc-tuning',
        'Stream as a creator': 'Streamen als creator', 'Broadcast software, overlays, bots, VTubing, tips': 'Streamingsoftware, overlays, bots, VTubing, donaties',
        'Company video and events': 'Bedrijfsvideo en events', 'Enterprise streams, webinars, hosting, live production': 'Zakelijke streams, webinars, hosting, liveproductie',
        'Run esports': 'Esports organiseren', 'Tournaments, teams, coaching, data, broadcasts': 'Toernooien, teams, coaching, data, uitzendingen',
        'Not sure yet': 'Weet ik nog niet', 'Show the best tools across this whole area': 'Toon de beste tools uit dit hele gebied',
        'Just me': 'Alleen ik', 'A solo developer, creator or organizer': 'Een solo-ontwikkelaar, creator of organisator',
        'A small team': 'Een klein team', 'An indie studio, a small crew or a club': 'Een indiestudio, een kleine crew of een club',
        'A studio, league or company': 'Een studio, competitie of bedrijf', 'More people, more players or more viewers': 'Meer mensen, meer spelers of meer kijkers',
        'Free only': 'Alleen gratis', 'A free plan or open source': 'Een gratis plan of open source',
        'Free to try, then pay': 'Eerst proberen, dan betalen', 'A free plan or a free trial first': 'Eerst een gratis plan of proefperiode',
        'Budget is not the issue': 'Budget is geen probleem', 'Paid plans are fine': 'Betaalde plannen zijn prima',
        'Quick to set up': 'Snel opgezet', 'Good results without a long learning curve': 'Goede resultaten zonder lange leercurve',
        'Depth and control': 'Diepgang en controle', 'APIs, SDKs, scripting and custom setups': "API's, SDK's, scripting en maatwerk",
        'Scale and reliability': 'Schaal en betrouwbaarheid', 'Uptime, latency, security and growth': 'Uptime, latency, beveiliging en groei',
        'Open source': 'Open source', 'Own the code and self-host if needed': 'De code in eigen hand, zelf hosten als het moet',
        'Your best matches': 'Jouw beste matches',
        'Picked from our rankings for your answers. The order follows each ranking and the plan and feature data the vendor documents.':
            'Gekozen uit onze rankings op basis van je antwoorden. De volgorde volgt elke ranking en de plan- en functiegegevens die de leverancier documenteert.',
        '#{r} in {c}': '#{r} in {c}', 'Free plan': 'Gratis plan', 'Free trial': 'Gratis proefperiode',
        'View the tool': 'Bekijk de tool', 'Full ranking': 'Volledige ranking', 'Guides for this job': 'Gidsen voor deze taak',
        'Back': 'Terug', 'Start again': 'Opnieuw beginnen',
        'No free option fits every answer, so the closest matches are shown.': 'Geen gratis optie past bij al je antwoorden, daarom zie je de beste benaderingen.',
    },
    'de': {
        'Which tool fits your game, stream or event?': 'Welches Tool passt zu Ihrem Spiel, Stream oder Event?',
        'Five short questions. You get the tools that fit your situation, not simply the highest scores, with links to the reviews, rankings, guides and comparisons.':
            'Fünf kurze Fragen. Sie erhalten die Tools, die zu Ihrer Situation passen, nicht einfach die höchsten Punktzahlen, mit Links zu Testberichten, Rankings, Ratgebern und Vergleichen.',
        'Question 1 of 5': 'Frage 1 von 5', 'Question {i} of {n}': 'Frage {i} von {n}',
        'What are you working on?': 'Woran arbeiten Sie?', 'Which job comes closest?': 'Welche Aufgabe passt am besten?',
        'Who will use it?': 'Wer wird es nutzen?', 'What is your budget?': 'Wie hoch ist Ihr Budget?', 'What matters most to you?': 'Was ist Ihnen am wichtigsten?',
        'Build the game': 'Das Spiel entwickeln', 'Engines, art, audio, version control, builds': 'Engines, Grafik, Audio, Versionskontrolle, Builds',
        'Run an online game': 'Ein Online-Spiel betreiben', 'Backends, servers, netcode, anti-cheat, LiveOps': 'Backends, Server, Netcode, Anti-Cheat, LiveOps',
        'Test, measure and support': 'Testen, messen und betreuen', 'QA, playtests, analytics, localization, player care': 'QA, Playtests, Analytics, Lokalisierung, Spielersupport',
        'Publish, market and earn': 'Veröffentlichen, vermarkten und verdienen', 'Publishing, user acquisition, ads, web shops': 'Publishing, Nutzerakquise, Werbung, Webshops',
        'Players, mods and community': 'Spieler, Mods und Community', 'Discord, modding, launchers, cloud play, PC tuning': 'Discord, Modding, Launcher, Cloud-Gaming, PC-Tuning',
        'Stream as a creator': 'Als Creator streamen', 'Broadcast software, overlays, bots, VTubing, tips': 'Streaming-Software, Overlays, Bots, VTubing, Spenden',
        'Company video and events': 'Unternehmensvideo und Events', 'Enterprise streams, webinars, hosting, live production': 'Business-Streams, Webinare, Hosting, Live-Produktion',
        'Run esports': 'Esports organisieren', 'Tournaments, teams, coaching, data, broadcasts': 'Turniere, Teams, Coaching, Daten, Übertragungen',
        'Not sure yet': 'Noch unsicher', 'Show the best tools across this whole area': 'Die besten Tools aus dem ganzen Bereich zeigen',
        'Just me': 'Nur ich', 'A solo developer, creator or organizer': 'Solo-Entwickler, Creator oder Veranstalter',
        'A small team': 'Ein kleines Team', 'An indie studio, a small crew or a club': 'Ein Indie-Studio, eine kleine Crew oder ein Verein',
        'A studio, league or company': 'Ein Studio, eine Liga oder ein Unternehmen', 'More people, more players or more viewers': 'Mehr Personen, mehr Spieler oder mehr Zuschauer',
        'Free only': 'Nur kostenlos', 'A free plan or open source': 'Ein Gratis-Tarif oder Open Source',
        'Free to try, then pay': 'Erst testen, dann zahlen', 'A free plan or a free trial first': 'Erst ein Gratis-Tarif oder eine Testphase',
        'Budget is not the issue': 'Das Budget ist nicht entscheidend', 'Paid plans are fine': 'Bezahlte Tarife sind in Ordnung',
        'Quick to set up': 'Schnell eingerichtet', 'Good results without a long learning curve': 'Gute Ergebnisse ohne lange Einarbeitung',
        'Depth and control': 'Tiefe und Kontrolle', 'APIs, SDKs, scripting and custom setups': 'APIs, SDKs, Scripting und individuelle Setups',
        'Scale and reliability': 'Skalierung und Zuverlässigkeit', 'Uptime, latency, security and growth': 'Verfügbarkeit, Latenz, Sicherheit und Wachstum',
        'Open source': 'Open Source', 'Own the code and self-host if needed': 'Code in eigener Hand, bei Bedarf selbst hosten',
        'Your best matches': 'Ihre besten Treffer',
        'Picked from our rankings for your answers. The order follows each ranking and the plan and feature data the vendor documents.':
            'Aus unseren Rankings passend zu Ihren Antworten ausgewählt. Die Reihenfolge folgt dem jeweiligen Ranking und den Tarif- und Funktionsangaben des Anbieters.',
        '#{r} in {c}': 'Platz {r} in {c}', 'Free plan': 'Gratis-Tarif', 'Free trial': 'Kostenlose Testphase',
        'View the tool': 'Zum Tool', 'Full ranking': 'Vollständiges Ranking', 'Guides for this job': 'Ratgeber zu dieser Aufgabe',
        'Back': 'Zurück', 'Start again': 'Neu starten',
        'No free option fits every answer, so the closest matches are shown.': 'Keine kostenlose Option passt zu allen Antworten, daher zeigen wir die nächstbesten Treffer.',
    },
}
QUIZ_HTML_KEYS = ['Which tool fits your game, stream or event?',
                  'Five short questions. You get the tools that fit your situation, not simply the highest scores, with links to the reviews, rankings, guides and comparisons.',
                  'Question 1 of 5', 'What are you working on?', 'Build the game', 'Engines, art, audio, version control, builds', 'Run an online game',
                  'Backends, servers, netcode, anti-cheat, LiveOps', 'Test, measure and support', 'QA, playtests, analytics, localization, player care',
                  'Publish, market and earn', 'Publishing, user acquisition, ads, web shops', 'Players, mods and community',
                  'Discord, modding, launchers, cloud play, PC tuning', 'Stream as a creator', 'Broadcast software, overlays, bots, VTubing, tips',
                  'Company video and events', 'Enterprise streams, webinars, hosting, live production', 'Run esports', 'Tournaments, teams, coaching, data, broadcasts']
QUIZ_EN = os.path.join(D, 'quiz-en.json')


def quiz_en():
    return json.load(open(QUIZ_EN, encoding='utf-8')) if os.path.exists(QUIZ_EN) else None


def quiz_strings(q):
    """Data strings in the quiz (ranking titles, taglines, guide titles) that go through the translation store."""
    out = []
    for g in q['goals']:
        for c in g['cats']:
            out.append(c['tt'])
            out += [gd['t'] for gd in c['g']]
            out += [t['tg'] for t in c['tools'] if t.get('tg')]
    return list(dict.fromkeys(out))


def write_quiz(lang, q):
    ui = QUIZ_UI[lang]
    links = {en: local_url(en, lang) for en in PLAN}

    def u(x):
        base, _, frag = x.partition('#')
        return links.get(base, base) + ('#' + frag if frag else '')

    def s(x):
        if isinstance(x, list):
            return [s(y) for y in x]
        missing = x not in ui
        if missing:
            sys.exit(f'QUIZ: no {lang} string for {x!r} (add it to QUIZ_UI in scripts/build_i18n.py)')
        return ui[x]

    def cat_label(c):
        t = tr(c['tt'], lang)
        if t == c['tt']:
            return c['n']
        t = re.sub(r'^(Beste|Best)\s+', '', t)
        return t[:1].upper() + t[1:]

    out = {k: s(v) for k, v in q.items() if k != 'goals'}
    out['goals'] = []
    for g in q['goals']:
        cats = []
        for c in g['cats']:
            tools = [{**t, 'tg': tr(t.get('tg', ''), lang), 'u': u(t['u']), 'c': [{'t': cp['t'], 'u': u(cp['u'])} for cp in t['c']]} for t in c['tools']]
            cats.append({**c, 'n': cat_label(c), 'u': u(c['u']), 'g': [{'t': tr(gd['t'], lang), 'u': u(gd['u'])} for gd in c['g']], 'tools': tools})
        out['goals'].append({**g, 'n': s(g['n']), 'd': s(g['d']), 'cats': cats})
    json.dump(out, open(os.path.join(D, f'quiz-{lang}.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))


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
        # All planned translated pages go into the language sitemap at once (Seb, 18 Dec 2026: no i18n sitemap drip on GA).
        for en in PLAN:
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
        allv += collect_page(en, with_segments=True)
    allv = list(dict.fromkeys(allv))
    quiz = quiz_en()
    for lang in LANGS:
        STORE = load_store(lang)
        STORE.update({k: QUIZ_UI[lang][k] for k in QUIZ_HTML_KEYS})
        todo = allv + [x for x in (quiz_strings(quiz) if quiz else []) if x not in allv]
        print(lang, 'strings', len(todo), 'missing', len([s for s in todo if s not in STORE]), flush=True)
        translate_many(todo, lang)
        STORE.update(OVERRIDE.get(lang, {}))
        save_store(lang)
        write_pages(lang)
        if quiz:
            write_quiz(lang, quiz)
    sitemaps()
    print('done: 50 pages per language, sitemaps written')


if __name__ == '__main__':
    main()
