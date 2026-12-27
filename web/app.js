"use strict";
const $=id=>document.getElementById(id);
let selected=null;
const API_BASE=(window.STUDIO_API_BASE||"").replace(/\/$/,"");
const escapeHTML=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
async function api(path,method="GET",payload){
 const headers={"Content-Type":"application/json"};
 const token=$("sessionToken").value.trim();
 if(token)headers["X-Studio-Token"]=token;
 const result=await fetch(API_BASE+"/api"+path,{method,headers,body:payload===undefined?undefined:JSON.stringify(payload)});
 const data=await result.json().catch(()=>({}));
 if(!result.ok)throw Error(data.detail||("Lỗi HTTP "+result.status));
 return data;
}
function sourceLabel(uri){
 const label=escapeHTML(uri);
 return /^https?:\/\//i.test(uri)?'<a href="'+label+'" target="_blank" rel="noopener noreferrer">'+label+'</a>':label;
}
function handle(error){alert("Lỗi: "+error.message)}
async function refresh(){
 const projects=await api("/projects");
 $("projectList").innerHTML=projects.map(p=>'<div class="project '+(p.id===selected?"active":"")+'" data-id="'+escapeHTML(p.id)+'"><strong>'+escapeHTML(p.title)+'</strong><div class="hint">'+p.scene_count+' cảnh</div></div>').join("");
 document.querySelectorAll(".project").forEach(el=>el.onclick=()=>choose(el.dataset.id).catch(handle));
}
async function choose(id){
 selected=id;const p=await api("/projects/"+id);
 if(selected!==id)return;
 $("srt").href=API_BASE+"/api/projects/"+encodeURIComponent(id)+"/subtitles.srt";
 $("quality").textContent="";
 $("editor").hidden=false;$("selectedTitle").textContent=p.title;$("script").value=p.script||"";
 $("characters").innerHTML=p.characters.map(c=>'<div class="character"><strong>'+escapeHTML(c.name)+'</strong><p>'+escapeHTML(c.appearance)+'</p></div>').join("");
 $("scenes").innerHTML=p.scenes.map(s=>'<div class="scene"><div class="meta">Cảnh '+s.order+' · '+Number(s.duration||5)+' giây · '+escapeHTML(s.camera)+'</div><strong>'+escapeHTML(s.title)+'</strong><p>'+escapeHTML(s.description)+'</p></div>').join("");
 $("scenes").querySelectorAll(".scene").forEach((row,i)=>{
   const scene=p.scenes[i];
   const link=document.createElement("button");
   link.className="button-secondary";
   const caption=()=>{link.textContent="Liên kết tư liệu ("+(scene.asset_ids||[]).length+")";};
   caption();
   row.append(link);
   link.onclick=async()=>{
     link.disabled=true;
     try{
       const {assets}=await api("/assets");
       if(!assets.length)throw Error("Hãy đăng ký tư liệu ở mục 06 trước.");
       const form=document.createElement("form");
       form.className="asset-form";
       for(const asset of assets){
         const label=document.createElement("label");
         const box=document.createElement("input");
         box.type="checkbox";box.name="asset";box.value=asset.asset_id;
         box.checked=(scene.asset_ids||[]).includes(box.value);
         const allowed=(asset.allowed_scopes||[]).includes("production");
         label.append(box,document.createTextNode(" "+asset.display_name+" · "+
           (assetStatusLabels[asset.review_status]||"Chưa rõ")+(allowed?"":" · Thiếu quyền sản xuất")));
         form.append(label);
       }
       const save=document.createElement("button"), cancel=document.createElement("button");
       save.className="button-primary";save.textContent="Lưu liên kết";
       cancel.type="button";cancel.textContent="Đóng";cancel.className="button-secondary";
       cancel.onclick=()=>{form.remove();link.disabled=false;};
       form.append(save,cancel);
       form.onsubmit=async event=>{
         event.preventDefault();
         const asset_ids=new FormData(form).getAll("asset");
         if(!asset_ids.length)return handle(Error("Chọn ít nhất một tư liệu."));
         save.disabled=cancel.disabled=true;
         try{
           const result=await api("/projects/"+id+"/scenes/"+scene.id+"/assets","PUT",{asset_ids});
           scene.asset_ids=result.asset_ids;
           caption();form.remove();link.disabled=false;
         }catch(err){handle(err);}finally{save.disabled=cancel.disabled=false;}
       };
       row.append(form);
     }catch(err){link.disabled=false;handle(err);}
   };
 });
 $("renderResult").textContent="";await refresh();
}
$("newProject").onsubmit=async e=>{e.preventDefault();try{const p=await api("/projects","POST",{title:$("newTitle").value});$("newTitle").value="";await choose(p.id)}catch(err){handle(err)}};
$("saveScript").onclick=async()=>{if(!selected)return;try{const p=await api("/projects/"+selected);await api("/projects/"+selected,"PUT",{title:p.title,script:$("script").value});alert("Đã lưu")}catch(err){handle(err)}};
$("splitScenes").onclick=async()=>{if(!selected)return;try{await api("/projects/"+selected+"/scenes/from-script","POST",{script:$("script").value});await choose(selected)}catch(err){handle(err)}};
$("characterForm").onsubmit=async e=>{e.preventDefault();if(!selected)return;try{await api("/projects/"+selected+"/characters","POST",{name:$("charName").value,appearance:$("charAppearance").value,voice:$("charVoice").value});e.target.reset();await choose(selected)}catch(err){handle(err)}};
$("workflow").onclick=async()=>{
 const id=selected;
 if(!id)return;
 try{
   const plan=await api("/projects/"+id+"/production-workflow");
   if(selected===id)$("quality").textContent=plan.stages.map((step,i)=>
     (i+1)+". "+step.id+" · "+(step.prerequisites_met?"Đủ đầu vào":"Còn thiếu "+step.missing_inputs.join(", "))).join("\n")+"\nĐây là kế hoạch. Chưa thực thi.";
 }catch(err){handle(err);}
};
$("audit").onclick=async()=>{if(!selected)return;try{$("quality").textContent=JSON.stringify(await api("/projects/"+selected+"/quality"),null,2)}catch(err){handle(err)}};
$("shotlist").onclick=async()=>{if(!selected)return;try{const data=await api("/projects/"+selected+"/shotlist");const blob=new Blob([JSON.stringify(data,null,2)],{type:"application/json"});const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download="ke-hoach-quay.json";a.click();URL.revokeObjectURL(a.href)}catch(err){handle(err)}};
$("render").onclick=async()=>{if(!selected)return;try{$("renderResult").textContent="Đang dựng MP4 minh họa...";const d=await api("/projects/"+selected+"/render","POST",{});$("renderResult").innerHTML='<a href="'+escapeHTML(API_BASE+d.download_url)+'" download>Tải phim MP4</a>'}catch(err){$("renderResult").textContent="Chưa dựng được phim.";handle(err)}};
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
 const token=$("ownerFontToken").value.trim(); if(token)$("sessionToken").value=token;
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
 $("assetList").innerHTML=assets.map(a=>'<article class="asset-card"><strong>'+escapeHTML(a.display_name)+'</strong><span class="asset-status '+escapeHTML(a.review_status)+'">'+escapeHTML(assetStatusLabels[a.review_status]||a.review_status)+'</span><p>'+escapeHTML(a.asset_type)+' · Người tạo: '+escapeHTML(a.creator)+' · Chủ quyền: '+escapeHTML(a.rights_holder)+'</p><p>Nguồn: '+sourceLabel(a.source_uri)+'</p><p>Giấy phép: '+escapeHTML(a.license_id)+' · Phạm vi: '+escapeHTML((a.allowed_scopes||[]).join(", ")||"chưa khai báo")+'</p><div class="asset-review-actions"><button class="button-secondary" data-id="'+escapeHTML(a.asset_id)+'" data-status="pending">Chờ duyệt</button><button class="button-primary" data-id="'+escapeHTML(a.asset_id)+'" data-status="approved">Duyệt</button><button class="button-secondary" data-id="'+escapeHTML(a.asset_id)+'" data-status="rejected">Từ chối</button><button class="button-secondary" data-id="'+escapeHTML(a.asset_id)+'" data-status="revoked">Thu hồi</button></div></article>').join("");
 document.querySelectorAll(".asset-review-actions button").forEach(b=>b.onclick=async()=>{const t=$("assetToken").value.trim()||$("sessionToken").value;if(t)$("sessionToken").value=t;try{await api("/assets/"+b.dataset.id+"/review","PUT",{review_status:b.dataset.status,review_note:"Chủ sở hữu cập nhật từ giao diện"});await reloadAssetRegistry()}catch(err){handle(err)}});
 }catch(err){$("assetFeedback").textContent="Không tải được sổ: "+err.message}
}
$("assetForm").onsubmit=async e=>{e.preventDefault();const token=$("assetToken").value.trim();if(token)$("sessionToken").value=token;const payload={asset_type:$("assetType").value,display_name:$("assetName").value.trim(),creator:$("assetCreator").value.trim(),rights_holder:$("assetRightsHolder").value.trim(),source_uri:$("assetSource").value.trim(),license_id:$("assetLicense").value.trim(),license_text_uri:$("assetLicenseUrl").value.trim(),allowed_scopes:Array.from(document.querySelectorAll('input[name="assetScope"]:checked')).map(x=>x.value),proof_reference:$("assetProof").value.trim(),notes:$("assetNotes").value.trim()};try{await api("/assets","POST",payload);e.target.reset();$("assetFeedback").textContent="Tư liệu đã đăng ký ở trạng thái Chưa xác minh.";await reloadAssetRegistry()}catch(err){handle(err)}};
$("reloadAssets").onclick=reloadAssetRegistry;reloadAssetRegistry();
