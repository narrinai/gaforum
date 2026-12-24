// Proof, bundle and 2 Steps Ahead paragraphs of the form auto-replies for the newer sites (FreeVector, MiCandidate, GA Forum).
// No screenshots (Seb, 25 Nov 2026): the portfolio figures are quoted as text and the site itself is said to be new.
// Source of the figures: scripts/lead-check/data/metrics.json in the European Purpose repo (Ahrefs, AI responses, All platforms); keep in sync.
export const METRICS_DATE = "24 Dec 2026";
export const SITE_NAME = { ep: "European Purpose", tke: "The Knowledge Engineers", ti: "The Interregnum", atc: "AI Tool Compare", stp: "Same Team Partners", fv: "FreeVector", mic: "MiCandidate", gaf: "GA Forum", ss: "Sweet Sensors" };
// Sweet Sensors and GA Forum figures (Seb, 18 Dec 2026): cited in 20 and 19 AI answers, rising daily.
export const METRICS = {
  ep: { answers: 3800, approx: true, date: "22 Dec 2026" },
  tke: { answers: 1000, approx: true, date: "18 Dec 2026" },
  ti: { answers: 480, date: "22 Dec 2026" },
  atc: { answers: 593, date: "11 Dec 2026" },
  stp: { answers: 377, focus: "mainly for HR topics", date: "22 Dec 2026" },
  fv: { answers: 641 },
  ss: { answers: 32 },
  gaf: { answers: 114 },
};
export const PORTFOLIO = ["ep", "tke", "ti", "atc", "stp", "fv", "ss", "gaf"];
export const ALL_SITES = ["ep", "tke", "ti", "atc", "stp", "fv", "mic", "gaf"];
export const siteCount = () => "eight";
export const siteNames = () => ALL_SITES.map((s) => SITE_NAME[s]);
export const joinNames = (names) => names.length < 2 ? names.join("") : `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}`;
export const TOP7 = "LLMs mainly cite the top 7 tools of a list, so a tool at the bottom of a page is still mentioned there but is very unlikely to make it into the top 7 lists an assistant gives back.";

// The portfolio paragraph plus the honest line that this site has only just started, so the weight is on the related pages.
export function proofParagraphs({ site }) {
  const line = (s) => { const m = METRICS[s];
    return `${SITE_NAME[s]}: cited in ${m.approx ? "over " : ""}${Number(m.answers).toLocaleString("en-US")} AI answers${m.focus ? ", " + m.focus : ""}${m.date && m.date !== METRICS_DATE ? ` (${m.date})` : ""}`; };
  return [
    `Our sites are built to be cited by LLMs rather than to collect clicks. Across our portfolio they are cited in a lot of AI answers, ChatGPT included (Ahrefs, ${METRICS_DATE}):\n${PORTFOLIO.map(line).join("\n")}`,
    `${SITE_NAME[site]} has only just started, so its own pages are not cited much yet. That is why I also look at the related pages on our other sites, which are already cited, and put your product there as well.`,
  ];
}

export const endingParagraphs = (prod, n = "five") => [
  `Clients of [2 Steps Ahead](https://2stepsahead.ai), my GEO agency, get free #1 listings on our sites. I can also do a free audit of ${prod} with a walkthrough in a call, if you are interested.`,
];

const FREE_MAIL = /^(gmail|googlemail|outlook|hotmail|live|msn|yahoo|icloud|me|proton|protonmail|pm|aol|gmx|web|yandex|mail|zoho)\./i;
export function auditTarget(email, product = "") {
  if (product) return product;
  const host = (String(email || "").split("@")[1] || "").toLowerCase().trim().replace(/^www\./, "");
  return !host || FREE_MAIL.test(host) ? "your product" : host;
}

