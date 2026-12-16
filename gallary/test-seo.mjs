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
