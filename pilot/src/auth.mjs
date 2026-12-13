import { body, HttpError, json, textField } from './http.mjs';

const remoteName='__Secure-neon-auth.session_token';
const localName='__Host-nvip_staging';
export const resetMessage='If your account exists, check your email to reset your password';
export const loginMessage='Username or password is incorrect';
export function mailEnabled(env) {
  return Boolean(env.NEON_AUTH_URL && (env.MAIL_MODE==='verified-domain' || env.PILOT_MAIL_RECIPIENTS?.trim()));
}
export function verificationMode(env) { return env.MAIL_MODE==='verified-domain'?'link':'code'; }
function allowMail(env,email) {
  const allowed=(env.PILOT_MAIL_RECIPIENTS||'').split(',').map(x=>x.trim().toLowerCase());
  return mailEnabled(env) && (env.MAIL_MODE==='verified-domain'||allowed.includes(email.toLowerCase()));
}
function cookie(request) {
  const match=(request.headers.get('Cookie')||'').split(';').map(x=>x.trim()).filter(x=>x.startsWith(localName+'='));
  if(match.length!==1) return '';
  const token=match[0].slice(localName.length+1);
  return token && token.length<4096 && !/[\s;,]/.test(token) ? remoteName+'='+token : '';
}
function cookies(response) {
  const out=[];
  for(const set of response.headers.getSetCookie()) {
    const fields=set.split(';'); const [key,...v]=fields.shift().split('=');
    if(key!==remoteName) continue;
    const ttl=fields.find(x=>/^\s*max-age=\d+\s*$/i.test(x));
    out.push(localName+'='+v.join('=')+'; Secure; HttpOnly; SameSite=Lax; Path=/'+(ttl?'; '+ttl.trim():''));
  }
  return out;
}
export async function identity(request,env,path,data,method) {
  if(!env.NEON_AUTH_URL) throw new HttpError(503,'Staging identity is not configured.');
  const url=new URL(env.NEON_AUTH_URL);
  if(url.protocol!=='https:' || !/\.(neon\.tech|neon\.com)$/.test(url.hostname)) throw new HttpError(503,'Invalid identity host configuration.');
  url.pathname=url.pathname.replace(/\/$/,'')+'/'+path;
  const h=new Headers({ 'Accept':'application/json','Origin':env.PUBLIC_ORIGIN });
  const c=cookie(request);
  if(c) h.set('Cookie',c);
  if(data) h.set('Content-Type','application/json');
  const response=await fetch(url,{method:method||(data?'POST':'GET'),headers:h,body:data?JSON.stringify(data):undefined,redirect:'manual',signal:AbortSignal.timeout(10000)});
  return { status:response.status, data:await response.json().catch(()=>null), cookies:cookies(response) };
}
export function publicProfile(row) {
  return {user_id:row.user_id,name:row.display_name,email:row.email_key,role:row.role==='student'?'explorer':'researcher',email_verified:row.email_verified};
}
async function mapped(sql,user) {
  const rows=await sql('SELECT user_id,display_name,email_key,role,active FROM nvip.people WHERE auth_subject=$1',[user.id]);
  const row=rows[0];
  return row?.active ? {...row,email_verified:user.emailVerified===true} : null;
}
export async function principal(request,env,sql,provider=identity) {
  if(!cookie(request)) return null;
  const session=await provider(request,env,'get-session',null);
  if(session.status>=500) throw new HttpError(503,'Account verification is unavailable.');
  const user=session.data?.user;
  if(session.status!==200 || !user?.id || session.data?.session?.userId!==user.id) return null;
  const issued=Date.parse(session.data.session.createdAt);
  const expires=Date.parse(session.data.session.expiresAt);
  if(!Number.isFinite(issued)||!Number.isFinite(expires)||expires<=Date.now()) return null;
  const [epoch]=await sql('SELECT nvip.password_changed($1) AS changed',[user.id]);
  if(epoch?.changed && issued<Date.parse(epoch.changed)) return null;
  return mapped(sql,user);
}
export async function account(request,env,sql,action,provider=identity) {
  if(action==='me' && request.method==='GET') {
    const row=await principal(request,env,sql,provider);
    return json({user:row ? publicProfile(row) : null});
  }
  if(request.method!==(action==='profile'?'PATCH':'POST')) throw new HttpError(405,'Unsupported method.');
  const input=await body(request);
  if(action==='forgot-password') {
    const email=textField(input.email,320,'email');
    if(!allowMail(env,email)) return json({message:resetMessage},202);
    const data=await provider(request,env,'request-password-reset',{email,redirectTo:env.PUBLIC_ORIGIN+'/account/recover'});
    if(data.status>=500||data.status===429) throw new HttpError(503,'Recovery email is temporarily unavailable.');
    return json({message:resetMessage},202);
  }
  if(action==='verify-email') {
    const email=textField(input.email,320,'email').toLowerCase(), code=input.code;
    if(!allowMail(env,email)||verificationMode(env)!=='code'||typeof code!=='string'||!/^\d{6}$/.test(code))
      throw new HttpError(400,'The verification code is invalid or expired.');
    const res=await provider(request,env,'email-otp/verify-email',{email,otp:code});
    if(res.status>=500) throw new HttpError(503,'Verification is temporarily unavailable.');
    if(res.status>=400) throw new HttpError(400,'The verification code is invalid or expired.');
    // Verify first. A separate managed sign-in creates the normal mapped application session.
    return json({message:'Email verified. Sign in.'});
  }
  if(action==='reset-password') {
    const password=input.new_password;
    if(typeof password!=='string'||password.length<12||password.length>128) throw new HttpError(400,'Use 12 to 128 characters.');
    const res=await provider(request,env,'reset-password',{token:textField(input.token,1000,'reset link'),newPassword:password});
    if(res.status>=500) throw new HttpError(503,'Account recovery is temporarily unavailable.');
    if(res.status>=400) throw new HttpError(400,'This recovery link is invalid or has expired.');
    return json({message:'Password updated. Sign in again.'},200,[localName+'=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax']);
  }
  if(action==='logout') {
    const res=await provider(request,env,'sign-out',{});
    if(res.status>=500) throw new HttpError(503,'Sign-out could not be confirmed.');
    return json({user:null},200,[localName+'=; Path=/; Max-Age=0; Secure; HttpOnly; SameSite=Lax']);
  }
  if(action==='register'||action==='login') {
    const register=action==='register';
    if(!register && (typeof input.email!=='string'||!input.email.trim()||input.email.length>320||typeof input.password!=='string'||!input.password||input.password.length>128)) throw new HttpError(401,loginMessage);
    const email=textField(input.email,320,'email').toLowerCase();
    if(typeof input.password!=='string'||!input.password||input.password.length>128) throw new HttpError(400,'Check your credentials.');
    if(register && (input.password.length<12||!['researcher','explorer','student'].includes(input.role))) throw new HttpError(400,'Check the password and role.');
    const name=register?textField(input.name,200,'display name'):null;
    if(register && !allowMail(env,email)) throw new HttpError(403,'Registration is currently restricted to pilot participants.');
    // Existing legacy addresses must be linked by the verified recovery migration.
    if(register && (await sql('SELECT 1 FROM nvip.people WHERE email_key=$1',[email])).length)
      throw new HttpError(409,'Could not create this account.');
    const res=await provider(request,env,register?'sign-up/email':'sign-in/email',register?
        {name,email,password:input.password,callbackURL:env.PUBLIC_ORIGIN+'/hub'}:{email,password:input.password});
    if(res.status>=500) throw new HttpError(503,'Account provider is unavailable.');
    if(res.status===429) throw new HttpError(429,'Too many attempts. Try again later.');
    if(res.status>=400) throw new HttpError(register?400:401,register?'Could not create this account.':loginMessage);
    const u=res.data?.user;
    if(!u?.id || u.email?.toLowerCase()!==email) throw new HttpError(503,'Invalid identity response.');
    if(register) {
      await sql('INSERT INTO nvip.people(user_id,auth_subject,email_key,display_name,role) VALUES($1,$2,$3,$4,$5) ON CONFLICT(auth_subject) DO NOTHING',
               [crypto.randomUUID(),u.id,email,name,input.role==='researcher'?'researcher':'student']);
    }
    let row=await mapped(sql,u);
    if(!register && !row && u.emailVerified===true && allowMail(env,email)) {
      await sql('INSERT INTO nvip.people(user_id,auth_subject,email_key,display_name,role) VALUES($1,$2,$3,$4,$5) ON CONFLICT DO NOTHING',
                [crypto.randomUUID(),u.id,email,String(u.name||email).slice(0,200),'student']);
      row=await mapped(sql,u);
    }
    if(!row) throw new HttpError(403,'Verified account recovery is required to link this identity.');
    if(!res.cookies.length) return json({user:null,verification_required:true},202);
    return json({user:publicProfile(row)},register?201:200,res.cookies);
  }
  const row=await principal(request,env,sql,provider);
  if(!row) throw new HttpError(401,'Sign in to manage your account.');
  if(action==='send-verification') {
    if(!allowMail(env,row.email_key)) throw new HttpError(403,'Verification is currently restricted to pilot participants.');
    const byCode=verificationMode(env)==='code';
    const res=byCode?await provider(request,env,'email-otp/send-verification-otp',{email:row.email_key,type:'email-verification'}):
      await provider(request,env,'send-verification-email',{email:row.email_key,callbackURL:env.PUBLIC_ORIGIN+'/account'});
    if(res.status>=400) throw new HttpError(503,'Verification email is temporarily unavailable.');
    return json({message:byCode?'Check your email for a verification code.':'Check your email for a verification link.'});
  }
  if(action==='profile') {
    if('email' in input || 'role' in input) throw new HttpError(403,'Account role and email cannot be changed here.');
    const name=textField(input.name,200,'display name');
    await sql('UPDATE nvip.people SET display_name=$2 WHERE user_id=$1',[row.user_id,name]);
    return json({user:publicProfile({...row,display_name:name})});
  }
  if(action==='password') {
    if(typeof input.new_password!=='string'||input.new_password.length<12||input.new_password.length>128||typeof input.current_password!=='string') throw new HttpError(400,'Check both passwords.');
    const res=await provider(request,env,'change-password',{currentPassword:input.current_password,newPassword:input.new_password,revokeOtherSessions:true});
    if(res.status>=400) throw new HttpError(res.status>=500?503:400,'Could not change the password.');
    return json({user:publicProfile(row)},200,res.cookies);
  }
  throw new HttpError(404,'Unknown account operation.');
}