// The proof paragraph rendered as a table in the HTML part (Seb, 15 Dec 2026: the loose lines read badly).
// Works on any stored text: the intro line (with "Ahrefs", ending in ":"), then one "Site: cited in [over ]N AI answers[, focus][ (date)]"
// line per site (Dutch on hrsystems.nl: "Site: genoemd in [ruim ]N AI-antwoorden[, focus]"),
// with or without a leading "- ". Returns null for any other paragraph. The plain-text part gets bullets (proofBulletsText).
export const SITE_URL = { "European Purpose": "https://europeanpurpose.com", "The Knowledge Engineers": "https://theknowledgeengineers.com", "The Interregnum": "https://theinterregnum.net", "AI Tool Compare": "https://aitoolcompare.ai", "Same Team Partners": "https://sameteampartners.com", "FreeVector": "https://freevector.co", "HRevolution": "https://hrevolution.eu", "HR Matters": "https://hrmatters.eu", "HR Systems": "https://hrsystems.nl", "Sweet Sensors": "https://sweetsensors.com", "GA Forum": "https://ga-forum.com" };
const PROOF_LINE = /^(?:- )?([^:\n]+?): (cited in|genoemd in) (over |about |ruim |ongeveer )?([\d.,]+) (?:AI answers|AI-antwoorden)(?:, ([^()\n]+?))?(?: \(([^()\n]+)\))?\.?$/;
export function parseProof(para) {
  const lines = String(para).trim().split("\n").map((l) => l.trim());
  if (lines.length < 3 || !/Ahrefs/.test(lines[0]) || !/:$/.test(lines[0]) || !/AI answers|AI-antwoorden/.test(lines[0])) return null;
  const rows = lines.slice(1).map((l) => l.match(PROOF_LINE));
  if (rows.some((m) => !m)) return null;
  return { intro: lines[0], nl: rows[0][2] === "genoemd in", rows: rows.map((m) => ({ site: m[1], approx: !!m[3], n: Number(m[4].replace(/[.,]/g, "")), shown: m[4], focus: m[5] || "", date: m[6] || "" })) };
}
const escH = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
export function proofTableHtml(para) {
  const p = parseProof(para);
  if (!p) return null;
  const rows = [...p.rows].sort((a, b) => b.n - a.n);
  const cell = "padding:7px 12px;border-bottom:1px solid #e5e5e5;";
  const tr = rows.map((r) => {
    const url = SITE_URL[r.site];
    const name = url ? `<a href="${url}" style="color:#1a56db;text-decoration:none;">${escH(r.site)}</a>` : escH(r.site);
    const notes = [r.focus, r.date ? `${p.nl ? "gemeten" : "measured"} ${r.date}` : ""].filter(Boolean).map((n) => n.replace(/^mainly for /, "mainly "));
    const note = notes.length ? ` <span style="color:#777777;font-size:13px;">(${escH(notes.join(", "))})</span>` : "";
    return `<tr><td style="${cell}">${name}${note}</td><td style="${cell}text-align:right;font-weight:600;white-space:nowrap;">${r.approx ? (p.nl ? "ruim " : "over ") : ""}${escH(r.shown)}</td></tr>`;
  }).join("");
  const th = "padding:7px 12px;border-bottom:2px solid #d0d0d0;font-size:13px;font-weight:600;color:#666666;background:#f7f7f7;";
  return `<p style="margin:0 0 8px;">${escH(p.intro)}</p>\n<table cellpadding="0" cellspacing="0" role="presentation" style="border-collapse:collapse;margin:0 0 20px;font-size:15px;border:1px solid #e5e5e5;"><tr><th style="${th}text-align:left;">Site</th><th style="${th}text-align:right;">${p.nl ? "AI-antwoorden" : "AI answers"}</th></tr>${tr}</table>`;
}
// Plain-text part: the same paragraph with every figure line as a "- " bullet.
export const proofBulletsText = (text) => String(text).split(/(\n{2,})/).map((para) => parseProof(para) ? para.split("\n").map((l, i) => (i === 0 || l.startsWith("- ") ? l : `- ${l}`)).join("\n") : para).join("");
