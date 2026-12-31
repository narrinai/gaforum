// K80 (Seb, 20 Dec 2026): "Verwerk dat in de auto reply mocht een agency een outreach doen". Shared by EP's short-offer.mjs
// and the sister copies (scripts/k72-sisters/build.mjs copies this file as is). Pure: no data imports, every figure comes in.
//   agencyKind(text) -> "adult" (casino, gambling, adult: no offer, a plain short thanks; K78/K79)
//                       "agency" (SEO / link-building agency, guest post or sponsored post outreach, "on behalf of our clients")
//                       null (a vendor writing about its own product gets the normal K72 offer)
//   agencyBlocks(...) -> the short agency reply: guest posts welcome when on-topic (K79: read first, same as a #1 position,
//                       dofollow, no casino/gambling/adult), paid positions per the ladder, and the K80 extra agency discount
//                       applied AFTER the promo and the bundle discount, each step rounded to cents. The promo line goes
//                       away by itself after promo.until. No backlink ask (paid placements need none).
const ADULT = /\b(casinos?|gambling|gamble|sportsbooks?|igaming|i-gaming|online poker|poker sites?|betting (?:sites?|tips|odds|platforms?|niche)|sports betting|porn\w*|xxx|escorts?|nsfw|onlyfans|sex ?toys?|adult (?:content|sites?|niche|entertainment|industry|toys?|websites?|dating))\b/i;
const AGENCY_STRONG = [
  // singular, and not "built for marketing agencies" (a vendor whose customers are agencies)
  /(?<!\b(?:for|helps?|serving)\s+(?:[\w-]+\s+){0,2})\b(?:seo|digital marketing|marketing|link[- ]?building|outreach|content marketing|content|pr|growth|performance marketing|backlink)\s+agency\b/i,
  /\b(?:our|my) agency\b/i,
  /\bwe(?:'re| are) an? (?:[\w-]+ ){0,3}agency\b/i,
  /\blink[- ]?building\b/i,
  /\bguest[- ]?post(?:s|ing)?\b/i,
  /\bsponsored (?:posts?|articles?|content|placements?)\b/i,
  /\blink insertions?\b/i,
  /\bniche edits?\b/i,
  /\bon behalf of (?:our|my|a|one of our) clients?\b/i,
];
// "our clients" alone is how vendors talk about their customers ("our clients love the dashboard"); it counts only next to
// placement words.
const OUR_CLIENTS = /\bour clients?'?\b/i;
const PLACEMENT = /\b(backlinks?|dofollow|do-follow|articles?|publish(?:ing)?|placements?|anchor(?: text)?|write for us|outreach|domain authority|\bDA\b|\bDR\b)\b/i;
export function agencyKind(text) {
  const t = String(text || "");
  if (!t.trim()) return null;
  if (ADULT.test(t)) return "adult";
  if (AGENCY_STRONG.some((re) => re.test(t))) return "agency";
  if (OUR_CLIENTS.test(t) && PLACEMENT.test(t)) return "agency";
  return null;
}

const cents = (x) => Math.round(x * 100) / 100;
export function promoOn(promo, now = Date.now()) {
  return !!(promo && promo.until && now <= Date.parse(`${promo.until}T22:59:59Z`)); // inclusive, Europe/Amsterdam
}
/** Sequential: list -> promo -> bundle (pages) -> agency, rounded to cents at each step (Seb, 20 Dec 2026: "Na elkaar"). */
export function agencyPriceOf(list, { promo = null, bundle = [], agencyPct = 10, pages = 1, now = Date.now() } = {}) {
  let p = Number(list);
  if (promoOn(promo, now)) p = cents(p * (100 - promo.pct) / 100);
  let b = 0; for (const [k, pct] of bundle || []) if (pages >= k) b = pct;
  if (b) p = cents(p * (100 - b) / 100);
  if (agencyPct) p = cents(p * (100 - agencyPct) / 100);
  return p;
}

const euroOf = (nl) => (n) => { const s = Number.isInteger(n) ? String(n) : n.toFixed(2); return `€${nl ? s.replace(".", ",") : s}`; };
const untilOf = (iso, nl) => { const d = new Date(`${iso}T12:00:00Z`); return `${d.getUTCDate()} ${d.toLocaleString(nl ? "nl-NL" : "en-GB", { month: "long", timeZone: "UTC" })}`; };

/**
 * The agency reply as blocks. site: { name, lang, topic? }; prices: the site's ladder (#1 first); promo/bundle as in
 * OFFER_DATA; agencyPct from ladder.json agency.pct. kind "adult" gives the plain thanks.
 */
export function agencyBlocks({ kind = "agency", greeting = "Hey,", site, prices, promo = null, bundle = [], agencyPct = 10, now = Date.now(), signature }) {
  const nl = site.lang === "nl";
  const euro = euroOf(nl);
  const S = site.name;
  const out = [greeting];
  if (kind === "adult") {
    out.push(nl ? `Bedankt voor je bericht aan ${S}. Dit onderwerp past niet bij ${S}, dus hier kunnen we niets mee.` : `Thanks for your message to ${S}. This topic is not a fit for ${S}, so we will pass on it.`);
    out.push(signature);
    return out;
  }
  const top = Number(prices[0]);
  const low = Number(prices[prices.length - 1]);
  const on = promoOn(promo, now);
  const promoTop = on ? agencyPriceOf(top, { promo, agencyPct: 0, now }) : top;
  const ag1 = agencyPriceOf(top, { promo, bundle, agencyPct, now });
  const ag2 = agencyPriceOf(top, { promo, bundle, agencyPct, pages: 2, now });
  const tiers = bundle || [];
  const topic = site.topic ? `: ${site.topic}` : "";
  if (nl) {
    out.push(`Bedankt voor je bericht aan ${S}. Ja, we accepteren gastartikelen als het onderwerp past bij ${S}${topic}. We lezen elk artikel voordat het live gaat en vragen soms om aanpassingen. Geen casino, gokken of adult.`);
    out.push(`Een gastartikel kost hetzelfde als een #1-positie: ${euro(top)} per artikel${on ? `, ${euro(promoTop)} tot ${untilOf(promo.until, true)} met onze ${promo.label.toLowerCase()}korting` : ""}. De link mag dofollow zijn. Betaalde posities op onze rankingpagina's gaan van #10 voor ${euro(low)} tot #1 voor ${euro(top)} per jaar${on ? `, tot ${untilOf(promo.until, true)} ${promo.pct}% goedkoper` : ""}${tiers.length ? `, en twee of meer pagina's geven ${tiers[0][1]}% tot ${tiers[tiers.length - 1][1]}% korting op het totaal` : ""}.`);
    out.push(`Als bureau krijg je er nog ${agencyPct}% korting bovenop, na ${on ? `de ${promo.label.toLowerCase()}korting en ` : ""}de bundelkorting: een gastartikel of #1 kost dan ${euro(ag1)} (${euro(promoTop)}${on ? ` ${promo.label.toLowerCase()}prijs` : ""} min ${agencyPct}%), en met twee pagina's ${euro(ag2)} per pagina.`);
    out.push(`Stuur het onderwerp of de pagina die je klant in gedachten heeft, dan laat ik je de open posities en de exacte prijs weten.`);
  } else {
    out.push(`Thanks for getting in touch with ${S}. Yes, we accept guest posts when the topic fits ${S}${topic}. We read every article before it goes live and may ask for edits. No casino, gambling or adult topics.`);
    out.push(`A guest post costs the same as a #1 position: ${euro(top)} per post${on ? `, ${euro(promoTop)} with our ${promo.label || "holiday"} offer until ${untilOf(promo.until, false)}` : ""}. The link can be dofollow. Paid positions on our ranking pages go from #10 at ${euro(low)} up to #1 at ${euro(top)} a year${on ? `, ${promo.pct}% off until ${untilOf(promo.until, false)}` : ""}${tiers.length ? `, and two pages or more get ${tiers[0][1]}% to ${tiers[tiers.length - 1][1]}% off the total` : ""}.`);
    out.push(`As an agency you get an extra ${agencyPct}% off on top of ${on ? `the ${promo.label || "holiday"} price and ` : ""}the bundle discount: a guest post or a #1 position is then ${euro(ag1)} (${euro(promoTop)}${on ? ` ${promo.label || "holiday"} price` : ""} minus ${agencyPct}%), and with two pages ${euro(ag2)} per page.`);
    out.push(`Send the topic or the page your client has in mind, and I will reply with the open positions and the exact price.`);
  }
  out.push(signature);
  return out;
}
export const agencySubject = (kind, siteName, nl = false) => (kind === "adult" ? (nl ? "Bedankt voor je bericht" : "Thanks for your message") : nl ? `Gastartikelen en posities op ${siteName}` : `Guest posts and positions on ${siteName}`);
