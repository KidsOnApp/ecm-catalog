// Pagina pubblica di un disco: https://nordicgrund.com/d/ecm-1064-65
// Serve a condividere un disco (anteprima con copertina su social e chat) e a farlo
// trovare dai motori di ricerca. Il pulsante "Apri nel catalogo" porta all'app.
import { sbGet, albumIndex, slugify, esc, buyLinks, SITE, AFF } from '../_shared.js';

const L = {
  en: { open: 'Open in the catalog', where: 'Where to find it', used: 'used', new: 'new', musicians: 'Musicians',
        more: 'More by', aff: 'Affiliate links: if you buy, Nordicgrund may earn a small commission at no cost to you. As an Amazon Associate I earn from qualifying purchases.',
        indep: 'Independent fan catalog, not affiliated with ECM Records.', notFound: 'Album not found', about: 'About this album', wiki: 'Text from Wikipedia, licensed', back: 'Go to the catalog' },
  it: { open: 'Apri nel catalogo', where: 'Dove trovarlo', used: 'usato', new: 'nuovo', musicians: 'Musicisti',
        more: 'Altri dischi di', aff: 'Link affiliati: se acquisti, Nordicgrund può ricevere una piccola commissione, senza costi per te. In qualità di Affiliato Amazon io ricevo un guadagno dagli acquisti idonei.',
        indep: 'Catalogo indipendente di un appassionato, non affiliato a ECM Records.', notFound: 'Disco non trovato', about: 'Il disco', wiki: 'Testo da Wikipedia, licenza', back: 'Vai al catalogo' },
  fr: { open: 'Ouvrir dans le catalogue', where: 'Où le trouver', used: 'occasion', new: 'neuf', musicians: 'Musiciens',
        more: 'Autres albums de', aff: 'Liens affiliés : si vous achetez, Nordicgrund peut recevoir une petite commission, sans frais pour vous. En tant que Partenaire Amazon, je réalise un bénéfice sur les achats remplissant les conditions requises.',
        indep: 'Catalogue indépendant de passionné, non affilié à ECM Records.', notFound: 'Album introuvable', about: 'L’album', wiki: 'Texte issu de Wikipédia, licence', back: 'Aller au catalogue' },
  de: { open: 'Im Katalog öffnen', where: 'Wo erhältlich', used: 'gebraucht', new: 'neu', musicians: 'Musiker',
        more: 'Weitere Alben von', aff: 'Affiliate-Links: Wenn Sie kaufen, erhält Nordicgrund eventuell eine kleine Provision, ohne Kosten für Sie. Als Amazon-Partner verdiene ich an qualifizierten Verkäufen.',
        indep: 'Unabhängiger Fan-Katalog, nicht mit ECM Records verbunden.', notFound: 'Album nicht gefunden', about: 'Über das Album', wiki: 'Text aus Wikipedia, Lizenz', back: 'Zum Katalog' },
  es: { open: 'Abrir en el catálogo', where: 'Dónde encontrarlo', used: 'usado', new: 'nuevo', musicians: 'Músicos',
        more: 'Más discos de', aff: 'Enlaces de afiliado: si compras, Nordicgrund puede recibir una pequeña comisión, sin coste para ti. Como Afiliado de Amazon, obtengo ingresos por las compras adscritas que cumplen los requisitos aplicables.',
        indep: 'Catálogo independiente de un aficionado, no afiliado a ECM Records.', notFound: 'Disco no encontrado', about: 'Sobre el disco', wiki: 'Texto de Wikipedia, licencia', back: 'Ir al catálogo' }
};
function pickLang(req) {
  const al = (req.headers.get('accept-language') || '').toLowerCase();
  for (const part of al.split(',')) {
    const c = part.trim().slice(0, 2);
    if (L[c]) return c;
  }
  return 'en';
}

