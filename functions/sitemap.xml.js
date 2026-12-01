// https://nordicgrund.com/sitemap.xml : elenco delle pagine per i motori di ricerca
import { albumIndex, slugify } from './_shared.js';

export async function onRequestGet({ request }) {
  const origin = new URL(request.url).origin;
  try {
    const idx = await albumIndex();
    const urls = [`<url><loc>${origin}/</loc><changefreq>weekly</changefreq></url>`]
      .concat(idx.map(r => `<url><loc>${origin}/d/${slugify(r.catalog || r.id)}</loc></url>`));
    return new Response(`<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n${urls.join('\n')}\n</urlset>\n`,
      { headers: { 'content-type': 'application/xml; charset=utf-8', 'cache-control': 'public, max-age=86400' } });
  } catch (e) {
    return new Response('Temporarily unavailable', { status: 503 });
  }
}
