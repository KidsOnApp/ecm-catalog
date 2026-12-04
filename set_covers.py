#!/usr/bin/env python3
"""
set_covers.py
-------------
Imposta a mano la copertina di alcuni dischi, da fonti gia' verificate a occhio.

Formato (separati da punto e virgola):
    "ECM 1083=itunes:1443794125; ECM 1726=caa:<id release MusicBrainz>;
     ECM 1508=deezer:6450738; ECM 1234=url:https://..."

  itunes:<collectionId>   copertina 1200x1200 dall'iTunes Store
  caa:<release mbid>      immagine frontale dal Cover Art Archive (1200 px)
  deezer:<album id>       copertina 1000x1000 da Deezer
  url:<indirizzo>         immagine qualsiasi

Per ogni disco: scarica l'immagine, la carica in Storage come <catalogo>_fix.jpg,
crea la miniatura (covers/thumbs/), aggiorna cover_url e cover_ok.
Per default e' una simulazione; con --apply scrive.

Uso:  python set_covers.py --spec "..." [--apply]
Env:  SUPABASE_URL, SUPABASE_SERVICE_KEY
"""
import argparse, io, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from PIL import Image

UA = 'NordicgrundCatalog/1.0 (+https://nordicgrund.com)'
URL = (os.environ.get('SUPABASE_URL') or '').strip().rstrip('/')
KEY = (os.environ.get('SUPABASE_SERVICE_KEY') or '').strip()


def http(url, data=None, headers=None, method=None, raw=False):
    h = {'User-Agent': UA}
    h.update(headers or {})
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h, method=method), timeout=60) as r:
                b = r.read()
                return b if raw else (json.loads(b) if b else True)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < 3:
                time.sleep(4 * (i + 1)); continue
            print(f'    [HTTP {e.code}] {url[:90]}', flush=True)
            return None
        except Exception as e:
            if i < 3:
                time.sleep(3); continue
            print(f'    [errore] {e}', flush=True)
            return None


def image_url(src):
    kind, _, ref = src.partition(':')
    kind, ref = kind.strip().lower(), ref.strip()
    if kind == 'itunes':
        # alcuni album esistono solo in certi negozi nazionali: prova piu' paesi
        for country in ('', 'it', 'de', 'gb', 'fr'):
            extra = f'&country={country}' if country else ''
            d = http(f'https://itunes.apple.com/lookup?id={urllib.parse.quote(ref)}&entity=album{extra}')
            for r in (d or {}).get('results') or []:
                if r.get('artworkUrl100'):
                    return r['artworkUrl100'].replace('100x100bb', '1200x1200bb'), f"{r.get('artistName')} - {r.get('collectionName')} | {r.get('copyright')}"
        return None, None
    if kind == 'caa':
        return f'https://coverartarchive.org/release/{ref}/front-1200', 'Cover Art Archive'
    if kind == 'deezer':
        d = http(f'https://api.deezer.com/album/{urllib.parse.quote(ref)}')
        if d and d.get('cover_xl'):
            return d['cover_xl'], f"{(d.get('artist') or {}).get('name')} - {d.get('title')} | {d.get('label')}"
        return None, None
    if kind == 'url':
        return ref, 'url'
    return None, None


def sb(method, path, body=None, extra=None, raw_body=None, ctype='application/json'):
    h = {'apikey': KEY, 'Authorization': f'Bearer {KEY}', 'Content-Type': ctype}
    h.update(extra or {})
    data = raw_body if raw_body is not None else (json.dumps(body).encode() if body is not None else None)
    return http(URL + path, data=data, headers=h, method=method)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--spec', required=True)
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    if not URL or not KEY:
        sys.exit('ERRORE: servono SUPABASE_URL e SUPABASE_SERVICE_KEY')
    items = [x.strip() for x in a.spec.split(';') if '=' in x]
    print(f'{len(items)} copertine. Modalita: {"APPLICA" if a.apply else "SIMULAZIONE"}', flush=True)
    ok = 0
    for it in items:
        cat, _, src = it.partition('=')
        cat = cat.strip()
        rows = sb('GET', f'/rest/v1/albums?select=id,catalog,title&catalog=eq.{urllib.parse.quote(cat)}')
        if not rows:
            print(f'NON TROVATO {cat}', flush=True); continue
        al = rows[0]
        url, info = image_url(src)
        if not url:
            print(f'NESSUNA IMMAGINE {cat} ({src})', flush=True); continue
        img = http(url, raw=True)
        if not img or len(img) < 5000:
            print(f'IMG KO {cat} {url[:80]}', flush=True); continue
        try:
            im = Image.open(io.BytesIO(img)).convert('RGB')
        except Exception as e:
            print(f'IMG non valida {cat}: {e}', flush=True); continue
        buf = io.BytesIO(); im.save(buf, 'JPEG', quality=88, optimize=True)
        full = buf.getvalue()
        im.thumbnail((300, 300), Image.LANCZOS)
        tb = io.BytesIO(); im.save(tb, 'JPEG', quality=72, optimize=True, progressive=True)
        name = re.sub(r'\W+', '_', cat).strip('_') + '_fix.jpg'
        print(f'OK {cat:<13} {al["title"][:40]:<40} {im.size} {len(full)//1024} KB <- {info}', flush=True)
        if not a.apply:
            continue
        r1 = sb('POST', f'/storage/v1/object/covers/{name}', None, {'x-upsert': 'true'}, raw_body=full, ctype='image/jpeg')
        r2 = sb('POST', f'/storage/v1/object/covers/thumbs/{name}', None, {'x-upsert': 'true'}, raw_body=tb.getvalue(), ctype='image/jpeg')
        if r1 is None or r2 is None:
            print('    [errore] Storage', flush=True); continue
        r3 = sb('PATCH', f'/rest/v1/albums?id=eq.{urllib.parse.quote(al["id"])}',
                {'cover_url': f'{URL}/storage/v1/object/public/covers/{name}', 'cover_ok': True}, {'Prefer': 'return=minimal'})
        if r3 is not None:
            ok += 1
    print(f'\nRIEPILOGO: {ok} copertine aggiornate' if a.apply else '\nSimulazione: nulla scritto', flush=True)


if __name__ == '__main__':
    main()
