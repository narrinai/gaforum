// K83 (Seb, 26 Dec 2026): A/B test of the form auto-reply, 50/50 on every site.
//   variant "K72": the offer-first short mail (short-offer.mjs, "Nothing goes live before you reply.")
//   variant "old": the long pitch used until 17 Dec 2026 (pitchBlocks / partnershipBlocks): ladder, positions, bundle and the
//                  free option with its five steps. Nothing is placed by the function, as before; the lead check triages the lead
//                  (no K72 marker in the auto-reply) and places the free listing + sends first_free (K71 cycle), as it did then.
// Split: first byte of sha256(trimmed, lowercased email): even -> "K72", odd -> "old". Deterministic, so a second
// submission from the same address gets the same variant.
import { createHash } from "node:crypto";
import { OFFER_DATA } from "./offer-data.mjs";
import { promoActive } from "./short-offer.mjs";

export function abVariant(email) {
  const b = createHash("sha256").update(String(email || "").trim().toLowerCase()).digest()[0];
  return b % 2 === 0 ? "K72" : "old";
}

// Variant "old" and not an agency/casino reply (those are the same in both variants and are not part of the test).
export const isOld = (offer) => !!(offer && offer.variant === "old" && !offer.agency);

// Offer with the variant set; agency/casino replies are left without a variant (no A/B), a missing offer gets an empty one.
export function withVariant(offer, email) {
  if (offer && offer.agency) return offer;
  const base = offer || { product: "", page: null, related: [], open: [], promo: null, email: String(email || "") };
  return { ...base, variant: abVariant(email) };
}

// Old variant keeps the old subject; everything else uses the K72 subject function.
export const variantSubject = (offer, fallback, offerSubjectFn) => (isOld(offer) ? fallback : offerSubjectFn(offer, fallback));

const euro = (n, nl) => { const s = Number.isInteger(n) ? String(n) : n.toFixed(2); return `€${nl ? s.replace(".", ",") : s}`; };
const fmtUntil = (iso, nl) => { const d = new Date(`${iso}T12:00:00Z`); return `${d.getUTCDate()} ${d.toLocaleString(nl ? "nl-NL" : "en-GB", { month: "long", timeZone: "UTC" })}`; };

// Ladder rows for the old pitch from the CURRENT ladder data (OFFER_DATA.prices, Christmas promo while it runs), so the old
// mail never shows a stale price: "#1 on the page  €424.15 (was €499)". `rows` is the pitch's own LADDER ([label, price]).
export function oldLadder(rows, { nl = false, now = Date.now() } = {}) {
  const paid = rows.filter((r) => r[1] !== "Free");
  const promo = promoActive(now) ? OFFER_DATA.promo : null;
  const out = paid.map((r, i) => {
    const p = OFFER_DATA.prices[i];
    if (typeof p !== "number") return r;
    return [r[0], promo ? `${euro(Math.round(p * (100 - promo.pct)) / 100, nl)} (${nl ? "normaal" : "was"} ${euro(p, nl)})` : euro(p, nl)];
  });
  const note = promo
    ? (nl ? `Tot ${fmtUntil(promo.until, nl)} is elke positie ${promo.pct}% goedkoper (${promo.label.toLowerCase()}aanbieding).` : `Until ${fmtUntil(promo.until, nl)} every position is ${promo.pct}% off (${promo.label} offer).`)
    : null;
  return { rows: out, note };
}
