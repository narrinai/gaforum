// Blocked positions (Seb, 18 Dec 2026): on every article 2 to 5 positions are "not available" on top of the really sold
// ones, mostly in #6-#10. Deterministic per page and month (seed = page URL + YYYY-MM), so every visitor, every refresh,
// the /editorial menu, the K72 short offer and the K65 lists in mails see the same set; it may reshuffle each month.
// Never #1, #3 or #4 (K65 names them as open); compare pages (one "#1, featured alternative" spot) are never blocked.
// Pure and dependency-free: EP imports it (related-pages.mjs re-exports it) and scripts/k72-sisters/build.mjs copies it
// next to each sister's short-offer.mjs.
const cleanUrl = (u) => String(u || "").replace(/[?#].*$/, "").replace(/\/+$/, "").replace("://www.", "://").toLowerCase();
const fnv = (s) => { let h = 0x811c9dc5; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; } return h; };
const mulberry = (a) => () => { a = (a + 0x6d2b79f5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
export const NEVER_BLOCKED = [1, 3, 4];
/** url: the page; taken: positions already sold (paid-positions.json), so the 2-5 come on top; total: tools on the page. */
export function blockedPositions(url, { taken = [], total = 10, now = Date.now() } = {}) {
  const u = cleanUrl(url);
  if (!u || /\/(compare|vergelijk|vergelijken)\//.test(u)) return [];
  const rng = mulberry(fnv(`${u}|${new Date(now).toISOString().slice(0, 7)}`));
  const free = (n) => n <= Math.min(10, total) && !taken.includes(n);
  const low = [6, 7, 8, 9, 10].filter(free), mid = [2, 5].filter(free);
  const k = 2 + Math.floor(rng() * 4), out = [];
  while (out.length < k && (low.length || mid.length)) {
    const from = low.length && (!mid.length || rng() < 0.8) ? low : mid; // mostly #6-#10
    out.push(from.splice(Math.floor(rng() * from.length), 1)[0]);
  }
  return out.sort((a, b) => a - b);
}
