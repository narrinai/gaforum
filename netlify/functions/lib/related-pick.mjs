// Related pages in a mail (Seb, 18 Dec 2026: "max 8 en zeg erbij 'onder andere'"): ONE runtime picker on top of the shared
// related-pages rule, used by compose_draft.mjs (cron mails), the EP K72 short offer (submission-created) and the sister
// K72 auto-replies (scripts/k72-sisters/build.mjs copies this file, related-pages.mjs and blocked-positions.mjs next to
// each sister's short-offer.mjs, plus a generated related-data.mjs with every listing page of every site and the audit map).
// Order: the 2 Steps Ahead audit pages of the vendor's domain first, then the related-pages order (category/statistics
// pages on the topic, alternatives pages of tools ranked on the matched page, compare pages naming two of them).
// Every candidate is fetched live: 10+ ranked tools (compare pages: one '#1, featured alternative' spot, no minimum),
// category expansions share 2+ tools with the matched page (keepCandidate). At most MAIL_MAX pages; /editorial shows all.
import { createHash } from "node:crypto";
import { relatedCandidates, keepCandidate, kindOfUrl } from "./related-pages.mjs";

export const MAIL_MAX = 8;
export const cleanUrl = (u) => String(u || "").replace(/[?#].*$/, "").replace(/\/+$/, "").replace("://www.", "://");
const hostOf = (d) => String(d || "").toLowerCase().replace(/^https?:\/\//, "").replace(/^www\./, "").split("/")[0];
/** as scripts/editorial/build-data.mjs and editorial-match.mjs */
export const domainKey = (d) => createHash("sha256").update(hostOf(d)).digest("hex").slice(0, 20);

/** Every listing page of every site from an EDITORIAL_DATA-like object: { sites: { code: { pages: [{url, slug, audit?}] } } }
 *  or the compact sister form { sites: { code: { base, paths: ["/section/slug", ...] } } }. Audit-only pages are left out. */
export function allPages(data, { european = true } = {}) {
  const out = [];
  for (const [site, d] of Object.entries((data && data.sites) || {})) {
    if (!european && d.europeanOnly) continue; // EU-only sites list European vendors only
    if (Array.isArray(d.pages)) { for (const p of d.pages) if (!p.audit) out.push({ site, url: cleanUrl(p.url), slug: p.slug || cleanUrl(p.url).split("/").pop() }); }
    else for (const p of d.paths || []) { const url = `${d.base}${p}`; out.push({ site, url, slug: p.split("/").pop() }); }
  }
  return out;
}
/** The audit pages prepared for this vendor's domain (2 Steps Ahead audits), in audit order. */
export const auditUrls = (audits, website) => (website ? ((audits || {})[domainKey(website)] || []).map(cleanUrl) : []);
const siteByBase = (pages) => { const m = new Map(); for (const p of pages) { const b = p.url.split("/").slice(0, 3).join("/"); if (!m.has(b)) m.set(b, p.site); } return m; };

/**
 * seeds: the matched page(s) [{ site, url, slug, names: [{ n, name, slug }] }]; pages: allPages(...); audits: { domainKey: [url] }.
 * fetchHtml(url) -> html | null; readEntries(html) -> { entries, total }.
 * skip(c, html) -> true drops a page (e.g. it already lists the vendor, or it names a Speakap/Treams rival).
 * Returns up to max [{ site, url, slug, kind, audit, html, entries, total }], audit pages first.
 */
export async function pickRelated({ seeds = [], pages = [], audits = {}, company = "", website = "", fetchHtml, readEntries, skip = () => false, exclude = [], max = MAIL_MAX, maxFetch = 40, concurrency = 8 } = {}) {
  const gone = new Set([...exclude, ...seeds.map((s) => s.url)].map(cleanUrl));
  const bases = siteByBase(pages);
  const cand = [];
  for (const u of auditUrls(audits, website)) {
    if (gone.has(u)) continue;
    gone.add(u);
    cand.push({ site: bases.get(u.split("/").slice(0, 3).join("/")) || "", url: u, slug: u.split("/").pop(), kind: kindOfUrl(u), audit: true });
  }
  for (const c of relatedCandidates({ seeds, pages, company, website })) {
    const u = cleanUrl(c.url);
    if (gone.has(u)) continue;
    gone.add(u);
    cand.push({ ...c, url: u, audit: false });
  }
  const out = [];
  let i = 0;
  while (out.length < max && i < cand.length && i < maxFetch) {
    const batch = cand.slice(i, Math.min(i + concurrency, maxFetch));
    i += batch.length;
    const htmls = await Promise.all(batch.map((c) => Promise.resolve(fetchHtml(c.url)).catch(() => null)));
    batch.forEach((c, k) => {
      const html = htmls[k];
      if (!html || out.length >= max) return;
      const { entries, total } = readEntries(html);
      if (c.kind !== "compare" && (total < 10 || entries.length < 10)) return;
      if (!c.audit && !keepCandidate({ kind: c.kind }, entries, seeds)) return;
      if (skip(c, html)) return;
      out.push({ ...c, html, entries, total });
    });
  }
  return out.slice(0, max);
}
