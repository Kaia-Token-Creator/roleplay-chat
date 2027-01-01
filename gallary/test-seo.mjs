import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import worker from "./worker.mjs";
const base="https://gallary.roleplay-chat.com";
const row={id:"demo-1",title:"What if Example were a wizard? : Group Example + Profile",idol:"Example",group_name:"Group",concept:"wizard",position:1,created_at:1767225600000,tags:"[]"};
const env={DB:{prepare(){return {bind(){return this},async first(){return row},async all(){return {results:[row]}}}}},ASSETS:{async fetch(){return new Response(readFileSync(new URL("./public/index.html",import.meta.url),"utf8"),{headers:{"content-type":"text/html"}})}}};
test("home and photo pages have crawlable SEO, same GA and gallery-only ads",async()=>{
 for(const path of ["/","/image/demo-1"]){
  const res=await worker.fetch(new Request(base+path),env);assert.equal(res.status,200);
  const html=await res.text();
  assert.ok(html.includes('href="'+base+path+'"'));
  assert.equal((html.match(/rel="canonical"/g)||[]).length,1);
  assert.equal((html.match(/name="description"/g)||[]).length,1);
  assert.ok(html.includes('og:image" content="'+base+'/media/demo-1"'));
  assert.ok(html.includes('application/ld+json'));
  assert.ok(html.includes('href="/image/demo-1"'));
  assert.ok(html.includes('G-4VRNKXVX3J'));
  assert.ok(html.includes('adsbygoogle.js?client=ca-pub-9891583086388017'));
  if(path!=="/"){assert.ok(html.includes("Concept 1 of 3"));assert.ok(html.includes("ImageObject"))}
 }
});
test("admin, privacy and terms do not load AdSense",()=>{for(const p of ["admin/index.html","privacy/index.html","terms/index.html"]){const html=readFileSync(new URL("./public/"+p,import.meta.url),"utf8");assert.doesNotMatch(html,/adsbygoogle\.js/)}});
test("robots and sitemap use public canonical image pages",async()=>{
 const robots=await(await worker.fetch(new Request(base+"/robots.txt"),env)).text();
 assert.match(robots,/Disallow: \/admin\//);
 const sitemap=await(await worker.fetch(new Request(base+"/sitemap.xml"),env)).text();
 assert.ok(sitemap.includes(base+"/image/demo-1"));assert.ok(sitemap.includes(base+"/media/demo-1"));
});

function galleryFixture(rows){
 return {...env,DB:{prepare(sql){
  let params=[];
  return {
   bind(...args){params=args;return this},
   async first(){return rows.find(r=>r.id===params[0])},
   async all(){
    const [limit,offset]=params;
    return {results:sql.includes('OFFSET ?')?rows.slice(offset,offset+limit):rows};
   }
  };
 }}};
}
test('archive links cover all photos without scripts and only existing pages are indexed',async()=>{
 const rows=Array.from({length:61},(_,i)=>({...row,id:'photo-'+i}));
 const site=galleryFixture(rows);
 const get=path=>worker.fetch(new Request(base+path),site);
 const urls=[];
 for(const [i,path] of ['/','/page/2/','/page/3/'].entries()){
  const html=await (await get(path)).text();
  assert.ok(html.includes('rel="canonical" href="'+base+path+'"'));
  assert.equal(html.includes('rel="prev"'),i>0);
  assert.equal(html.includes('rel="next"'),i<2);
  if(i<2)assert.ok(html.includes('rel="next" href="/page/'+(i+2)+'/"'));
  urls.push(...[...html.matchAll(/class="open-photo" href="\/image\/([^"]+)"/g)].map(m=>m[1]));
  const data=JSON.parse(html.match(/id="initial-data" type="application\/json">(.+?)<\/script>/)[1]);
  assert.equal(data.next,i===2?null:30*(i+1));
  assert.equal(data.items[0].id,rows[i*30].id);
 }
 assert.deepEqual(urls,rows.map(r=>r.id));
 const sitemap=await(await get('/sitemap.xml')).text();
 assert.ok(sitemap.includes(base+'/page/3/'));
 assert.equal((sitemap.match(/<image:loc>/g)||[]).length,rows.length);
 for(const path of ['/page/0/','/page/bad/','/page/4/','/image/absent'])assert.equal((await get(path)).status,404);
 assert.equal((await get('/page/1/')).headers.get('location'),base+'/');
 assert.equal((await get('/page/2')).headers.get('location'),base+'/page/2/');
});
test('three portraits have distinct metadata, real image elements and safe embedded data',async()=>{
 const rows=[1,2,3].map(position=>({...row,id:'art-'+position,position,group_name:'A & B',rights_reference:'</script><script>bad()</script>'}));
 const site=galleryFixture(rows);
 const titles=new Set(),descriptions=new Set(),alts=new Set();
 for(const item of rows){
  const url=base+'/image/'+item.id;
  const html=await (await worker.fetch(new Request(url),site)).text();
  assert.doesNotMatch(html,/<noscript>|<script>bad/);
  assert.equal((html.match(/<h1>/g)||[]).length,1);
  assert.ok(html.includes('class="detail-photo"')&&html.includes('src="/media/'+item.id+'"'));
  const schema=JSON.parse(html.match(/application\/ld\+json">(.+?)<\/script>/)[1]);
  assert.equal(schema.url,url);
  assert.equal(schema.contentUrl,base+'/media/'+item.id);
  assert.equal(schema.encodingFormat,'image/webp');
  assert.equal(schema['@type'],'ImageObject');
  titles.add(html.match(/<title>(.*?)<\/title>/)[1]);
  descriptions.add(html.match(/<meta name="description" content="([^"]+)"/)[1]);
  alts.add(html.match(/<img class="detail-photo"[^>]*alt="([^"]+)"/)[1]);
  const head=await worker.fetch(new Request(url,{method:'HEAD'}),site);
  assert.equal(head.status,200);
  assert.equal(await head.text(),'');
 }
 for(const set of [titles,descriptions,alts])assert.equal(set.size,3);
});
test('public media HEAD returns WebP metadata without fetching a body',async()=>{
 const site=galleryFixture([{...row,object_key:'original',thumb_key:'preview'}]);
 site.IMAGES={async head(key){assert.equal(key,'original');return {httpEtag:'"example"'}}};
 const head=await worker.fetch(new Request(base+'/media/demo-1',{method:'HEAD'}),site);
 assert.equal(head.status,200);
 assert.equal(head.headers.get('content-type'),'image/webp');
 assert.equal(await head.text(),'');
});
