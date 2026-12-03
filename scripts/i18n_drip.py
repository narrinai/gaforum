#!/usr/bin/env python3
"""Reveal existing translated GA Forum pages in the NL/DE sitemaps, a few per day.

    python3 scripts/i18n_drip.py [--per-day 3]

The translated pages are live as soon as they are built; this script controls when they enter
sitemap-nl.xml and sitemap-de.xml, so a large batch does not hit the search engines all at once.
State: data/i18n-drip.json. A page in `pending` moves to `revealed` at the configured rate.
"""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, 'data')
PLAN = json.load(open(os.path.join(D, 'i18n-plan.json'), encoding='utf-8'))['pages']
STATE = os.path.join(D, 'i18n-drip.json')
PER = 3
if '--per-day' in sys.argv:
    PER = int(sys.argv[sys.argv.index('--per-day') + 1])

state = json.load(open(STATE, encoding='utf-8')) if os.path.exists(STATE) else {}
for lang in ('nl', 'de'):
    s = state.setdefault(lang, {})
    s.setdefault('revealed', list(PLAN))
    s.setdefault('pending', [u for u in PLAN if u not in s['revealed']])
    moved = []
    while s['pending'] and len(moved) < PER:
        u = s['pending'].pop(0)
        if u in PLAN and u not in s['revealed']:
            s['revealed'].append(u)
            moved.append(u)
    print(lang, 'revealed', len(s['revealed']), 'pending', len(s['pending']), 'added', moved)
json.dump(state, open(STATE, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
subprocess.run([sys.executable, os.path.join(ROOT, 'scripts', 'build_i18n.py'), '--sitemaps-only'], check=False)
