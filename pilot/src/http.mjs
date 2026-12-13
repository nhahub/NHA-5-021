export class HttpError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}
export function json(value, status = 200, cookies = []) {
  const h = new Headers({ 'content-type':'application/json; charset=utf-8', 'cache-control':'no-store', 'x-content-type-options':'nosniff' });
  for (const cookie of cookies) h.append('Set-Cookie', cookie);
  return new Response(JSON.stringify(value), { status, headers:h });
}
export async function readBytes(request, maximum) {
  const n = Number(request.headers.get('Content-Length'));
  if (n > maximum) throw new HttpError(413,'Request is too large.');
  const reader=request.body?.getReader();
  if (!reader) throw new HttpError(400,'Expected a request body.');
  const parts=[]; let length=0;
  for (;;) {
    const { done, value }=await reader.read();
    if (done) break;
    length+=value.length;
    if (length>maximum) { await reader.cancel(); throw new HttpError(413,'Request is too large.'); }
    parts.push(value);
  }
  const result=new Uint8Array(length); let offset=0;
  for (const p of parts) { result.set(p,offset); offset+=p.length; }
  return result;
}
export async function body(request,maximum=32768) {
  if (request.headers.get('content-type')?.split(';')[0].trim()!=='application/json') throw new HttpError(415,'Use application/json.');
  const raw=await readBytes(request,maximum);
  try {
    const obj=JSON.parse(new TextDecoder().decode(raw));
    if (!obj || typeof obj!=='object'||Array.isArray(obj)) throw Error();
    return obj;
  } catch { throw new HttpError(400,'Expected a JSON object.'); }
}
export async function digest(value) {
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(value));
  return Array.from(new Uint8Array(bytes),n=>n.toString(16).padStart(2,'0')).join('');
}
export function textField(value, maximum, label) {
  if(typeof value!=='string'||!value.trim()||value.length>maximum) throw new HttpError(400,'Invalid '+label+'.');
  return value.trim();
}
export function integer(value, min, max) {
  if(!/^\d+$/.test(String(value))||!Number.isSafeInteger(Number(value))||value<min||value>max) throw new HttpError(400,'Invalid pagination.');
  return Number(value);
}
export function trustedMutation(request,origin) {
  const site=request.headers.get('Sec-Fetch-Site');
  if (request.headers.get('Origin')!==origin || site && site!=='same-origin') throw new HttpError(403,'Submit through the website.');
}
