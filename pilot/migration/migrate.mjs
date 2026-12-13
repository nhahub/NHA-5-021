import { createHash } from 'node:crypto';
import { createReadStream } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { createInterface } from 'node:readline';
import { resolve, join } from 'node:path';
import { pathToFileURL } from 'node:url';

const migrationFile = name => readFile(new URL(name, import.meta.url), 'utf8');
const tables = {
  people: 'user_id,email_key,display_name,role,active,legacy,preferences,created_at,legacy_updated_at,legacy_last_login_at',
  workspaces: 'workspace_id,title,created_at',
  members: 'workspace_id,user_id,owner',
  invites: 'code_hash,workspace_id,expires_at,used_at',
  messages: 'message_id,workspace_id,author_id,client_id,body,created_at',
  catalog: 'release_sha,mission,candidate_id,priority,score,payload',
  candidates: 'mission,candidate_id,star_id,payload',
  signals: 'signal_id,mission,star_id,candidate_id,payload',
  source_records: 'source_table,source_id,payload',
  source_links: 'source_table,source_id,source_column,target_table,target_id',
};
const summaryFields = 'mission,candidates,host_stars,measured_periods,mean_period_days,signals,mean_signal_baseline_days,linked_signals,unlinked_signals';
const collectionNames = [...Object.keys(tables),'mission_summary'];
const ref = name => (name.startsWith('source_')?'nvip_archive.':'nvip.') + name;
const safe = message => Object.assign(new Error(message), {migration: true});

async function transaction(db, job, readOnly = false) {
  await db.query(readOnly ? 'BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY' : 'BEGIN');
  try {
    const result = await job();
    await db.query('COMMIT');
    return result;
  } catch (err) {
    await db.query('ROLLBACK');
    throw err;
  }
}

async function* batches(path, meta) {
  const stream = createReadStream(path);
  const hash = createHash('sha256');
  stream.on('data', chunk => hash.update(chunk));
  const lines = createInterface({input:stream, crlfDelay:Infinity});
  let rows = [], size = 0, count = 0;
  for await (const line of lines) {
    const bytes = Buffer.byteLength(line);
    if (!bytes || bytes>1024*1024) throw safe('Invalid snapshot row size.');
    if (rows.length && size + bytes > 512*1024) {
      yield '['+rows.join(',')+']';
      rows=[]; size=0;
    }
    rows.push(line); size+=bytes+1; count++;
  }
  if (rows.length) yield '['+rows.join(',')+']';
  if (count!==meta.rows || hash.digest('hex')!==meta.sha256) {
    throw safe('Snapshot checksum or row-count mismatch.');
  }
}

