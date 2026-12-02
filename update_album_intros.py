#!/usr/bin/env python3
"""
update_album_intros.py
----------------------
Per ogni disco del catalogo cerca la voce Wikipedia dell'album e salva nella colonna
`wiki` (jsonb) della tabella `albums` l'introduzione della voce in inglese, italiano,
francese, tedesco e spagnolo, con il link alla pagina (per l'attribuzione CC BY-SA):

    {"en": {"text": "...", "url": "https://en.wikipedia.org/wiki/..."}, "it": {...}}

Come trova la voce: interroga Wikidata per gli album dell'etichetta ECM Records e per
quelli collegati agli ID MusicBrainz del catalogo, poi li abbina ai dischi
  1) per ID MusicBrainz del release group,
  2) per numero di catalogo,
  3) per titolo + artista (solo se l'abbinamento e' unico).

Per default e' una simulazione; con --apply scrive su Supabase.
Uso:  python update_album_intros.py [--apply] [--only "ECM 1064/65;ECM 2880"]
Env:  SUPABASE_URL, SUPABASE_SERVICE_KEY
"""
import argparse, json, os, re, sys, time, unicodedata
import urllib.error, urllib.parse, urllib.request

UA = 'NordicgrundCatalog/1.0 (+https://nordicgrund.com)'
LANGS = ['en', 'it', 'fr', 'de', 'es']
ECM_QID = 'Q311439'          # ECM Records su Wikidata
ALBUM_QID = 'Q482994'        # album
URL = (os.environ.get('SUPABASE_URL') or '').strip().rstrip('/')
KEY = (os.environ.get('SUPABASE_SERVICE_KEY') or '').strip()
MAX_CHARS = 1500             # le introduzioni piu' lunghe vengono tagliate a fine frase


def http(url, data=None, headers=None, method=None, retries=4):
    h = {'User-Agent': UA}
    h.update(headers or {})
    for i in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=data, headers=h, method=method)
            with urllib.request.urlopen(req, timeout=90) as r:
                b = r.read()
                return json.loads(b) if b else True
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < retries:
                time.sleep(5 * (i + 1)); continue
            if e.code != 404:
                print(f'    [HTTP {e.code}] {url[:100]} {e.read()[:150]!r}', flush=True)
            return None
        except Exception as e:
            if i < retries:
                time.sleep(3); continue
            print(f'    [errore] {e}', flush=True)
            return None


def sb(method, path, body=None, extra=None):
    h = {'apikey': KEY, 'Authorization': f'Bearer {KEY}', 'Content-Type': 'application/json'}
    h.update(extra or {})
    data = json.dumps(body).encode() if body is not None else None
    return http(URL + path, data=data, headers=h, method=method)


def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', ' ', s).strip()


def norm_cat(s):
    m = re.search(r'(?i)ECM\s*(?:New\s*Series\s*)?(\d{3,4})', str(s or ''))
    return m.group(1) if m else None


def load_albums():
    out = []
    for off in range(0, 100000, 1000):
        b = sb('GET', f'/rest/v1/albums?select=id,catalog,title,artist,artist_list,rg_mbid,wiki&order=catalog&limit=1000&offset={off}')
        if not isinstance(b, list):
            sys.exit('ERRORE: impossibile leggere gli album (manca la colonna wiki? eseguire album_wiki.sql)')
        out += b
        if len(b) < 1000:
            return out


def wikidata_albums(rgs):
    """Album su Wikidata: etichetta ECM oppure ID MusicBrainz del catalogo."""
    vals = ' '.join(f'"{r}"' for r in rgs)
    langs = ', '.join(f'<https://{l}.wikipedia.org/>' for l in LANGS)
    q = f"""
SELECT ?item ?label ?rg ?cat ?perf ?tl ?site ?title WHERE {{
  {{ ?item wdt:P264 wd:{ECM_QID} . }} UNION {{ VALUES ?rg {{ {vals} }} ?item wdt:P436 ?rg . }}
  ?sl schema:about ?item ; schema:isPartOf ?site ; schema:name ?title . FILTER(?site IN ({langs}))
  OPTIONAL {{ ?item rdfs:label ?label . FILTER(lang(?label) = 'en') }}
  OPTIONAL {{ ?item wdt:P436 ?rg . }}
  OPTIONAL {{ ?item wdt:P528 ?cat . }}
  OPTIONAL {{ ?item wdt:P175 ?p . ?p rdfs:label ?perf . FILTER(lang(?perf) = 'en') }}
  OPTIONAL {{ ?item wdt:P31 ?t . ?t rdfs:label ?tl . FILTER(lang(?tl) = 'en') }}
}}"""
    d = http('https://query.wikidata.org/sparql?format=json',
             data=urllib.parse.urlencode({'query': q}).encode(),
             headers={'Content-Type': 'application/x-www-form-urlencoded', 'Accept': 'application/sparql-results+json'})
    if not d:
        sys.exit('ERRORE: Wikidata non risponde')
    items = {}
    for b in d['results']['bindings']:
        qid = b['item']['value'].rsplit('/', 1)[-1]
        it = items.setdefault(qid, {'qid': qid, 'label': b.get('label', {}).get('value', ''),
                                    'rg': set(), 'cat': set(), 'perf': set(), 'types': set(), 'sites': {}})
        if 'rg' in b: it['rg'].add(b['rg']['value'])
        if 'cat' in b: it['cat'].add(b['cat']['value'])
        if 'perf' in b: it['perf'].add(b['perf']['value'])
        if 'tl' in b: it['types'].add(b['tl']['value'].lower())
        if 'site' in b and 'title' in b:
            lang = re.match(r'https://(\w+)\.wikipedia', b['site']['value']).group(1)
            it['sites'][lang] = b['title']['value']
    # solo album (le voci di musicisti e gruppi hanno anch'esse l'etichetta ECM)
    def is_album(it):
        return bool(it['rg']) or any(re.search(r'album|recording|compilation|\bep\b|soundtrack', t) for t in it['types'])
    return [it for it in items.values() if it['sites'] and is_album(it)]


