const headers = {'X-Content-Type-Options':'nosniff','Referrer-Policy':'strict-origin-when-cross-origin'};
function json(data,status=200){return Response.json(data,{status,headers:{...headers,'Cache-Control':'no-store'}})}
const str=(v,n)=>typeof v==='string'&&v.trim().length&&v.length<=n;
const idOk=v=>/^[a-zA-Z0-9_-]{1,100}$/.test(v);
const base='https://gallary.roleplay-chat.com';
const xml=s=>String(s).replace(/[<>&"']/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&apos;'}[c]));
const queryRows="SELECT i.id,i.kind,i.position,e.title,e.id AS episode_id,e.idol,e.group_name,e.concept,e.tags,e.created_at FROM images i JOIN episodes e ON e.id=i.episode_id";
function publicRow(r){return {...r,tags:JSON.parse(r.tags),image:'/media/'+r.id,thumbnail:'/media/'+r.id+'?thumb=1',download:'/media/'+r.id+'?download=1'}}
function authorized(req,env){return typeof env.INGEST_TOKEN==='string'&&env.INGEST_TOKEN.length>=32&&req.headers.get('Authorization')==='Bearer '+env.INGEST_TOKEN}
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
export default {async fetch(req,env){
 try{
  const u=new URL(req.url),p=u.pathname;
  if(p==='/api/admin/publish'&&req.method==='POST')return await publish(req,env);
  if(p==='/api/images'&&req.method==='GET'){
   const q=(u.searchParams.get('q')||'').trim().slice(0,120).toLowerCase();
   const id=u.searchParams.get('id');
   if(id){if(!idOk(id))return json({error:'Invalid id'},400);const r=await env.DB.prepare(queryRows+" WHERE i.kind='concept' AND i.position BETWEEN 1 AND 3 AND i.id=?").bind(id).first();return r?json(publicRow(r)):json({error:'Not found'},404)}
   const raw=Number(u.searchParams.get('offset')||0),offset=Number.isSafeInteger(raw)?Math.max(0,Math.min(1000000,raw)):0;
   const parts=q.split(/\s+/).filter(Boolean).slice(0,8);
   const where=parts.map(()=>"(instr(lower(e.idol||' '||e.group_name||' '||e.title||' '||e.concept||' '||e.tags||' '||i.kind),?)>0)").join(' AND ');
   const rows=await env.DB.prepare(queryRows+" WHERE i.kind='concept' AND i.position BETWEEN 1 AND 3"+(where?' AND '+where:'')+' ORDER BY e.created_at DESC,e.id DESC,i.position LIMIT 31 OFFSET ?').bind(...parts,offset).all();
   return json({items:rows.results.slice(0,30).map(publicRow),next:rows.results.length>30?offset+30:null})
  }
  if(p.startsWith('/media/')&&req.method==='GET'){
   const id=p.slice(7);if(!idOk(id))return new Response('Not found',{status:404});
   const r=await env.DB.prepare("SELECT object_key,thumb_key FROM images WHERE kind='concept' AND position BETWEEN 1 AND 3 AND id=?").bind(id).first();if(!r)return new Response('Not found',{status:404});
   const obj=await env.IMAGES.get(u.searchParams.has('thumb')?r.thumb_key:r.object_key);if(!obj)return new Response('Not found',{status:404});
   const h=new Headers({...headers,'Content-Type':'image/webp','Cache-Control':'public,max-age=300','ETag':obj.httpEtag});
   if(u.searchParams.has('download'))h.set('Content-Disposition','attachment; filename="'+id+'.webp"');
   return new Response(obj.body,{headers:h})
  }
  if(p==='/robots.txt')return new Response('User-agent: *\nAllow: /\nDisallow: /api/admin/\nSitemap: '+base+'/sitemap.xml\n',{headers:{'Content-Type':'text/plain'}});
  if(p==='/sitemap.xml'){
   const r=await env.DB.prepare("SELECT id FROM images WHERE kind='concept' AND position BETWEEN 1 AND 3 ORDER BY rowid DESC LIMIT 49999").all();
   return new Response('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1"><url><loc>'+base+'/</loc></url>'+r.results.map(x=>'<url><loc>'+xml(base+'/image/'+x.id)+'</loc><image:image><image:loc>'+xml(base+'/media/'+x.id)+'</image:loc></image:image></url>').join('')+'</urlset>',{headers:{'Content-Type':'application/xml','Cache-Control':'public,max-age=300'}})
  }
  if(p.startsWith('/image/')&&req.method==='GET'){
   const id=p.slice(7);if(!idOk(id))return new Response('Not found',{status:404});
   const r=await env.DB.prepare(queryRows+" WHERE i.kind='concept' AND i.position BETWEEN 1 AND 3 AND i.id=?").bind(id).first();if(!r)return new Response('Not found',{status:404});
   const asset=await env.ASSETS.fetch(new Request(new URL('/index.html',u)));
   const html=(await asset.text()).replace('<title>K-POP WHAT IF | Gallary</title>','<title>'+xml(r.title)+' | Gallary</title><meta property="og:image" content="'+base+'/media/'+id+'"><link rel="canonical" href="'+base+'/image/'+id+'">');
   return new Response(html,{headers:{...headers,'Content-Type':'text/html;charset=utf-8'}})
  }
  if(p.startsWith('/api/'))return json({error:'Not found'},404);
  return env.ASSETS.fetch(req)
 }catch(e){console.error(String(e));return json({error:'Service temporarily unavailable'},503)}
}};
