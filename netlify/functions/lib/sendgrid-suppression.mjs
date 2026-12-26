// K82 (Seb, 26 Dec 2026): the form auto-reply skips addresses that are already on the
// SendGrid bounce or invalid-email suppression list, to protect the sending reputation.
// Fail open: any error, non-OK answer or a lookup slower than 2 s counts as "not listed".
// The API key is only sent as the Authorization header, never logged.
export async function onSendGridSuppressionList(email, apiKey, fetchImpl = fetch) {
  const addr = String(email || "").trim();
  if (!addr || !apiKey) return false;
  const one = async (kind) => {
    try {
      const res = await fetchImpl(`https://api.sendgrid.com/v3/suppression/${kind}/${encodeURIComponent(addr)}`, {
        headers: { Authorization: `Bearer ${apiKey}` },
        signal: AbortSignal.timeout(2000),
      });
      if (!res.ok) return false;
      const list = await res.json();
      return Array.isArray(list) && list.length > 0;
    } catch {
      return false;
    }
  };
  const [bounced, invalid] = await Promise.all([one("bounces"), one("invalid_emails")]);
  return bounced || invalid;
}
