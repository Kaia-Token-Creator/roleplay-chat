import {base,pageSize,publicRow,renderGallery,sitemap} from './gallery-pages.mjs';
const headers = {'X-Content-Type-Options':'nosniff','Referrer-Policy':'strict-origin-when-cross-origin'};
function json(data,status=200){return Response.json(data,{status,headers:{...headers,'Cache-Control':'no-store'}})}
const str=(v,n)=>typeof v==='string'&&v.trim().length&&v.length<=n;
const idOk=v=>/^[a-zA-Z0-9_-]{1,100}$/.test(v);
const queryRows="SELECT i.id,i.kind,i.position,e.title,e.id AS episode_id,e.idol,e.group_name,e.concept,e.tags,e.created_at,e.rights_reference FROM images i JOIN episodes e ON e.id=i.episode_id";
function hasToken(req,secret,minLength=32){
 const a=req.headers.get('Authorization')||'',b=typeof secret==='string'&&secret.length>=minLength?'Bearer '+secret:'';
 if(!b||a.length!==b.length)return false;
 let diff=0;for(let i=0;i<a.length;i++)diff|=a.charCodeAt(i)^b.charCodeAt(i);return diff===0;
}
function authorized(req,env){return hasToken(req,env.INGEST_TOKEN)}
async function statusTable(env){await env.DB.prepare("CREATE TABLE IF NOT EXISTS automation_status (id TEXT PRIMARY KEY, payload TEXT NOT NULL, updated_at INTEGER NOT NULL)").run()}
async function report(req,env){
 if(!authorized(req,env))return json({error:'Unauthorized'},401);
 if(Number(req.headers.get('Content-Length')||0)>8192)return json({error:'Too large'},413);
 const raw=await req.text();if(raw.length>8192)return json({error:'Too large'},413);
 let data;try{data=JSON.parse(raw)}catch{return json({error:'Invalid report'},400)}
 const date=String(data?.date||'');
 if(!/^\d{4}-\d{2}-\d{2}$/.test(date)||!['discovery','h03','male','h15','female'].includes(data?.kind))return json({error:'Invalid report date or kind'},400);
 const clean={date,kind:data.kind};
 if(data.kind==='discovery'){
  for(const k of ['candidate_count','approved_matches','male','female']){if(!Number.isSafeInteger(data[k])||data[k]<0||data[k]>100000)return json({error:'Invalid counts'},400);clean[k]=data[k]}
  if(data.auto_reference_count!==undefined){if(!Number.isSafeInteger(data.auto_reference_count)||data.auto_reference_count<0||data.auto_reference_count>100000)return json({error:'Invalid reference count'},400);clean.auto_reference_count=data.auto_reference_count}
 }else{
  if(!['planned','generating','rendered','published','failed','blocked'].includes(data.stage))return json({error:'Invalid stage'},400);
  clean.stage=data.stage;
  for(const k of ['idol','group_name','concept'])if(typeof data[k]==='string')clean[k]=data[k].slice(0,100);
  for(const k of ['successful_images','image_attempts'])if(Number.isSafeInteger(data[k])&&data[k]>=0&&data[k]<=12)clean[k]=data[k];
  if(typeof data.error==='string')clean.error=data.error.replace(/[^a-zA-Z0-9 ._:/-]/g,'').slice(0,160);
 }
 await statusTable(env);
 await env.DB.prepare("INSERT INTO automation_status(id,payload,updated_at) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload,updated_at=excluded.updated_at").bind(date+'-'+data.kind,JSON.stringify(clean),Date.now()).run();
 return json({ok:true});
}
async function adminStatus(req,env){
 if(typeof env.ADMIN_TOKEN!=='string'||env.ADMIN_TOKEN.length<8)return json({error:'Administrator authentication required'},401);
 if(!hasToken(req,env.ADMIN_TOKEN,8))return json({error:'Administrator authentication required'},401);
 await statusTable(env);
 const [episodes,images,reports,recent]=await Promise.all([
  env.DB.prepare("SELECT COUNT(*) AS count FROM episodes").first(),
  env.DB.prepare("SELECT COUNT(*) AS count FROM images").first(),
  env.DB.prepare("SELECT payload,updated_at FROM automation_status ORDER BY updated_at DESC LIMIT 90").all(),
  env.DB.prepare("SELECT id,idol,group_name,concept,created_at FROM episodes ORDER BY created_at DESC LIMIT 30").all()
 ]);
 return json({episodes:episodes.count,images:images.count,reports:reports.results.map(x=>({...JSON.parse(x.payload),updated_at:x.updated_at})),recent:recent.results});
}
// One owner-authorized public sample transfer. No private previews or credentials are served.
const PUBLIC_SAMPLE="2026-12-16-male", TRANSFER_UNTIL=Date.parse("2026-12-18T00:00:00+09:00");
const sampleKey=(id,name)=>"public-sample/"+id+"/"+name;
const sampleTypes={"short.mp4":"video/mp4","thumbnail.jpg":"image/jpeg","metadata.json":"application/json","ready":"application/json"};
const sampleLimits={"short.mp4":65*1048576,"thumbnail.jpg":2*1048576,"metadata.json":32768,"ready":4096};
const digest=async bytes=>[...new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))].map(x=>x.toString(16).padStart(2,"0")).join("");
async function sampleTransfer(req,env,p){
 const m=/^\/api\/(admin\/public-sample|public-sample)\/(\d{4}-\d{2}-\d{2}-(?:h03|male|h15|female))\/(short\.mp4|thumbnail\.jpg|metadata\.json|ready)$/.exec(p);
 if(!m)return json({error:"Not found"},404);
 const [,mode,id,name]=m;
 const today=new Date(Date.now()+9*3600000).toISOString().slice(0,10),yesterday=new Date(Date.now()+9*3600000-86400000).toISOString().slice(0,10);
 if(id===PUBLIC_SAMPLE?Date.now()>=TRANSFER_UNTIL:(id.slice(0,10)<"2026-12-16"||![today,yesterday].includes(id.slice(0,10))||(mode.startsWith("admin")&&id.slice(0,10)!==today)))return json({error:"Not found"},404);
 if(mode.startsWith("admin")){
  if(!authorized(req,env))return json({error:"Unauthorized"},401);
  if(req.method!=="PUT")return json({error:"Method"},405);
  if(Number(req.headers.get("Content-Length")||0)>sampleLimits[name])return json({error:"Too large"},413);
  const bytes=new Uint8Array(await req.arrayBuffer());
  if(!bytes.length||bytes.length>sampleLimits[name])return json({error:"Too large"},413);
  const sha=await digest(bytes);
  const existing=await env.IMAGES.head(sampleKey(id,name));
  if(existing)return existing.customMetadata?.sha===sha?json({ok:true,cached:true}):json({error:"Immutable transfer asset"},409);
  if(await env.IMAGES.head(sampleKey(id,"ready")))return json({error:"Already released"},409);
  if(name==="short.mp4"&&String.fromCharCode(...bytes.slice(4,8))!=="ftyp")return json({error:"Expected MP4"},400);
  if(name==="thumbnail.jpg"&&(bytes[0]!==255||bytes[1]!==216||bytes[2]!==255))return json({error:"Expected JPEG"},400);
  if(name==="metadata.json"){
   let d;try{d=JSON.parse(new TextDecoder().decode(bytes))}catch{return json({error:"Invalid metadata"},400)}
   if(d?.id!==id||d.private_preview===true||d.distribution_approved!==true||d.publication_basis!=="owner_requested_public_fan_art_with_licensed_reference_not_subject_consent"||!str(d.title,250)||!str(d.source_url,500)||!str(d.source_credit,240)||!str(d.source_license,80))return json({error:"Invalid public sample metadata"},400);
  }
  if(name==="ready"){
   let d;try{d=JSON.parse(new TextDecoder().decode(bytes))}catch{return json({error:"Invalid manifest"},400)}
   if(d?.id!==id)return json({error:"Invalid manifest"},400);
   for(const item of ["short.mp4","thumbnail.jpg","metadata.json"]){
    const h=await env.IMAGES.head(sampleKey(id,item));
    if(!h||h.customMetadata?.sha!==d.assets?.[item]?.sha256||h.size!==d.assets[item].bytes)return json({error:"Incomplete transfer"},409);
   }
  }
  const stored=await env.IMAGES.put(sampleKey(id,name),bytes,{onlyIf:{etagDoesNotMatch:"*"},customMetadata:{sha},httpMetadata:{contentType:sampleTypes[name]}});
  return stored?json({ok:true}):json({error:"Concurrent transfer"},409);
 }
 if(req.method!=="GET")return json({error:"Method"},405);
 if(!await env.IMAGES.head(sampleKey(id,"ready")))return json({error:"Not ready"},404);
 const o=await env.IMAGES.get(sampleKey(id,name));
 return o?new Response(o.body,{headers:{...headers,"Content-Type":sampleTypes[name],"Content-Length":String(o.size),"Cache-Control":"no-store","X-Robots-Tag":"noindex,nofollow"}}):json({error:"Not found"},404);
}
async function publish(req,env){
 if(!authorized(req,env))return json({error:'Unauthorized'},401);
 const len=Number(req.headers.get('Content-Length')||0);
 if(len>32000000)return json({error:'Upload too large'},413);
 let form,m;try{form=await req.formData();m=JSON.parse(form.get('metadata'))}catch{return json({error:'Invalid multipart metadata'},400)}
 if(!m||!idOk(m.id)||!str(m.idol,100)||!str(m.group_name,100)||!str(m.concept,100)||!str(m.title,250)||!str(m.rights_reference,2000)||m.distribution_approved!==true||!Array.isArray(m.tags)||m.tags.length>30||m.tags.some(t=>!str(t,80)))return json({error:'Invalid metadata or missing distribution approval'},400);
 const old=await env.DB.prepare('SELECT id FROM episodes WHERE id=?').bind(m.id).first();
 if(old)return json({id:m.id,alreadyPublished:true});
 if(form.has('image0')||form.has('thumb0'))return json({error:'Profile image is video-only; do not upload it'},400);
 const entries=[];
 for(let i=1;i<=3;i++){
  const full=form.get('image'+i),thumb=form.get('thumb'+i);
  for(const f of [full,thumb])if(!(f instanceof File)||f.type!=='image/webp'||f.size<16||f.size>6000000)return json({error:'Expected three concept WebP images and thumbnails'},400);
  entries.push({full,thumb,id:m.id+'-'+i,position:i,kind:'concept'});
 }
 const prefix=m.id+'/'+crypto.randomUUID();const written=[];
 try{
  for(const e of entries){
   e.key=prefix+'/'+e.position+'.webp';e.thumbKey=prefix+'/'+e.position+'-thumb.webp';
   await env.IMAGES.put(e.key,e.full.stream(),{httpMetadata:{contentType:'image/webp'}});written.push(e.key);
   await env.IMAGES.put(e.thumbKey,e.thumb.stream(),{httpMetadata:{contentType:'image/webp'}});written.push(e.thumbKey);
  }
  await env.DB.batch([env.DB.prepare('INSERT INTO episodes VALUES(?,?,?,?,?,?,?,?)').bind(m.id,m.idol,m.group_name,m.concept,m.title,JSON.stringify(m.tags),Date.now(),m.rights_reference),...entries.map(e=>env.DB.prepare('INSERT INTO images VALUES(?,?,?,?,?,?)').bind(e.id,m.id,e.kind,e.position,e.key,e.thumbKey))]);
 }catch(err){await Promise.allSettled(written.map(k=>env.IMAGES.delete(k)));throw err}
 return json({id:m.id,images:3},201)
}

