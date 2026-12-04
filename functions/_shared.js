// Codice condiviso dalle pagine dei dischi (/d/...) e dalla sitemap.
// Gira su Cloudflare Pages Functions, non nel browser.

// indirizzo ufficiale: usato per canonical e sitemap anche quando si visita nordicgrund.pages.dev
export const SITE = 'https://nordicgrund.com';
export const SB_URL = 'https://clkrsdddcrwbajlcieug.supabase.co';
// chiave pubblica (la stessa usata da index.html): legge solo i dati pubblici
export const SB_ANON = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImNsa3JzZGRkY3J3YmFqbGNpZXVnIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTI0Nzk4MDMsImV4cCI6MjEwODA1NTgwM30.tca-MEzvmLIbspN_6S7KvuEBUv_CdfXxSgKfDG6_x0E';

// Stessi codici di affiliazione di index.html (AFF): tenerli allineati.
export const AFF = { ebay: '', amazon: 'tag=discpaja-21', cdandlp: '', juno: '' };

export function slugify(s) {
  return String(s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
}

export function esc(s) {
  return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

export async function sbGet(path) {
  const r = await fetch(SB_URL + path, {
    headers: { apikey: SB_ANON, Authorization: 'Bearer ' + SB_ANON },
    cf: { cacheTtl: 3600, cacheEverything: true }
  });
  if (!r.ok) throw new Error('Supabase ' + r.status);
  return r.json();
}

// elenco leggero di tutti i dischi (id, catalogo), tenuto in memoria per un'ora
let INDEX = null, INDEX_AT = 0;
export async function albumIndex() {
  if (INDEX && Date.now() - INDEX_AT < 3600e3) return INDEX;
  const all = [];
  for (let off = 0; ; off += 1000) {
    const b = await sbGet(`/rest/v1/albums?select=id,catalog,year&order=catalog&limit=1000&offset=${off}`);
    all.push(...b);
    if (b.length < 1000) break;
  }
  INDEX = all; INDEX_AT = Date.now();
  return all;
}

export function buyLinks(a) {
  const artist = (a.artist || '').split(/\s*[\/,]\s*/)[0];
  const base = `${artist} ${a.title || ''}`.replace(/\s+/g, ' ').trim();
  const q = encodeURIComponent(base + ' ECM'), qa = encodeURIComponent(base);
  const add = (url, extra) => extra ? url + (url.includes('?') ? '&' : '?') + extra : url;
  return [
    { name: 'eBay', kind: 'used', url: add(`https://www.ebay.it/sch/i.html?_nkw=${q}`, AFF.ebay) },
    { name: 'CDandLP', kind: 'used', url: add(`https://www.cdandlp.com/en/search/?q=${qa}`, AFF.cdandlp) },
    { name: 'Amazon', kind: 'new', url: add(`https://www.amazon.it/s?k=${q}&i=popular`, AFF.amazon) },
    { name: 'Juno', kind: 'new', url: add(`https://www.juno.co.uk/search/?q%5Ball%5D%5B%5D=${qa}`, AFF.juno) },
    { name: 'Discogs', kind: '', url: `https://www.discogs.com/search/?q=${qa}&type=release` }
  ];
}