export async function importSnapshot(db, directory) {
  const manifest = JSON.parse(await readFile(join(directory,'manifest.json'),'utf8'));
  if (manifest.format!=='nvip-azure-projection-1' || manifest.source!=='NASA_DB' ||
      !Array.isArray(manifest.unmapped_tables) || manifest.unmapped_tables.length ||
      Object.keys(manifest.tables).sort().join()!==[...collectionNames].sort().join()) {
    throw safe('Unrecognized or incomplete source inventory.');
  }
  return transaction(db, async () => {
    // Serialize migration and freeze existing application writes during comparison.
    await db.query('LOCK TABLE '+Object.keys(tables).map(ref).join(',')+' IN SHARE ROW EXCLUSIVE MODE');
    const counts = {};
    for (const name of collectionNames) {
      const columns = tables[name] || summaryFields;
      const type = ref(name);
      const temp = 'import_'+name;
      await db.query('CREATE TEMP TABLE '+temp+' ON COMMIT DROP AS SELECT '+columns+' FROM '+type+' WITH NO DATA');
      const values = name==='people' ?
        "user_id,email_key,display_name,CASE WHEN role='explorer' THEN 'student' ELSE role END,active,true,preferences,created_at,legacy_updated_at,legacy_last_login_at" :
        columns;
      for await (const batch of batches(join(directory,name+'.jsonl'),manifest.tables[name])) {
        await db.query('INSERT INTO '+temp+' SELECT '+values+' FROM jsonb_populate_recordset(NULL::'+type+',$1::jsonb)',[batch]);
      }
      if (name==='mission_summary') continue;
      await db.query('INSERT INTO '+type+' ('+columns+') SELECT '+columns+' FROM '+temp+' ON CONFLICT DO NOTHING');
      // Compare every value and multiplicity in both directions, including any unexpected destination rows.
      const mismatch = await db.query('SELECT EXISTS ((SELECT '+columns+' FROM '+type+' EXCEPT ALL SELECT * FROM '+temp+') '+
        'UNION ALL (SELECT * FROM '+temp+' EXCEPT ALL SELECT '+columns+' FROM '+type+')) AS mismatch');
      if (mismatch.rows[0].mismatch) throw safe('Different source/destination rows in '+name+'.');
      counts[name] = manifest.tables[name].rows;
    }
    const mismatch = (await db.query(`SELECT EXISTS (SELECT 1 FROM import_mission_summary a
      FULL JOIN nvip.mission_summary b USING(mission) WHERE a.mission IS NULL OR b.mission IS NULL OR
      ROW(a.candidates,a.host_stars,a.measured_periods,a.signals,a.linked_signals,a.unlinked_signals) IS DISTINCT FROM
      ROW(b.candidates,b.host_stars,b.measured_periods,b.signals,b.linked_signals,b.unlinked_signals) OR
      (a.mean_period_days IS NULL)<>(b.mean_period_days IS NULL) OR
      (a.mean_signal_baseline_days IS NULL)<>(b.mean_signal_baseline_days IS NULL) OR
      abs(a.mean_period_days-b.mean_period_days)>1e-7*greatest(1,abs(a.mean_period_days)) OR
      abs(a.mean_signal_baseline_days-b.mean_signal_baseline_days)>1e-7*greatest(1,abs(a.mean_signal_baseline_days))) AS bad`)).rows[0].bad;
    if (mismatch) throw safe('Scientific summaries differ from the source.');
    const check = (await db.query(`SELECT
      (SELECT count(*)::int FROM nvip.members WHERE owner) AS owners,
      (SELECT count(*)::int FROM nvip.people WHERE preferences<>'{}') AS prefs,
      (SELECT count(*)::int FROM nvip.people WHERE active AND legacy AND auth_subject IS NULL) AS awaiting_recovery`)).rows[0];
    if(check.owners!==manifest.workspace_owners || check.prefs!==manifest.user_preferences) {
      throw safe('Owner or preference reconciliation failed.');
    }
    await db.query(`SELECT setval('nvip.messages_message_id_seq',mx,true)
      FROM (SELECT max(message_id) AS mx FROM nvip.messages) m, nvip.messages_message_id_seq s
      WHERE mx>s.last_value OR (mx=s.last_value AND NOT s.is_called)`);
    return {rows:counts, owners:check.owners, preferences:check.prefs, awaiting_recovery:check.awaiting_recovery};
  });
}

export async function linkVerifiedSubjects(db, list) {
  if (!Array.isArray(list)) throw safe('Expected a list of explicit legacy user IDs and managed subjects.');
  const seen = new Set(), subjects = new Set();
  return transaction(db, async () => {
    let linked = 0;
    for (const item of list) {
      if (!item || typeof item.user_id!=='string' || typeof item.auth_subject!=='string' ||
          !item.user_id || !item.auth_subject || seen.has(item.user_id) || subjects.has(item.auth_subject)) {
        throw safe('The identity map must contain unique nonempty source and provider IDs.');
      }
      seen.add(item.user_id); subjects.add(item.auth_subject);
      const result = await db.query(`WITH proven AS (
        SELECT p.user_id, u.id::text AS subject FROM nvip.people p
        JOIN neon_auth."user" u ON lower(btrim(u.email))=p.email_key
        WHERE p.user_id=$1 AND u.id::text=$2 AND u."emailVerified" IS TRUE AND p.legacy AND p.active
          AND (p.auth_subject IS NULL OR p.auth_subject=u.id::text)
        FOR UPDATE OF p FOR SHARE OF u
      ) UPDATE nvip.people p SET auth_subject=proven.subject FROM proven WHERE p.user_id=proven.user_id
      RETURNING p.user_id`,[item.user_id,item.auth_subject]);
      if (result.rows.length!==1) throw safe('A legacy user and verified managed identity could not be matched.');
      linked++;
    }
    return {linked};
  });
}