def match(albums, items):
    by_rg, by_cat, by_title = {}, {}, {}
    for it in items:
        for r in it['rg']:
            by_rg.setdefault(r, []).append(it)
        for c in it['cat']:
            n = norm_cat(c)
            if n:
                by_cat.setdefault(n, []).append(it)
        by_title.setdefault(norm(it['label']), []).append(it)
    out = {}
    for a in albums:
        cands, how = by_rg.get(a.get('rg_mbid') or '', []), 'rg'
        if len(cands) != 1:
            n = norm_cat(a['catalog'])
            c2 = by_cat.get(n, []) if n else []
            if len(c2) == 1:
                cands, how = c2, 'cat'
        if len(cands) != 1:
            c3 = by_title.get(norm(a['title']), [])
            artists = {norm(x) for x in (a.get('artist_list') or [a.get('artist')]) if x}
            c3 = [it for it in c3 if not it['perf'] or artists & {norm(p) for p in it['perf']}]
            if len(c3) == 1:
                cands, how = c3, 'title'
        if len(cands) == 1:
            out[a['id']] = (cands[0], how)
    return out


def intro(lang, title):
    q = urllib.parse.urlencode({'action': 'query', 'format': 'json', 'redirects': 1, 'prop': 'extracts',
                                'exintro': 1, 'explaintext': 1, 'titles': title})
    time.sleep(0.2)
    d = http(f'https://{lang}.wikipedia.org/w/api.php?{q}')
    for p in (((d or {}).get('query') or {}).get('pages') or {}).values():
        ex = re.sub(r'\n{2,}', '\n', (p.get('extract') or '').strip())
        if ex and 'missing' not in p and len(ex) > 60:
            if len(ex) > MAX_CHARS:
                cut = ex[:MAX_CHARS]
                ex = cut[:max(cut.rfind('. '), cut.rfind('.\n')) + 1] or cut
            return {'text': ex, 'url': f'https://{lang}.wikipedia.org/wiki/' + urllib.parse.quote(p['title'].replace(' ', '_'))}
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--only', default='')
    a = ap.parse_args()
    if not URL or not KEY:
        sys.exit('ERRORE: servono SUPABASE_URL e SUPABASE_SERVICE_KEY')
    albums = load_albums()
    if a.only:
        want = {x.strip().upper() for x in a.only.split(';') if x.strip()}
        albums = [x for x in albums if x['catalog'].upper() in want]
    print(f'{len(albums)} dischi', flush=True)
    items = wikidata_albums(sorted({x['rg_mbid'] for x in albums if x.get('rg_mbid')}))
    print(f'{len(items)} album con voce Wikipedia su Wikidata', flush=True)
    m = match(albums, items)
    print(f'{len(m)} dischi abbinati', flush=True)
    stats = {'rg': 0, 'cat': 0, 'title': 0}
    written = 0
    for alb in albums:
        if alb['id'] not in m:
            continue
        it, how = m[alb['id']]
        stats[how] += 1
        wiki = {}
        for lang in LANGS:
            if lang in it['sites']:
                r = intro(lang, it['sites'][lang])
                if r:
                    wiki[lang] = r
        if not wiki:
            continue
        print(f"  {alb['catalog']:<14} {alb['title'][:40]:<40} [{how}] {','.join(wiki)}", flush=True)
        if a.apply and wiki != (alb.get('wiki') or None):
            r = sb('PATCH', f"/rest/v1/albums?id=eq.{urllib.parse.quote(alb['id'])}", {'wiki': wiki},
                   {'Prefer': 'return=minimal'})
            if r is not None:
                written += 1
    print(f'\nRIEPILOGO: abbinati {len(m)} (per ID MusicBrainz {stats["rg"]}, catalogo {stats["cat"]}, titolo {stats["title"]}); '
          + (f'scritti {written}' if a.apply else 'simulazione, nulla scritto'), flush=True)


if __name__ == '__main__':
    main()
