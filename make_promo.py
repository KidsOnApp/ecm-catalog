#!/usr/bin/env python3
"""
make_promo.py
-------------
Registra un breve video promozionale del sito (vista telefono, tema "Grafite", testi in
inglese) fotogramma per fotogramma con Playwright e lo monta con ffmpeg:

    promo/nordicgrund-promo.mp4     1080x1350 (4:5), 24 fps, ~30 secondi
    promo/preview-*.jpg             alcuni fotogrammi di controllo

Uso:  python make_promo.py [--url https://nordicgrund.com]
Richiede: pip install playwright && playwright install --with-deps chromium; ffmpeg
"""
import argparse, asyncio, os, shutil, subprocess

W, H, FPS = 540, 675, 24          # viewport CSS; con device_scale_factor 2 -> 1080x1350
FR, OUT = 'frames', 'promo'
N = 0                              # contatore fotogrammi

OVERLAY_JS = r"""
(() => {
  if (document.getElementById('promo-style')) return;
  const st = document.createElement('style');
  st.id = 'promo-style';
  st.textContent = `
  #promo-cap{position:fixed;left:0;right:0;bottom:0;z-index:99999;padding:70px 26px 34px;pointer-events:none;
    background:linear-gradient(180deg,rgba(15,18,24,0),rgba(15,18,24,.88) 38%,rgba(15,18,24,.96));
    font-family:'Helvetica Neue',Helvetica,Arial,sans-serif;opacity:0}
  #promo-cap b{display:block;color:#fff;font-size:27px;line-height:1.18;font-weight:700;letter-spacing:-.01em}
  #promo-cap span{display:block;color:#b9c7da;font-size:15px;margin-top:8px;letter-spacing:.02em}
  #promo-card{position:fixed;inset:0;z-index:100000;display:flex;flex-direction:column;align-items:center;justify-content:center;
    gap:14px;text-align:center;background:radial-gradient(120% 90% at 50% 30%,#243248 0%,#1b1c1f 70%);
    font-family:'Helvetica Neue',Helvetica,Arial,sans-serif;opacity:0;pointer-events:none;padding:30px}
  #promo-card img{width:120px;height:120px;border-radius:26px;box-shadow:0 14px 40px rgba(0,0,0,.6)}
  #promo-card .t{color:#fff;font-size:30px;letter-spacing:.22em;font-weight:600;margin-top:10px}
  #promo-card .s{color:#d7dde6;font-size:19px;line-height:1.35;max-width:420px}
  #promo-card .u{color:#7fb6ff;font-size:24px;font-weight:600;margin-top:14px;letter-spacing:.02em}
  #promo-card .f{color:#9aa5b4;font-size:14px;letter-spacing:.06em;text-transform:uppercase;margin-top:4px}
  #nudge,#acc-banner{display:none!important}`;
  document.head.appendChild(st);
  const c = document.createElement('div'); c.id = 'promo-cap'; c.innerHTML = '<b></b><span></span>';
  const k = document.createElement('div'); k.id = 'promo-card';
  document.body.append(c, k);
})()
"""


async def snap(page, k=1):
    """salva un fotogramma e lo ripete k volte (per le pause)"""
    global N
    first = os.path.join(FR, f'{N:05d}.jpg')
    await page.screenshot(path=first, type='jpeg', quality=92)
    N += 1
    for _ in range(k - 1):
        shutil.copyfile(first, os.path.join(FR, f'{N:05d}.jpg'))
        N += 1


async def cap(page, title, sub='', opacity=1.0):
    await page.evaluate("""([t, s, o]) => { const c = document.getElementById('promo-cap');
        c.querySelector('b').textContent = t; c.querySelector('span').textContent = s; c.style.opacity = o; }""",
                        [title, sub, opacity])


async def cap_fade(page, title, sub, frames=8, out=False):
    for i in range(frames):
        o = (i + 1) / frames
        await cap(page, title, sub, 1 - o if out else o)
        await snap(page)


