export async function api(path, body, { background = false } = {}) {
  const r = await fetch("/api" + path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json", "X-ScamTrap": "1", ...(background && { "X-Background": "1" }) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await r.json().catch(() => ({}));
  if (r.status === 401 && path !== "/login") window.dispatchEvent(new Event("signed-out"));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "The request failed. Check the fields and try again.");
  return data;
}
const LABELS = {
  kyc_update: "KYC update", upi: "UPI ID", bank: "Bank account", ifsc: "IFSC", url: "Link", phone: "Phone",
  en: "English", ta: "Tamil", tanglish: "Tanglish", job_task: "Job or task scam", investment: "Investment scam",
  loan: "Loan scam", lottery: "Lottery scam", unclassified: "Not classified",
};
export const label = (s) => LABELS[s] || (s[0].toUpperCase() + s.slice(1)).replaceAll("_", " ");
export const time = (ts) => new Date(ts).toLocaleTimeString("en-IN", { timeZone: "Asia/Kolkata", hour: "2-digit", minute: "2-digit", second: "2-digit" });
// Suspect links are shown broken on purpose so nobody opens one by accident.
export const safe = (kind, v) => (kind === "url" ? v.replace(/^http/, "hxxp").replaceAll(".", "[.]") : v);
