"use strict";
const $=id=>document.getElementById(id);
let key="";
const el=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=String(text);if(cls)e.className=cls;return e};
function metric(name,value){const box=el("div",undefined,"metric");box.append(el("span",name),el("strong",value));return box}
function rec(title,description){const box=el("div",undefined,"record");box.append(el("strong",title),el("div",description));return box}
function lock(){key="";$("key").value="";$("dashboard").hidden=true;$("login").hidden=false;$("reports").replaceChildren();$("recent").replaceChildren();$("metrics").replaceChildren();}
async function load(){
 $("message").textContent="조회 중…";
 try{
  const r=await fetch("/api/admin/status",{headers:{Authorization:"Bearer "+key},cache:"no-store"});
  if(!r.ok)throw Error(r.status===401?"관리자 키를 확인하세요.":"서비스 응답 오류: "+r.status);
  const d=await r.json(),last=d.reports.find(x=>x.kind==="discovery");
  $("metrics").replaceChildren(metric("갤러리 게시 에피소드",d.episodes),metric("게시 사진",d.images),metric("최근 수집 후보",last?.candidate_count??"미수집"),metric("자동 확보 원본",last?.auto_reference_count??"미수집"),metric("제작 승인 후보",last?.approved_matches??"미확인"));
  $("reports").replaceChildren(...d.reports.map(x=>rec(x.date+" · "+({h03:"03:00",male:"09:00",h15:"15:00",female:"21:00"}[x.kind]||x.kind),x.kind==="discovery"?("후보 "+x.candidate_count+"명 / 원본 "+(x.auto_reference_count??"미확인")+"장 / 승인 일치 "+x.approved_matches+"명"):([x.stage,x.idol,x.group_name,x.concept,Number.isInteger(x.successful_images)?"이미지 "+x.successful_images+"/4":"",Number.isInteger(x.image_attempts)?"시도 "+x.image_attempts:"",x.error].filter(Boolean).join(" · ")))));
  $("recent").replaceChildren(...d.recent.map(x=>rec(x.group_name+" · "+x.idol,x.concept+" · "+new Date(x.created_at).toLocaleString("ko-KR",{timeZone:"Asia/Seoul"}))));
  if(!d.reports.length)$("reports").append(el("p","아직 수집 보고가 없습니다."));
  if(!d.recent.length)$("recent").append(el("p","아직 게시된 사진이 없습니다."));
  $("dashboard").hidden=false;$("login").hidden=true;$("message").textContent="";
 }catch(e){lock();$("message").textContent=e.message}
}
$("login").addEventListener("submit",e=>{e.preventDefault();key=$("key").value;$("key").value="";load()});
$("refresh").addEventListener("click",load);$("logout").addEventListener("click",()=>{lock();$("message").textContent="잠겼습니다."});