const CSS = `
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:#1b1c1f;color:#e8e8e8;font-family:'Helvetica Neue',Helvetica,Arial,sans-serif;line-height:1.5}
a{color:#6fb1ff}
a:focus-visible,button:focus-visible{outline:2px solid #6fb1ff;outline-offset:2px}
header{padding:14px 20px;border-bottom:1px solid #3a3e45}
header a{color:#e8e8e8;text-decoration:none;letter-spacing:.14em;text-transform:uppercase;font-size:14px}
main{max-width:960px;margin:0 auto;padding:24px 20px 40px}
.top{display:flex;gap:28px;flex-wrap:wrap}
.cover{flex:0 0 340px;max-width:100%}
.cover img{width:100%;height:auto;border-radius:4px;display:block;background:#181818}
.meta{flex:1;min-width:260px}
.cat{color:#a8a8a8;font-size:13px;letter-spacing:.08em}
h1{font-size:28px;font-weight:400;margin:4px 0 6px}
.artist{font-size:18px;margin:0 0 4px}
.year{color:#a8a8a8}
.btn{display:inline-block;margin-top:16px;padding:10px 16px;border-radius:6px;background:#1f66c4;color:#fff;text-decoration:none;font-weight:600}
h2{font-size:12px;color:#a8a8a8;letter-spacing:.1em;text-transform:uppercase;margin:28px 0 10px;font-weight:400}
.buy{display:flex;flex-wrap:wrap;gap:8px}
.buy a{padding:8px 13px;border:1px solid #4a4f57;border-radius:18px;color:#e8e8e8;text-decoration:none;font-size:14px;background:#25272b}
.buy a small{color:#a8a8a8;margin-left:5px}
.note{font-size:12px;color:#a8a8a8;margin-top:8px}
.intro p{margin:0 0 10px;color:#d0d0d0;max-width:70ch}
ul.mus{padding-left:18px;margin:0}
.more{display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:12px}
.more a{color:#e8e8e8;text-decoration:none;font-size:13px}
.more img{width:100%;aspect-ratio:1;object-fit:cover;border-radius:3px;background:#181818;display:block;margin-bottom:4px}
.more span{display:block;color:#a8a8a8;font-size:12px}
footer{max-width:960px;margin:0 auto;padding:0 20px 30px;color:#a8a8a8;font-size:12px}
@media (max-width:640px){.cover{flex-basis:100%}h1{font-size:24px}}
`;

const PUB = '/storage/v1/object/public/covers/';
function coverName(u) { const i = (u || '').indexOf(PUB); return i >= 0 ? u.slice(i + PUB.length) : null; }
// copertine copiate nel sito (/covers/...); l'originale in Supabase resta come ripiego
function local(u) { const n = coverName(u); return n ? '/covers/' + n : u; }
function thumb(u) { const n = coverName(u); return n ? '/covers/thumbs/' + n : u; }

function page({ lang, title, desc, url, image, body, jsonld }) {
  return `<!DOCTYPE html>
<html lang="${lang}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="dark">
<title>${esc(title)}</title>
<meta name="description" content="${esc(desc)}">
<link rel="canonical" href="${esc(url)}">
<meta property="og:type" content="music.album">
<meta property="og:site_name" content="Nordicgrund">
<meta property="og:title" content="${esc(title)}">
<meta property="og:description" content="${esc(desc)}">
<meta property="og:url" content="${esc(url)}">
${image ? `<meta property="og:image" content="${esc(image)}">\n<meta name="twitter:image" content="${esc(image)}">` : ''}
<meta name="twitter:card" content="summary">
<meta name="twitter:title" content="${esc(title)}">
<meta name="twitter:description" content="${esc(desc)}">
<meta name="theme-color" content="#1b1c1f">
<link rel="icon" href="/icon-192.png">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
${jsonld ? `<script type="application/ld+json">${JSON.stringify(jsonld).replace(/</g, '\\u003c')}</script>` : ''}
<style>${CSS}</style>
</head>
<body>
<header><a href="/">Nordicgrund</a></header>
${body}
</body>
</html>`;
}

