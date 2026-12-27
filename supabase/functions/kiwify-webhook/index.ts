// Supabase Edge Function: no JWT on this endpoint; verified HMAC + authoritative sale lookup.
const env = (key: string) => Deno.env.get(key) || "";
const response = (status: number) => new Response(null, { status });
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
let bearer = "";
let bearerExpires = 0;
const base = "https://public-api.kiwify.com/v1/";
async function token() {
  if (bearer && Date.now() < bearerExpires) return bearer;
  const req = await fetch(base + "oauth/token", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ client_id: env("KIWIFY_CLIENT_ID"), client_secret: env("KIWIFY_CLIENT_SECRET") }),
    signal: AbortSignal.timeout(10000),
  });
  if (!req.ok) throw new Error("OAuth");
  const data = await req.json();
  if (!data.access_token) throw new Error("OAuth");
  bearer = String(data.access_token);
  bearerExpires = Date.now() + Math.min(Number(data.expires_in) || 3600, 72 * 3600) * 1000 - 60000;
  return bearer;
}
async function verify(raw: ArrayBuffer, signature: string, secret: string) {
  if (!/^[0-9a-f]{40}$/.test(signature) || secret.length < 16) return false;
  const key = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-1" }, false, ["verify"]);
  const bytes = Uint8Array.from(signature.match(/../g)!, (s) => parseInt(s, 16));
  return crypto.subtle.verify("HMAC", key, bytes, raw);
}
Deno.serve(async (req) => {
  if (req.method !== "POST") return response(405);
  if (env("PAYMENTS_ENABLED") !== "true") return response(503);
  const required = ["KIWIFY_WEBHOOK_TOKEN","KIWIFY_PRODUCT_ID","KIWIFY_CLIENT_ID","KIWIFY_CLIENT_SECRET",
    "KIWIFY_ACCOUNT_ID","SUPABASE_URL","SUPABASE_SERVICE_ROLE_KEY"];
  if (required.some((k) => !env(k))) return response(503);
  try {
    if (Number(req.headers.get("content-length") || 0) > 262144) return response(413);
    const raw = await req.arrayBuffer();
    if (raw.byteLength > 262144) return response(413);
    const signature = new URL(req.url).searchParams.get("signature") || "";
    if (!await verify(raw, signature, env("KIWIFY_WEBHOOK_TOKEN"))) return response(401);
    const event = JSON.parse(new TextDecoder().decode(raw));
    if (!["order_approved","order_refunded","chargeback"].includes(event.webhook_event_type)) return response(204);
    const id = String(event.order_id || "");
    if (!uuid.test(id)) return response(400);
    const saleRes = await fetch(base + "sales/" + id, {
      headers: { Authorization: "Bearer " + await token(), "x-kiwify-account-id": env("KIWIFY_ACCOUNT_ID") },
      signal: AbortSignal.timeout(12000),
    });
    // Fake test ids, unknown orders and invalid authorization never grant access.
    if (saleRes.status === 404) return response(204);
    if (saleRes.status === 401) { bearer = ""; return response(503); }
    if (!saleRes.ok) return response(503);
    const sale = await saleRes.json();
    if (sale.id !== id || sale.product?.id !== env("KIWIFY_PRODUCT_ID")) return response(204);
    const email = String(sale.customer?.email || "").trim().toLowerCase();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email) || email.length>254 ||
        !Number.isFinite(Date.parse(sale.updated_at || ""))) return response(400);
    let state = "";
    if (["refunded","chargedback"].includes(sale.status)) {
      state = "revoked";
    } else if (["paid","approved"].includes(sale.status) &&
               sale.payment?.charge_currency === "BRL" &&
               sale.payment?.charge_amount === 500 && sale.refunded_at === null) {
      if (event.webhook_event_type !== "order_approved") return response(503); // wait for provider's updated state
      state = "paid";
    } else return response(204);
    const saved = await fetch(env("SUPABASE_URL") + "/rest/v1/rpc/record_verified_payment", {
      method: "POST", headers: { "Content-Type":"application/json",
        apikey:env("SUPABASE_SERVICE_ROLE_KEY"), Authorization:"Bearer " + env("SUPABASE_SERVICE_ROLE_KEY") },
      body: JSON.stringify({p_order:id,p_email:email,p_state:state,p_updated:sale.updated_at}),
      signal: AbortSignal.timeout(8000),
    });
    return response(saved.ok ? 204 : 503);
  } catch {
    // Never log the body, credentials or customer data.
    return response(503);
  }
});
