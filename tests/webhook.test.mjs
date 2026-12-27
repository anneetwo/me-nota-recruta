import test from 'node:test';
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';

const env = {
  PAYMENTS_ENABLED:'true', KIWIFY_WEBHOOK_TOKEN:'kiwify-token-de-teste', KIWIFY_PRODUCT_ID:'product-test',
  KIWIFY_CLIENT_ID:'fake', KIWIFY_CLIENT_SECRET:'fake', KIWIFY_ACCOUNT_ID:'fake',
  SUPABASE_URL:'https://test.invalid', SUPABASE_SERVICE_ROLE_KEY:'fake'
};
let handle;
globalThis.Deno = {env:{get:k=>env[k]},serve:h=>{handle=h;}};
const order_id='9b1c2d3e-0000-4000-8000-000000000001';
let sale, saved;
function reset() {
  saved=[];
  sale={id:order_id,product:{id:'product-test'},customer:{email:'Buyer@example.test'},
    status:'paid',payment:{charge_currency:'BRL',charge_amount:500},refunded_at:null,updated_at:'2026-12-27T09:00:00Z'};
}
globalThis.fetch=async (url,opts)=>{
  if (url.endsWith('oauth/token')) return Response.json({access_token:'fake',expires_in:3600});
  if (url.includes('/sales/')) return sale ? Response.json(sale):new Response(null,{status:404});
  if (url.endsWith('record_verified_payment')) {saved.push(JSON.parse(opts.body)); return new Response(null,{status:204});}
  throw new Error('Unexpected URL');
};
await import('../supabase/functions/kiwify-webhook/index.ts');
function request(event='order_approved',valid=true) {
  const body=JSON.stringify({order_id,order_status:'paid',webhook_event_type:event});
  const signature=valid ? createHmac('sha1',env.KIWIFY_WEBHOOK_TOKEN).update(body).digest('hex'):'0'.repeat(40);
  return new Request('https://test.invalid/?signature='+signature,{method:'POST',body});
}
test('confirmed order grants one normalized payment record',async()=>{
  reset(); assert.equal((await handle(request())).status,204);
  assert.equal(saved.length,1); assert.equal(saved[0].p_state,'paid'); assert.equal(saved[0].p_email,'buyer@example.test');
});
test('wrong HMAC, amount, product or pending cannot grant',async()=>{
  reset(); assert.equal((await handle(request('order_approved',false))).status,401);
  sale.payment.charge_amount=499; await handle(request()); assert.equal(saved.length,0);
  reset(); sale.product.id='mentoring'; await handle(request()); assert.equal(saved.length,0);
  reset(); sale.status='waiting_payment'; await handle(request()); assert.equal(saved.length,0);
});
test('refund, chargeback and replay read provider status',async()=>{
  reset(); sale.status='refunded'; await handle(request('order_approved')); assert.equal(saved[0].p_state,'revoked');
  reset(); sale.status='chargedback'; await handle(request('chargeback')); assert.equal(saved[0].p_state,'revoked');
});
test('unknown order or disabled environment cannot grant',async()=>{
  reset(); sale=null; await handle(request()); assert.equal(saved.length,0);
  reset(); env.PAYMENTS_ENABLED='false'; assert.equal((await handle(request())).status,503);
  assert.equal(saved.length,0); env.PAYMENTS_ENABLED='true';
});
