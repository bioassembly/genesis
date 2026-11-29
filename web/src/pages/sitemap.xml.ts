import type { APIRoute } from 'astro';
import taxonomy from '../data/taxonomy.json';
import records from '../data/registry.json';
import meta from '../data/meta.json';
import { sitePath } from '../site';

const STATIC_ROUTES = ['', 'about', 'categories', 'downloads', 'glossary', 'search', 'stats', 'tools'];

export const GET: APIRoute = ({ site }) => {
  const origin = (site?.origin || 'https://bioassembly.github.io').replace(/\/$/, '');
  const lastmod = (meta as any).dateReleased || '2026-11-29';
  const urls: string[] = [];

  for (const route of STATIC_ROUTES) {
    urls.push(origin + sitePath(route));
  }
  for (const cat of Object.keys(taxonomy).sort()) {
    urls.push(origin + sitePath(`category/${cat}`));
  }
  for (const rec of records as any[]) {
    urls.push(origin + sitePath(`element/${rec.id.replace(':', '_')}`));
  }

  const body = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ...urls.map((u) => `  <url><loc>${u}</loc><lastmod>${lastmod}</lastmod></url>`),
    '</urlset>',
    '',
  ].join('\n');

  return new Response(body, {
    headers: { 'Content-Type': 'application/xml; charset=utf-8' },
  });
};
