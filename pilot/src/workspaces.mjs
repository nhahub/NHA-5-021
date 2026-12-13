import { body, digest, HttpError, json, textField } from './http.mjs';

export function researcher(row) {
  if(!row) throw new HttpError(401,'A valid account session is required.');
  if(row.role!=='researcher'||!row.email_verified) throw new HttpError(403,'A verified Researcher account is required.');
}
const uuid=/^[\da-f]{8}-[\da-f]{4}-[\da-f]{4}-[\da-f]{4}-[\da-f]{12}$/i;
export async function workspaces(request,url,sql,row) {
  researcher(row);
  const path=url.pathname, uid=row.user_id;
  const query=`SELECT w.workspace_id AS id,w.title,w.created_at,m.owner FROM nvip.workspaces w
    JOIN nvip.members m USING(workspace_id) WHERE m.user_id=$1`;
  if(path==='/api/workspaces'&&request.method==='GET') return json({workspaces:await sql(query+' ORDER BY w.created_at,w.workspace_id',[uid])});
  const input=request.method==='POST'?await body(request):{};
  if(path==='/api/workspaces'&&request.method==='POST') {
    const title=textField(input.title,160,'workspace title'),id=crypto.randomUUID();
    await sql(`WITH w AS (INSERT INTO nvip.workspaces(workspace_id,title) VALUES($1,$2) RETURNING *),
      m AS (INSERT INTO nvip.members SELECT workspace_id,$3,true FROM w RETURNING owner)
      SELECT w.workspace_id AS id,w.title,w.created_at,m.owner FROM w,m`,[id,title,uid]);
    return json({workspaces:await sql(query+' ORDER BY w.created_at,w.workspace_id',[uid])});
  }
  if(path==='/api/workspaces/invites'&&request.method==='POST') {
    if(!uuid.test(input.workspace_id)) throw new HttpError(400,'Invalid workspace.');
    const code=btoa(String.fromCharCode(...crypto.getRandomValues(new Uint8Array(32)))).replaceAll('+','-').replaceAll('/','_').replaceAll('=','');
    const rows=await sql(`INSERT INTO nvip.invites(code_hash,workspace_id,expires_at)
        SELECT $1,workspace_id,now()+interval '24 hours' FROM nvip.members WHERE workspace_id=$2 AND user_id=$3 AND owner RETURNING expires_at`,
        [await digest(code),input.workspace_id,uid]);
    if(!rows.length) throw new HttpError(403,'Workspace access denied.');
    return json({code,expires_at:rows[0].expires_at,workspaces:await sql(query+' ORDER BY w.created_at,w.workspace_id',[uid])});
  }
  if(path==='/api/workspaces/join'&&request.method==='POST') {
    if(!/^[a-zA-Z0-9_-]{43}$/.test(input.code||'')) throw new HttpError(400,'Invalid invitation code.');
    const accepted=await sql(`WITH accepted AS (UPDATE nvip.invites SET used_at=now() WHERE code_hash=$1 AND used_at IS NULL AND expires_at>now() RETURNING workspace_id),
      m AS (INSERT INTO nvip.members(workspace_id,user_id) SELECT workspace_id,$2 FROM accepted ON CONFLICT DO NOTHING)
      SELECT workspace_id FROM accepted`,[await digest(input.code),uid]);
    if(!accepted.length) throw new HttpError(400,'Invitation invalid or expired.');
    return json({workspaces:await sql(query+' ORDER BY w.created_at,w.workspace_id',[uid])});
  }
  const id=path.match(/^\/api\/workspaces\/([\da-f-]+)\/messages$/i)?.[1];
  if(!id||!uuid.test(id)) throw new HttpError(404,'Unknown workspace operation.');
  const member=await sql('SELECT 1 FROM nvip.members WHERE workspace_id=$1 AND user_id=$2',[id,uid]);
  if(!member.length) throw new HttpError(403,'Workspace access denied.');
  if(request.method==='GET') {
    const after=url.searchParams.get('after')||'0';
    if(!/^\d{1,19}$/.test(after)||BigInt(after)>9223372036854775807n) throw new HttpError(400,'Invalid cursor.');
    const messages=await sql(`SELECT m.message_id::text,m.author_id,p.display_name AS author_name,m.body,m.created_at FROM nvip.messages m
      JOIN nvip.people p ON m.author_id=p.user_id JOIN nvip.members viewer ON viewer.workspace_id=m.workspace_id AND viewer.user_id=$2
      WHERE m.workspace_id=$1 AND m.message_id>$3::bigint ORDER BY m.message_id LIMIT 100`,[id,uid,after]);
    return json({messages});
  }
  if(request.method!=='POST') throw new HttpError(405,'Unsupported method.');
  const message=textField(input.body,2000,'message');
  if(!uuid.test(input.client_id)) throw new HttpError(400,'Invalid client message ID.');
  const result=await sql(`INSERT INTO nvip.messages(workspace_id,author_id,client_id,body) SELECT workspace_id,user_id,$3,$4
    FROM nvip.members WHERE workspace_id=$1 AND user_id=$2
    ON CONFLICT(workspace_id,author_id,client_id) DO UPDATE SET body=excluded.body WHERE nvip.messages.body=excluded.body RETURNING message_id::text`,
    [id,uid,input.client_id,message]);
  if(!result.length) throw new HttpError(409,'Message ID already used for different text.');
  return json({message_id:result[0].message_id});
}