const photoWhere=" WHERE i.kind='concept' AND i.position BETWEEN 1 AND 3";
const photoOrder=' ORDER BY e.created_at DESC,e.id DESC,i.position LIMIT ? OFFSET ?';
async function galleryPage(req,env,row=null,page=1){
 const results=await env.DB.prepare(queryRows+photoWhere+photoOrder).bind(pageSize+1,(page-1)*pageSize).all();
 if(page>1&&!results.results.length)return new Response('Not found',{status:404});
 const asset=await env.ASSETS.fetch(new Request(new URL('/index.html',req.url)));
 if(!asset.ok)return asset;
 const html=renderGallery(await asset.text(),results.results,row,page);
 return new Response(req.method==='HEAD'?null:html,{headers:{...headers,'Content-Type':'text/html;charset=utf-8','Cache-Control':'public,max-age=60'}});
}

export default {async fetch(req,env){
 try{
  const u=new URL(req.url),p=u.pathname,read=req.method==='GET'||req.method==='HEAD';
  if(p.startsWith('/api/admin/public-sample/')||p.startsWith('/api/public-sample/'))return await sampleTransfer(req,env,p);
  if(p==='/api/admin/ingest-health'&&req.method==='GET'){
   if(!authorized(req,env))return json({error:'Unauthorized'},401);
   await env.DB.prepare('SELECT COUNT(*) AS count FROM episodes').first();
   return json({ok:true,db:!!env.DB,images:!!env.IMAGES,adminConfigured:typeof env.ADMIN_TOKEN==='string'&&env.ADMIN_TOKEN.length>=8});
  }
  if(p==='/api/admin/report'&&req.method==='POST')return await report(req,env);
  if(p==='/api/admin/status'&&req.method==='GET')return await adminStatus(req,env);
  if(p==='/api/admin/publish'&&req.method==='POST')return await publish(req,env);
  if(p==='/api/images'&&req.method==='GET'){
   const q=(u.searchParams.get('q')||'').trim().slice(0,120).toLowerCase();
   const id=u.searchParams.get('id');
   if(id){if(!idOk(id))return json({error:'Invalid id'},400);const r=await env.DB.prepare(queryRows+photoWhere+" AND i.id=?").bind(id).first();return r?json(publicRow(r)):json({error:'Not found'},404)}
   const raw=Number(u.searchParams.get('offset')||0),offset=Number.isSafeInteger(raw)?Math.max(0,Math.min(1000000,raw)):0;
   const parts=q.split(/\s+/).filter(Boolean).slice(0,8);
   const where=parts.map(()=>"(instr(lower(e.idol||' '||e.group_name||' '||e.title||' '||e.concept||' '||e.tags||' '||i.kind),?)>0)").join(' AND ');
   const rows=await env.DB.prepare(queryRows+photoWhere+(where?' AND '+where:'')+photoOrder).bind(...parts,pageSize+1,offset).all();
   return json({items:rows.results.slice(0,pageSize).map(publicRow),next:rows.results.length>pageSize?offset+pageSize:null})
  }
  if(p.startsWith('/media/')&&read){
   const id=p.slice(7);if(!idOk(id))return new Response('Not found',{status:404});
   const r=await env.DB.prepare("SELECT object_key,thumb_key FROM images WHERE kind='concept' AND position BETWEEN 1 AND 3 AND id=?").bind(id).first();if(!r)return new Response('Not found',{status:404});
   const key=u.searchParams.has('thumb')?r.thumb_key:r.object_key;
   const obj=req.method==='HEAD'?await env.IMAGES.head(key):await env.IMAGES.get(key);if(!obj)return new Response('Not found',{status:404});
   const h=new Headers({...headers,'Content-Type':'image/webp','Cache-Control':'public,max-age=300','ETag':obj.httpEtag});
   if(u.searchParams.has('download'))h.set('Content-Disposition','attachment; filename="'+id+'.webp"');
   return new Response(req.method==='HEAD'?null:obj.body,{headers:h})
  }
  if(p==='/robots.txt')return new Response('User-agent: *\nAllow: /\nDisallow: /api/\nDisallow: /admin/\nSitemap: '+base+'/sitemap.xml\n',{headers:{'Content-Type':'text/plain'}});
  if(p==='/sitemap.xml'){
   const r=await env.DB.prepare("SELECT i.id,e.created_at FROM images i JOIN episodes e ON e.id=i.episode_id WHERE i.kind='concept' AND i.position BETWEEN 1 AND 3 ORDER BY e.created_at DESC,i.id LIMIT 49997").all();
   return new Response(sitemap(r.results),{headers:{'Content-Type':'application/xml','Cache-Control':'public,max-age=300'}})
  }
  if(p.startsWith('/image/')&&read){
   const id=p.slice(7);if(!idOk(id))return new Response('Not found',{status:404});
   const r=await env.DB.prepare(queryRows+photoWhere+" AND i.id=?").bind(id).first();if(!r)return new Response('Not found',{status:404});
   return await galleryPage(req,env,r)
  }
  if(read&&(p==='/index.html'||p==='/page/1/'||p==='/page/1'))return Response.redirect(base+'/'+u.search,301);
  if(read&&p==='/')return await galleryPage(req,env);
  if(read&&p.startsWith('/page/')){
   const m=/^\/page\/([1-9]\d{0,4})\/?$/.exec(p);
   if(!m)return new Response('Not found',{status:404});
   if(!p.endsWith('/'))return Response.redirect(base+p+'/'+u.search,301);
   return await galleryPage(req,env,null,Number(m[1]));
  }
  if(p.startsWith('/api/'))return json({error:'Not found'},404);
  return env.ASSETS.fetch(req)
 }catch(e){console.error(String(e));return json({error:'Service temporarily unavailable'},503)}
}};