export async function onRequestGet({ request, params }) {
  const origin = new URL(request.url).origin;
  const lang = pickLang(request);
  const T = L[lang];
  const slug = slugify(params.slug);
  try {
    const idx = await albumIndex();
    const hit = idx.find(r => slugify(r.catalog || r.id) === slug);
    if (!hit) {
      return new Response(page({ lang, title: T.notFound + ' · Nordicgrund', desc: T.notFound, url: origin + '/d/' + slug,
        body: `<main><h1>${esc(T.notFound)}</h1><p><a href="/">${esc(T.back)}</a></p></main>` }),
        { status: 404, headers: { 'content-type': 'text/html; charset=utf-8' } });
    }
    const rows = await sbGet(`/rest/v1/albums?id=eq.${encodeURIComponent(hit.id)}&select=id,catalog,year,artist,artist_list,title,notes,musicians,musician_list,cover_url,wiki&limit=1`);
    const a = rows[0];
    const canonical = SITE + '/d/' + slugify(a.catalog || a.id);
    const lead = (a.artist_list && a.artist_list[0]) || (a.artist || '').split(/\s*[\/,]\s*/)[0];
    let more = [];
    if (lead) {
      try {
        more = await sbGet(`/rest/v1/albums?artist_list=cs.${encodeURIComponent(JSON.stringify([lead]))}&id=neq.${encodeURIComponent(a.id)}&select=id,catalog,year,title,cover_url&order=year&limit=24`);
      } catch (e) { more = []; }
    }
    const title = `${a.artist} – ${a.title} (${a.catalog}${a.year ? ', ' + a.year : ''})`;
    const mus = (a.musician_list && a.musician_list.length ? a.musician_list : (a.musicians || '').split(/\s*,\s*/)).filter(Boolean);
    const desc = [`${a.catalog}${a.year ? ' · ' + a.year : ''}`, mus.slice(0, 6).join(', ')].filter(Boolean).join(' — ');
    const links = buyLinks(a);
    const w = a.wiki || null;
    const wl = w ? (w[lang] ? lang : (w.en ? 'en' : Object.keys(w)[0])) : null;
    const wi = wl ? w[wl] : null;
    const introHtml = wi && wi.text ? `<section class="intro" aria-labelledby="h-about"><h2 id="h-about">${esc(T.about)}</h2>
<div lang="${wl}">${wi.text.split(/\n+/).map(p => `<p>${esc(p)}</p>`).join('')}</div>
<p class="note"><a href="${esc(wi.url)}" rel="noopener">${esc(T.wiki)}</a> <a href="https://creativecommons.org/licenses/by-sa/4.0/" rel="license noopener">CC BY-SA 4.0</a></p></section>` : '';
    const descText = wi && wi.text ? wi.text.replace(/\s+/g, ' ').slice(0, 200).replace(/\s\S*$/, '') + '…' : null;
    const body = `<main>
<div class="top">
  <div class="cover">${a.cover_url ? `<img src="${esc(local(a.cover_url))}" data-remote="${esc(a.cover_url)}" onerror="if(this.dataset.remote&&this.src!==this.dataset.remote)this.src=this.dataset.remote" alt="${esc(a.artist + ' – ' + a.title)}" width="600" height="600">` : ''}</div>
  <div class="meta">
    <div class="cat">${esc(a.catalog)}</div>
    <h1>${esc(a.title)}</h1>
    <p class="artist">${esc(a.artist)}</p>
    <div class="year">${esc(a.year || '')}</div>
    ${a.notes ? `<p>${esc(a.notes)}</p>` : ''}
    <a class="btn" href="/?album=${encodeURIComponent(a.id)}">${esc(T.open)}</a>
  </div>
</div>
${introHtml}
<section aria-labelledby="h-where"><h2 id="h-where">${esc(T.where)}</h2>
<div class="buy">${links.map(l => `<a href="${esc(l.url)}" rel="sponsored noopener" target="_blank">${esc(l.name)}${l.kind ? `<small>${esc(T[l.kind])}</small>` : ''}</a>`).join('')}</div>
${Object.values(AFF).some(Boolean) ? `<p class="note">${esc(T.aff)}</p>` : ''}</section>
${mus.length ? `<section aria-labelledby="h-mus"><h2 id="h-mus">${esc(T.musicians)}</h2><ul class="mus">${mus.map(m => `<li>${esc(m)}</li>`).join('')}</ul></section>` : ''}
${more.length ? `<section aria-labelledby="h-more"><h2 id="h-more">${esc(T.more)} ${esc(lead)}</h2><div class="more">${more.map(b =>
  `<a href="/d/${slugify(b.catalog || b.id)}">${b.cover_url ? `<img src="${esc(thumb(b.cover_url))}" data-remote="${esc(b.cover_url)}" onerror="if(this.dataset.remote&&this.src!==this.dataset.remote)this.src=this.dataset.remote" alt="" loading="lazy">` : ''}${esc(b.title)}<span>${esc(b.catalog)} · ${esc(b.year || '')}</span></a>`).join('')}</div></section>` : ''}
</main>
<footer>${esc(T.indep)} · <a href="/">nordicgrund.com</a></footer>`;
    const jsonld = {
      '@context': 'https://schema.org', '@type': 'MusicAlbum', name: a.title, url: canonical,
      byArtist: (a.artist_list && a.artist_list.length ? a.artist_list : [a.artist]).map(n => ({ '@type': 'MusicGroup', name: n })),
      datePublished: a.year || undefined, image: a.cover_url || undefined,
      recordLabel: { '@type': 'Organization', name: 'ECM Records' }, catalogNumber: a.catalog
    };
    const ogImage = a.cover_url ? (coverName(a.cover_url) ? SITE + local(a.cover_url) : a.cover_url) : null;
    jsonld.image = ogImage || undefined;
    return new Response(page({ lang, title: title + ' · Nordicgrund', desc: descText || desc, url: canonical, image: ogImage, body, jsonld }), {
      headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'public, max-age=3600', 'vary': 'accept-language' }
    });
  } catch (e) {
    return new Response('Temporarily unavailable', { status: 503, headers: { 'content-type': 'text/plain; charset=utf-8' } });
  }
}
