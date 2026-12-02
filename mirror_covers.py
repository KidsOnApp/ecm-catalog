#!/usr/bin/env python3
"""
mirror_covers.py
----------------
Copia nel repository (cartella covers/ e covers/thumbs/) le copertine e le miniature
che stanno in Supabase Storage, cosi' il sito le serve da Cloudflare Pages senza
consumare il traffico di Supabase. Scarica solo i file che mancano (--force: tutti).
Il workflow poi fa commit e push della cartella.

Le copertine originali restano in Supabase: il sito le usa come ripiego.

Uso:  python mirror_covers.py [--force]
Env:  SUPABASE_URL, SUPABASE_SERVICE_KEY
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

URL = (os.environ.get('SUPABASE_URL') or '').strip().rstrip('/')
KEY = (os.environ.get('SUPABASE_SERVICE_KEY') or '').strip()
PUB = '/storage/v1/object/public/covers/'
OUT = 'covers'
FORCE = '--force' in sys.argv


def fetch(url, headers=None, retries=3):
    for i in range(retries + 1):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}), timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (404, 400):
                return None
            if i < retries:
                time.sleep(3 * (i + 1)); continue
            return None
        except Exception:
            if i < retries:
                time.sleep(3 * (i + 1)); continue
            return None


def names():
    h = {'apikey': KEY, 'Authorization': f'Bearer {KEY}'}
    out = set()
    for off in range(0, 100000, 1000):
        raw = fetch(f'{URL}/rest/v1/albums?select=cover_url&cover_url=not.is.null&order=id&limit=1000&offset={off}', h)
        if raw is None:
            sys.exit('ERRORE: impossibile leggere gli album')
        rows = json.loads(raw)
        for r in rows:
            u = r['cover_url'] or ''
            i = u.find(PUB)
            if i >= 0:
                n = urllib.parse.unquote(u[i + len(PUB):].split('?')[0])
                if n and '/' not in n and not n.startswith('.'):
                    out.add(n)
        if len(rows) < 1000:
            return sorted(out)


def copy(rel):
    dest = os.path.join(OUT, rel)
    if os.path.exists(dest) and not FORCE:
        return 'skip'
    data = fetch(URL + PUB + urllib.parse.quote(rel))
    if not data:
        return 'missing'
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, 'wb') as f:
        f.write(data)
    return 'ok'


def main():
    if not URL or not KEY:
        sys.exit('ERRORE: servono SUPABASE_URL e SUPABASE_SERVICE_KEY')
    ns = names()
    todo = ns + ['thumbs/' + n for n in ns]
    print(f'{len(ns)} copertine, {len(todo)} file', flush=True)
    stats = {}
    with ThreadPoolExecutor(8) as ex:
        for rel, res in zip(todo, ex.map(copy, todo)):
            stats[res] = stats.get(res, 0) + 1
            if res == 'missing':
                print(f'  manca: {rel}', flush=True)
    print(f'RIEPILOGO: {stats}', flush=True)


if __name__ == '__main__':
    main()
