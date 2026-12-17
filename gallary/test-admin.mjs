import test from "node:test";
import assert from "node:assert/strict";
import worker from "./worker.mjs";
const admin="a".repeat(40),ingest="i".repeat(40);
const request=(path,token,body)=>new Request("https://gallary.roleplay-chat.com"+path,{method:body?"POST":"GET",headers:{...(token?{Authorization:"Bearer "+token}:{}),...(body?{"Content-Type":"application/json"}:{})},...(body?{body:JSON.stringify(body)}:{})});
function fixture(){
 const rows=new Map();
 const DB={prepare(sql){let args=[];return {bind(...a){args=a;return this},async run(){if(sql.startsWith("INSERT INTO automation_status"))rows.set(args[0],{payload:args[1],updated_at:args[2]});return {}},async first(){return {count:0}},async all(){return {results:sql.includes("FROM automation_status")?[...rows.values()]:[]}}}}};
 return {DB,ADMIN_TOKEN:admin,INGEST_TOKEN:ingest,IMAGES:{}};
}
test("no authentication bypass or ingestion key access",async()=>{
 for(const token of [undefined,ingest,"wrong"]){
  const res=await worker.fetch(request("/api/admin/status",token),fixture());
  assert.equal(res.status,401);
 }
 const env=fixture();delete env.ADMIN_TOKEN;
 assert.equal((await worker.fetch(request("/api/admin/status",admin),env)).status,401);
});
test("authenticated reporting and admin count retrieval",async()=>{
 const env=fixture(),data={date:"2026-12-16",kind:"discovery",candidate_count:185,approved_matches:0,male:114,female:71,auto_reference_count:6};
 assert.equal((await worker.fetch(request("/api/admin/report",admin,data),env)).status,401);
 assert.equal((await worker.fetch(request("/api/admin/report",ingest,data),env)).status,200);
 const res=await worker.fetch(request("/api/admin/status",admin),env);assert.equal(res.status,200);
 const payload=await res.json();assert.equal(payload.reports[0].auto_reference_count,6);assert.equal(payload.reports[0].candidate_count,185);
 assert.equal(res.headers.get("Cache-Control"),"no-store");
 assert.equal((await worker.fetch(request("/api/admin/report",ingest,{...data,auto_reference_count:-1}),env)).status,400);
});
test("8-character password including punctuation, while ingestion stays 32+",async()=>{
 const env=fixture();env.ADMIN_TOKEN="A!b@c#d$";
 assert.equal((await worker.fetch(request("/api/admin/status",env.ADMIN_TOKEN),env)).status,200);
 assert.equal((await worker.fetch(request("/api/admin/status","A!b@c#d"),env)).status,401);
 env.ADMIN_TOKEN="A!b@c#d";assert.equal((await worker.fetch(request("/api/admin/status",env.ADMIN_TOKEN),env)).status,401);
 env.INGEST_TOKEN="A!b@c#d$";assert.equal((await worker.fetch(request("/api/admin/ingest-health",env.INGEST_TOKEN),env)).status,401);
});
test("all four production keys support independent reports and gallery transfers",async()=>{
 const env=fixture(),day=new Date(Date.now()+9*3600000).toISOString().slice(0,10);
 env.IMAGES.head=async()=>({size:1});
 env.IMAGES.get=async()=>({body:"x",size:1});
 for(const kind of ["h03","male","h15","female"]){
  assert.equal((await worker.fetch(request("/api/admin/report",ingest,{date:day,kind,stage:"planned"}),env)).status,200);
  assert.equal((await worker.fetch(request("/api/public-sample/"+day+"-"+kind+"/ready"),env)).status,200);
 }
 const data=await (await worker.fetch(request("/api/admin/status",admin),env)).json();
 assert.equal(data.reports.length,4);
 assert.equal((await worker.fetch(request("/api/public-sample/"+day+"-h08/ready"),env)).status,404);
});
