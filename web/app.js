"use strict";
const $=id=>document.getElementById(id);
let selected=null;
const API_BASE=(window.STUDIO_API_BASE||"").replace(/\/$/,"");\nconst escapeHTML=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
async function api(path,method="GET",payload){
 const headers={"Content-Type":"application/json"};
 const token=localStorage.getItem("film-studio-token");
 if(token)headers["X-Studio-Token"]=token;
 const result=await fetch(API_BASE+"/api"+path,{method,headers,body:payload===undefined?undefined:JSON.stringify(payload)});
 const data=await result.json().catch(()=>({}));
 if(!result.ok)throw Error(data.detail||("Lỗi HTTP "+result.status));
 return data;
}
function handle(error){alert("Lỗi: "+error.message)}
async function refresh(){
 const projects=await api("/projects");
 $("projectList").innerHTML=projects.map(p=>'<div class="project '+(p.id===selected?"active":"")+'" data-id="'+escapeHTML(p.id)+'"><strong>'+escapeHTML(p.title)+'</strong><div class="hint">'+p.scene_count+' cảnh</div></div>').join("");
 document.querySelectorAll(".project").forEach(el=>el.onclick=()=>choose(el.dataset.id).catch(handle));
}
async function choose(id){
 selected=id;const p=await api("/projects/"+id);
 $("editor").hidden=false;$("selectedTitle").textContent=p.title;$("script").value=p.script||"";
 $("characters").innerHTML=p.characters.map(c=>'<div class="character"><strong>'+escapeHTML(c.name)+'</strong><p>'+escapeHTML(c.appearance)+'</p></div>').join("");
 $("scenes").innerHTML=p.scenes.map(s=>'<div class="scene"><div class="meta">Cảnh '+s.order+' · '+Number(s.duration||5)+' giây · '+escapeHTML(s.camera)+'</div><strong>'+escapeHTML(s.title)+'</strong><p>'+escapeHTML(s.description)+'</p></div>').join("");
 $("renderResult").textContent="";await refresh();
}
$("newProject").onsubmit=async e=>{e.preventDefault();try{const p=await api("/projects","POST",{title:$("newTitle").value});$("newTitle").value="";await choose(p.id)}catch(err){handle(err)}};
$("saveScript").onclick=async()=>{if(!selected)return;try{const p=await api("/projects/"+selected);await api("/projects/"+selected,"PUT",{title:p.title,script:$("script").value});alert("Đã lưu")}catch(err){handle(err)}};
$("splitScenes").onclick=async()=>{if(!selected)return;try{await api("/projects/"+selected+"/scenes/from-script","POST",{script:$("script").value});await choose(selected)}catch(err){handle(err)}};
$("characterForm").onsubmit=async e=>{e.preventDefault();if(!selected)return;try{await api("/projects/"+selected+"/characters","POST",{name:$("charName").value,appearance:$("charAppearance").value,voice:$("charVoice").value});e.target.reset();await choose(selected)}catch(err){handle(err)}};
$("audit").onclick=async()=>{if(!selected)return;try{$("quality").textContent=JSON.stringify(await api("/projects/"+selected+"/quality"),null,2)}catch(err){handle(err)}};
$("shotlist").onclick=async()=>{if(!selected)return;try{const data=await api("/projects/"+selected+"/shotlist");const blob=new Blob([JSON.stringify(data,null,2)],{type:"application/json"});const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="ke-hoach-quay.json";a.click();URL.revokeObjectURL(a.href)}catch(err){handle(err)}};
$("render").onclick=async()=>{if(!selected)return;try{$("renderResult").textContent="Đang dựng MP4 minh họa...";const d=await api("/projects/"+selected+"/render","POST",{});$("renderResult").innerHTML='<a href="'+encodeURI(d.download_url)+'" download>Tải phim MP4</a>'}catch(err){handle(err)}};
function applyOwnerFont(name){
 const family=name?'"'+name+'"':'"DM Sans"';
 document.documentElement.style.setProperty("--owner-font",family);
}
async function initOwnerFont(){
 try{
  const settings=await api("/owner-settings");
  const name=settings.font_family||"";
  $("ownerFontName").value=name; applyOwnerFont(name);
  $("ownerFontStatus").textContent=name?"Font chủ sở hữu đang áp dụng: "+name+".":"Chủ sở hữu chưa chỉ định font riêng; đang dùng font mặc định.";
 }catch(error){ $("ownerFontStatus").textContent="Không tải được thiết lập font từ máy chủ: "+error.message; }
}
$("ownerFontForm").onsubmit=async e=>{
 e.preventDefault(); const fontName=$("ownerFontName").value.trim(); if(!fontName)return;
 const token=$("ownerFontToken").value.trim(); if(token)localStorage.setItem("film-studio-token",token);
 try{
  const saved=await api("/owner-settings","PUT",{font_family:fontName});
  $("ownerFontName").value=saved.font_family; applyOwnerFont(saved.font_family);
  $("ownerFontStatus").textContent="Đã lưu trên máy chủ và áp dụng cho giao diện Studio: "+saved.font_family+".";
 }catch(error){ $("ownerFontStatus").textContent="Chưa lưu được: "+error.message; }
};
initOwnerFont();
refresh().catch(handle);