const quote = identifier => '"'+identifier.replaceAll('"','""')+'"';
export async function fingerprint(db) {
  return transaction(db, async () => {
    const objects = (await db.query(`SELECT n.nspname, c.relname, c.relkind FROM pg_class c
      JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname IN ('nvip','nvip_archive','neon_auth')
      AND c.relkind IN ('r','p','S') ORDER BY 1,2`)).rows;
    const summary = {};
    let bytes = 0;
    for(const {nspname,relname,relkind} of objects) {
      const name=quote(nspname)+'.'+quote(relname);
      const fields=relkind==='S'?'jsonb_build_array(t.last_value,t.is_called)':'to_jsonb(t)';
      const row=(await db.query(`SELECT count(*)::text AS rows, encode(sha256(convert_to(
        coalesce(string_agg(h,'' ORDER BY h COLLATE "C"),''),'UTF8')),'hex') AS sha256
        FROM (SELECT encode(sha256(convert_to(`+fields+`::text,'UTF8')),'hex') AS h FROM `+name+' t) digests')).rows[0];
      summary[nspname+'.'+relname]=row;
      const size=(await db.query('SELECT pg_total_relation_size($1::regclass)::text AS bytes',[name])).rows[0].bytes;
      bytes+=Number(size);
    }
    return {format:'nvip-postgres-verification-1', tables:summary, bytes_including_indexes:bytes};
  },true);
}

export function reconcile(reference, restored) {
  const essential=['nvip.people','nvip.members','nvip.workspaces','nvip.invites','nvip.messages','nvip.messages_message_id_seq',
    'nvip.catalog','nvip.candidates','nvip.signals','nvip.papers','nvip.harvest','nvip_archive.source_records',
    'nvip_archive.source_links','neon_auth.user','neon_auth.account'];
  for(const result of [reference,restored]) {
    if (result?.format!=='nvip-postgres-verification-1' || !result.tables ||
        essential.some(key=>!Object.hasOwn(result.tables,key)) || Object.values(result.tables).some(row=>
          !/^[0-9]+$/.test(row?.rows) || !/^[0-9a-f]{64}$/.test(row?.sha256))) {
      throw safe('Incomplete reconciliation report or missing application and managed identity tables.');
    }
  }
  const keys=[...new Set([...Object.keys(reference.tables),...Object.keys(restored.tables)])].sort();
  const differences=keys.filter(key=>reference.tables[key]?.rows!==restored.tables[key]?.rows ||
     reference.tables[key]?.sha256!==restored.tables[key]?.sha256);
  if (differences.length) throw safe('Restored state differs in '+differences.join(', ')+'.');
  return {matching_relations:keys.length};
}

async function localDatabase() {
  const { PGlite } = await import('@electric-sql/pglite');
  const db=new PGlite();
  for(const path of ['../schema.sql','../science.sql','../paper-functions.sql','archive.sql']) {
    await db.exec(await migrationFile(path));
  }
  return db;
}

async function main([action, ...args]) {
  if (action==='compare' && args.length===2) {
    const [a,b]=await Promise.all(args.map(p=>readFile(p,'utf8').then(JSON.parse)));
    console.log(JSON.stringify(reconcile(a,b))); return;
  }
  if(!['rehearse','import','link','fingerprint'].includes(action) ||
      (action==='fingerprint'?args.length!==0:args.length!==1)) {
    throw safe('Usage: migrate.mjs rehearse|import SNAPSHOT_DIR, link PRIVATE_MAP.json, fingerprint, or compare BEFORE.json AFTER.json');
  }
  let db;
  if(action==='rehearse') db=await localDatabase();
  else {
    const { Client } = await import('@neondatabase/serverless');
    const url=new URL(process.env.NVIP_MIGRATION_DATABASE_URL || '');
    if(url.protocol!=='postgresql:' || !url.hostname.endsWith('.neon.tech') ||
       url.hostname!==process.env.NVIP_MIGRATION_EXPECTED_HOST || !['require','verify-full'].includes(url.searchParams.get('sslmode'))) {
       throw safe('Set the intended Neon endpoint and encrypted operator connection separately.');
    }
    db=new Client({connectionString:url.href}); await db.connect();
  }
  try {
    const result=action==='fingerprint'?await fingerprint(db):
       action==='link'?await linkVerifiedSubjects(db,JSON.parse(await readFile(args[0],'utf8'))):
       await importSnapshot(db,resolve(args[0]));
    console.log(JSON.stringify(result,null,2));
  } finally { if(db.end) await db.end(); else await db.close(); }
}

if (process.argv[1] && import.meta.url===pathToFileURL(resolve(process.argv[1])).href) {
  main(process.argv.slice(2)).catch(err=>{
    // Constraint violations can include email, invitation hashes or private messages.
    console.error(err.migration ? err.message : 'Migration failed. Error code '+(/^[A-Z0-9]{5}$/.test(err.code)?err.code:'unavailable')+'.');
    process.exitCode=1;
  });
}
