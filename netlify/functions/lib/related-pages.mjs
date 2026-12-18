// Related pages (Seb, 18 Dec 2026): ONE rule for the pages we name to a vendor, used by the /editorial matcher
// (editorial-match) and by compose_draft.mjs relatedPages() (cron mails), so a vendor sees the same pages in a mail,
// in the self-serve page and in a 2 Steps Ahead audit (2stepsahead scripts/audit-related-pages.mjs picks from the same
// page kinds: category/best/software-advice, alternatives/alternative-to, compare/vs, statistics).
// Pure: no I/O. The caller fetches every candidate live and keeps only pages with a ranked list of 10+ tools
// (compare pages without such a list are skipped and reported).
//
//   seeds: the matched category pages [{ site, url, slug, names: [{ n, name, slug }] }] (names = ranked tools on that page)
//   pages: every listing page of every site [{ site, url, slug }]
// Returns candidates, seeds excluded, in this order: category/statistics pages on the same topic, then alternatives pages
// whose subject is a tool ranked on a seed page (by that tool's rank), then compare pages naming such a tool.
export { blockedPositions, NEVER_BLOCKED } from "./blocked-positions.mjs";
const norm = (s) => String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
const squash = (s) => norm(s).replace(/ /g, "");
const GENERIC = new Set(["software", "tools", "tool", "platforms", "platform", "apps", "app", "providers", "provider", "services", "service", "systems", "system", "solutions", "solution", "best", "european", "europese", "programs", "suites", "suite", "for", "and", "the", "of", "in", "small", "businesses", "business", "companies", "teams", "vendors", "products", "statistics"]);
export const kindOfUrl = (url) => (/\/(alternatives?|alternative-to|alternatieven|alternatief-voor|alternativen)\//.test(url) ? "alternatives" : /\/(compare|vergelijk|vergelijken)\//.test(url) ? "compare" : /\/statistics\//.test(url) ? "statistics" : "category");
export const subjectOf = (slug) => slug.replace(/^(european-|europese-|europaeische-|best-)/, "").replace(/-(alternatives?|alternatieven)$/, "").replace(/^alternatives?-(to|for)-/, "");
const stem = (w) => (w === "pricing" ? "pric" : w.length > 3 ? w.replace(/(es|s)$/, "").replace(/e$/, "") : w); // price/prices/pricing match; "ticketing" stays apart from "train-ticket"
export const coreOf = (slug) => subjectOf(slug).split("-").filter((w) => w && !GENERIC.has(w)).map(stem);
const contains = (a, b) => { // token list a contains token list b as a contiguous run
  if (!b.length || b.length > a.length) return false;
  for (let i = 0; i + b.length <= a.length; i++) if (b.every((w, k) => a[i + k] === w)) return true;
  return false;
};
export function relatedCandidates({ seeds = [], pages = [], company = "", website = "", topTools = 15 } = {}) {
  const host = String(website || "").replace(/^https?:\/\//, "").replace(/^www\./, "").split(/[./]/)[0];
  const own = new Set([squash(company), squash(host)].filter((x) => x.length >= 3));
  const seen = new Set(seeds.map((s) => s.url));
  const cores = seeds.map((s) => coreOf(s.slug)).filter((c) => c.length && !(c.length === 1 && c[0].length < 3));
  const tools = new Map(); // squashed name -> best rank
  for (const s of seeds) for (const e of (s.names || []).slice(0, topTools)) for (const k of [squash(e.name), squash(e.slug), squash(String(e.name).split(/[\s(]/)[0])]) {
    if (k.length < 3 || own.has(k)) continue;
    if (!tools.has(k) || tools.get(k) > e.n) tools.set(k, e.n);
  }
  const cat = [], alt = [], cmp = [];
  for (const p of pages) {
    if (seen.has(p.url)) continue;
    const kind = kindOfUrl(p.url);
    if (kind === "alternatives") {
      const k = squash(subjectOf(p.slug));
      if (own.has(k) || !tools.has(k)) continue;
      alt.push({ ...p, kind, subject: k, rank: tools.get(k) });
    } else if (kind === "compare") {
      const sides = p.slug.split("-vs-").map(squash);
      if (sides.length !== 2) continue;
      // both sides ranked on a matched page (luma-vs-kling is not about event ticketing); never the vendor's own comparison
      if (sides.some((x) => own.has(x)) || !sides.every((x) => tools.has(x))) continue;
      cmp.push({ ...p, kind, rank: Math.max(...sides.map((x) => tools.get(x))) });
    } else {
      const c = coreOf(p.slug);
      if (!c.length || !cores.some((sc) => contains(c, sc) || contains(sc, c))) continue;
      cat.push({ ...p, kind, rank: Math.min(...cores.map((sc) => Math.abs(c.length - sc.length))) }); // closest topic first
    }
    seen.add(p.url);
  }
  cat.sort((a, b) => a.rank - b.rank);
  const perSite = {}; // at most 4 category/statistics pages per site, so one word ("video") does not pull in every video page
  const catKept = cat.filter((p) => (perSite[p.site] = (perSite[p.site] || 0) + 1) <= 4);
  alt.sort((a, b) => a.rank - b.rank);
  cmp.sort((a, b) => a.rank - b.rank);
  // balanced so one big topic does not crowd out the rest: at most 12 category/statistics, 24 alternatives, 6 compare
  return [...catKept.slice(0, 12), ...alt.slice(0, 24), ...cmp.slice(0, 6)];
}

// After the caller fetched a candidate: a category/statistics page found through its topic words stays only when its
// ranked list shares at least `min` tools with the seed page that pulled it in (Seb, 18 Dec 2026: "video" alone pulled
// in video interviewing and sports video pages for a CDN). Alternatives and compare pages are already tied to a seed tool.
export function keepCandidate(cand, names = [], seeds = [], min = 2) {
  if (cand.kind === "alternatives" || cand.kind === "compare") return true;
  const mine = new Set(names.map((e) => squash(e.name)).filter(Boolean));
  return seeds.some((s) => (s.names || []).filter((e) => mine.has(squash(e.name))).length >= min);
}