const assetStatusLabels={unverified:"Chưa xác minh",pending:"Chờ duyệt",approved:"Đã duyệt",rejected:"Từ chối",revoked:"Thu hồi"};
async function reloadAssetRegistry(){
 try{const result=await api("/assets");const assets=result.assets||[];$("assetFeedback").textContent="Sổ có "+assets.length+" tư liệu.";
 $("assetList").innerHTML=assets.map(a=>'<article class="asset-card"><strong>'+escapeHTML(a.display_name)+'</strong><span class="asset-status '+escapeHTML(a.review_status)+'">'+escapeHTML(assetStatusLabels[a.review_status]||a.review_status)+'</span><p>'+escapeHTML(a.asset_type)+' · Người tạo: '+escapeHTML(a.creator)+' · Chủ quyền: '+escapeHTML(a.rights_holder)+'</p><p>Nguồn: <a href="'+escapeHTML(a.source_uri)+'" target="_blank" rel="noopener noreferrer">'+escapeHTML(a.source_uri)+'</a></p><p>Giấy phép: '+escapeHTML(a.license_id)+' · Phạm vi: '+escapeHTML((a.allowed_scopes||[]).join(", ")||"chưa khai báo")+'</p><div class="asset-review-actions"><button class="button-secondary" data-id="'+escapeHTML(a.asset_id)+'" data-status="pending">Chờ duyệt</button><button class="button-primary" data-id="'+escapeHTML(a.asset_id)+'" data-status="approved">Duyệt</button><button class="button-secondary" data-id="'+escapeHTML(a.asset_id)+'" data-status="rejected">Từ chối</button><button class="button-secondary" data-id="'+escapeHTML(a.asset_id)+'" data-status="revoked">Thu hồi</button></div></article>').join("");
 document.querySelectorAll(".asset-review-actions button").forEach(b=>b.onclick=async()=>{const t=$("assetToken").value.trim()||localStorage.getItem("film-studio-token");if(t)localStorage.setItem("film-studio-token",t);try{await api("/assets/"+b.dataset.id+"/review","PUT",{review_status:b.dataset.status,review_note:"Chủ sở hữu cập nhật từ giao diện"});await reloadAssetRegistry()}catch(err){handle(err)}});
 }catch(err){$("assetFeedback").textContent="Không tải được sổ: "+err.message}
}
$("assetForm").onsubmit=async e=>{e.preventDefault();const token=$("assetToken").value.trim();if(token)localStorage.setItem("film-studio-token",token);const payload={asset_type:$("assetType").value,display_name:$("assetName").value.trim(),creator:$("assetCreator").value.trim(),rights_holder:$("assetRightsHolder").value.trim(),source_uri:$("assetSource").value.trim(),license_id:$("assetLicense").value.trim(),license_text_uri:$("assetLicenseUrl").value.trim(),allowed_scopes:Array.from(document.querySelectorAll('input[name="assetScope"]:checked')).map(x=>x.value),proof_reference:$("assetProof").value.trim(),notes:$("assetNotes").value.trim()};try{await api("/assets","POST",payload);e.target.reset();$("assetFeedback").textContent="Tư liệu đã đăng ký ở trạng thái Chưa xác minh.";await reloadAssetRegistry()}catch(err){handle(err)}};
$("reloadAssets").onclick=reloadAssetRegistry;reloadAssetRegistry();