async def card(page, html, opacity):
    await page.evaluate("""([h, o]) => { const k = document.getElementById('promo-card');
        if (h !== null) k.innerHTML = h; k.style.opacity = o; }""", [html, opacity])


def ease(x):
    return 0.5 - 0.5 * __import__('math').cos(x * 3.14159265)


async def scroll_anim(page, selector, start, end, frames):
    for i in range(frames):
        y = start + (end - start) * ease((i + 1) / frames)
        await page.evaluate("([s, y]) => { const e = document.querySelector(s); if (e) e.scrollTop = y; }", [selector, y])
        await page.wait_for_timeout(30)
        await snap(page)


async def settle(page, ms=1500):
    """aspetta che le immagini visibili siano caricate"""
    await page.wait_for_timeout(300)
    try:
        await page.wait_for_function("""() => [...document.images].filter(i => {
            const r = i.getBoundingClientRect(); return r.bottom > 0 && r.top < innerHeight && r.width > 0;
          }).every(i => i.complete)""", timeout=8000)
    except Exception:
        pass
    await page.wait_for_timeout(ms)


async def main(url):
    from playwright.async_api import async_playwright
    shutil.rmtree(FR, ignore_errors=True)
    os.makedirs(FR); os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={'width': W, 'height': H}, device_scale_factor=2, is_mobile=True, has_touch=True,
                                  user_agent='Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 '
                                             '(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1')
        await ctx.add_init_script("""try { localStorage.setItem('ng_lang', 'en');
            localStorage.setItem('ng_theme', 'graphite'); localStorage.setItem('ng_nudge', '{"at":999999}'); } catch (e) {}""")
        page = await ctx.new_page()
        await page.goto(url + '/?theme=graphite', wait_until='networkidle', timeout=90000)
        await page.wait_for_function("() => typeof ALBUMS !== 'undefined' && ALBUMS.length > 1000", timeout=90000)
        await page.evaluate(OVERLAY_JS)
        # pre-carica: scorre il catalogo una volta, cosi' le copertine sono gia' in cache
        for y in range(0, 4200, 600):
            await page.evaluate(f"document.getElementById('content').scrollTop = {y}")
            await page.wait_for_timeout(500)
        await page.evaluate("document.getElementById('content').scrollTop = 0")
        await settle(page, 2500)

        logo = '<img src="/icon-512.png" alt="">'
        # 0. apertura
        intro = (logo + '<div class="t">NORDICGRUND</div>'
                 '<div class="s">The complete ECM Records catalog,<br>in your pocket.</div>')
        await card(page, intro, 1)
        await page.wait_for_timeout(800)
        await snap(page, 48)
        for i in range(10):
            await card(page, None, 1 - (i + 1) / 10)
            await snap(page)

        async def search(text):
            await page.evaluate("document.getElementById('content').scrollTop = 0")
            for i in range(1, len(text) + 1):
                await page.evaluate("v => { document.getElementById('search').value = v; }", text[:i])
                await snap(page, 2)
            await page.evaluate("onSearch(document.getElementById('search').value)")
            await page.wait_for_timeout(400)
            await settle(page, 1500)

        # 1. vetrina nuove uscite (breve)
        await cap_fade(page, 'New ECM releases, every week', 'Updated automatically from the ECM catalog')
        await snap(page, 34)
        await cap(page, '', '', 0)

        # 2. Pat Metheny
        await cap(page, 'From Pat Metheny…', '1,600+ ECM albums, from 1969 to today', 1)
        await search('Pat Metheny')
        await snap(page, 30)
        await scroll_anim(page, '#content', 0, 520, 36)
        await snap(page, 10)

        # 3. …a Keith Jarrett
        await cap(page, '…to Keith Jarrett', 'Search any artist, sideman, title or catalog number', 1)
        await search('Keith Jarrett')
        await snap(page, 30)
        await scroll_anim(page, '#content', 0, 520, 36)
        await snap(page, 8)

        # 4. la tua collezione: segna i dischi che possiedi
        await page.evaluate("document.getElementById('content').scrollTop = 0")
        await cap(page, 'Build your own collection', 'Tap ✓ on the records you own', 1)
        await snap(page, 14)
        ids = await page.evaluate("filtered.slice(0, 6).map(a => a.id)")
        for i in [0, 3, 1, 4]:
            if i < len(ids):
                await page.evaluate("id => quickToggle({ stopPropagation() {} }, id, 'owned')", ids[i])
                await page.wait_for_timeout(250)
                await snap(page, 9)
        await snap(page, 16)
        await page.evaluate("document.getElementById('search').value=''; currentSearch=''; setView('owned');")
        await settle(page, 1500)
        await cap(page, 'Your records, on every device', 'Free account · your collection stays in sync', 1)
        await snap(page, 40)

        # 5. wishlist
        await page.evaluate("setView('all')")
        await page.wait_for_timeout(300)
        wid = await page.evaluate("(ALBUMS.find(a => /Bright Size Life/i.test(a.title)) || ALBUMS.find(a => /Metheny/.test(a.artist))).id")
        await page.evaluate("id => openDetail(id)", wid)
        await settle(page, 2200)
        await cap(page, 'Keep a wishlist', "Mark the records you're still hunting for", 1)
        await snap(page, 24)
        await page.evaluate("toggleWish()")
        await page.wait_for_timeout(300)
        await snap(page, 30)

        # 6. affinita': dischi vicini ai tuoi gusti
        await cap(page, 'Discover music close to your taste', 'Related albums through the musicians you love', 1)
        top = await page.evaluate("(() => { const s = document.getElementById('related-section'); const p = document.getElementById('detail-panel');"
                                  " return s ? Math.max(0, s.offsetTop - 40) : 600; })()")
        await scroll_anim(page, '#detail-panel', 0, top, 48)
        await snap(page, 40)
        await page.evaluate("closeDetailDirect()")
        await page.evaluate("setView('wishlist')")
        await settle(page, 1200)
        await cap(page, 'Your wishlist, always with you', 'Perfect for record-store hunting', 1)
        await snap(page, 30)
        await cap(page, '', '', 0)

        # 7. concerti (breve)
        await page.evaluate("setView('live')")
        await settle(page, 2000)
        await cap(page, 'ECM artists on tour', 'Upcoming concerts, filtered by country', 1)
        await snap(page, 40)

        # 6. chiusura
        outro = (logo + '<div class="t">NORDICGRUND</div>'
                 '<div class="s">Your ECM collection, wishlist<br>and discoveries, in one place.</div>'
                 '<div class="u">nordicgrund.com</div><div class="f">Free · independent · made by an ECM fan</div>')
        await card(page, outro, 0)
        for i in range(12):
            await card(page, None, (i + 1) / 12)
            await snap(page)
        await snap(page, 84)
        await b.close()

    print(f'{N} fotogrammi ({N / FPS:.1f} s)', flush=True)
    mp4 = os.path.join(OUT, 'nordicgrund-promo.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', os.path.join(FR, '%05d.jpg'),
                    '-vf', 'scale=1080:1350:flags=lanczos,format=yuv420p', '-c:v', 'libx264', '-preset', 'slow',
                    '-crf', '20', '-movflags', '+faststart', mp4], check=True)
    for i, f in enumerate([int(N * x) for x in (0.03, 0.14, 0.26, 0.38, 0.5, 0.6, 0.7, 0.8, 0.9)] + [N - 30]):
        if 0 <= f < N:
            shutil.copyfile(os.path.join(FR, f'{f:05d}.jpg'), os.path.join(OUT, f'preview-{i}.jpg'))
    print('Video:', mp4, os.path.getsize(mp4) // 1024, 'KB', flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default='https://nordicgrund.com')
    asyncio.run(main(ap.parse_args().url.rstrip('/')))
