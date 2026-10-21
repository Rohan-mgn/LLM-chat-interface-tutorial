"use strict";
(() => {
  const $ = id => document.getElementById(id);
  const dimensions = ["factual_accuracy","completeness","directness","clarity","citation_alignment","uncertainty","overall_usefulness"];
  let assignment=null, reviews={}, urls=[], active=null, origin=null;
  const status = text => { $("status").textContent=text; };
  const parse = (id) => { const v=JSON.parse($(id).value);if(!Array.isArray(v))throw Error(id+" must be an array");return v; };
  const download = (value,name) => { const url=URL.createObjectURL(new Blob([JSON.stringify(value,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000); };
  const binding = () => Object.fromEntries(["issue_id","assignment","reviewer_fingerprint","evaluation","sources",...(assignment.primary_review_hashes?["primary_review_hashes"]:[])].map(k=>[k,assignment[k]]));
  const safe = fn => async (...args) => {try{await fn(...args);}catch(e){status("Not saved: "+e.message);}};
  for(const d of dimensions){const l=document.createElement("label");l.textContent=d.replaceAll("_"," ")+" ";const s=document.createElement("select");s.id=d;for(const n of ["",1,2,3,4,5]){const o=document.createElement("option");o.value=n;o.textContent=n||"Select score";s.append(o);}l.append(s);$("scores").append(l);}
  $("package").addEventListener("change",safe(async e=>{
    const file=e.target.files[0];if(!file||file.size>32*1024*1024)throw Error("Assignment exceeds local size limit");
    const data=JSON.parse(await file.text());if(data.kind!=="assignment"||data.version!==1||!Array.isArray(data.items)||!Array.isArray(data.assets)||data.assets.length>64)throw Error("Invalid decrypted assignment");
    if(data.assignment.expires_at*1000<=Date.now())throw Error("Assignment expired");
    assignment=data;reviews={};active=null;urls.forEach(URL.revokeObjectURL);urls=[];$("assets").replaceChildren();$("preview").replaceChildren();$("item").replaceChildren();
    for(const item of data.items){const option=document.createElement("option");option.value=item.id;option.textContent=item.id+" — "+item.category;$("item").append(option);}
    for(const asset of data.assets){
      if(!["application/pdf","image/png","text/plain","text/csv"].includes(asset.media_type))throw Error("Unsupported asset type");
      const raw=Uint8Array.from(atob(asset.data),c=>c.charCodeAt(0));const url=URL.createObjectURL(new Blob([raw],{type:asset.media_type}));urls.push(url);
      const a=document.createElement("a");a.textContent="Original evidence: "+asset.id;a.href=url;a.download=asset.id+({"application/pdf":".pdf","image/png":".png","text/plain":".txt","text/csv":".csv"}[asset.media_type]);$("assets").append(a);
      if(asset.media_type==="image/png"){const o=document.createElement("option");o.value=url;o.textContent=asset.id;$("preview").append(o);}
    }
    $("rubric").textContent=Object.entries(data.protocol.rubric).map(([k,v])=>k+": "+v).join("\n");$("workspace").hidden=false;
    for(const d of dimensions){const anchors=data.protocol.dimension_anchors?.[d];if(anchors)for(let n=1;n<=5;n++)$(d).options[n].textContent=n+": "+anchors[n-1];}
    loadItem();loadImage();status((data.evaluation.synthetic?"SYNTHETIC DEMONSTRATION. ":"")+"Assigned to "+data.assignment.reviewer_id+". Human acceptance remains Pending.");
  }));
  function loadItem(){active=$("item").value;const item=assignment.items.find(i=>i.id===active);const drawing=assignment.evaluation.track==="drawing";const r=reviews[active]||{};
    $("material").textContent=JSON.stringify({material:assignment.materials[active],scope:item.scope,primary_reviews:assignment.primary_reviews?.[active]},null,2);
    $("answer-review").hidden=drawing;$("drawing-review").hidden=!drawing;
    for(const d of dimensions)$(d).value=r.scores?.[d]||"";
    for(const b of ["direct_success","complete_coverage","refused","appropriate_abstention","all_material_claims_checked","exhaustive"])$(b).checked=r[b]===true;
    for(const a of ["claim_checks","symbols","connections","dimensions","unresolved"])$(a).value=JSON.stringify(r[a]||[],null,2);
    $("notes").value=r.notes||"";$("attestation").checked=false;paint();
  }
  $("item").addEventListener("change",safe(loadItem));
  function loadImage(){const url=$("preview").value;if(!url)return;const img=new Image();img.onload=()=>{$("drawing").setAttribute("viewBox",`0 0 ${img.naturalWidth} ${img.naturalHeight}`);$("sheet").setAttribute("href",url);$("sheet").setAttribute("width",img.naturalWidth);$("sheet").setAttribute("height",img.naturalHeight);};img.src=url;}
  $("preview").addEventListener("change",safe(loadImage));
  const point=e=>{const p=new DOMPoint(e.clientX,e.clientY).matrixTransform($("drawing").getScreenCTM().inverse());return [Math.max(0,p.x),Math.max(0,p.y)];};
  $("drawing").addEventListener("pointerdown",e=>{origin=point(e);$("drawing").setPointerCapture(e.pointerId);});
  $("drawing").addEventListener("pointerup",safe(e=>{if(!origin)return;const end=point(e);["x1","y1","x2","y2"].forEach((id,i)=>$(id).value=[Math.min(origin[0],end[0]),Math.min(origin[1],end[1]),Math.max(origin[0],end[0]),Math.max(origin[1],end[1])][i].toFixed(2));origin=null;}));
  function paint(){$("boxes").replaceChildren();for(const symbol of parse("symbols")){const [x,y,x2,y2]=symbol.bbox;const r=document.createElementNS("http://www.w3.org/2000/svg","rect");for(const [k,v] of Object.entries({x,y,width:x2-x,height:y2-y}))r.setAttribute(k,v);const t=document.createElementNS("http://www.w3.org/2000/svg","title");t.textContent=symbol.id+": "+symbol.class;r.append(t);$("boxes").append(r);}}
  $("add-symbol").addEventListener("click",safe(()=>{const bbox=["x1","y1","x2","y2"].map(id=>Number($(id).value));if(!$("class").value||!bbox.every(Number.isFinite)||bbox[2]<=bbox[0]||bbox[3]<=bbox[1])throw Error("Enter class and valid coordinates");const symbols=parse("symbols");symbols.push({id:"symbol_"+crypto.randomUUID().replaceAll("-",""),page:assignment.items.find(i=>i.id===active).scope.page,bbox,class:$("class").value,equipment:$("equipment").value});$("symbols").value=JSON.stringify(symbols,null,2);paint();}));
  function save(){if(!active)throw Error("Load an assignment");let r={item_id:active,notes:$("notes").value};if(assignment.evaluation.track==="answer"){r.scores=Object.fromEntries(dimensions.map(d=>[d,Number($(d).value)]));if(Object.values(r.scores).some(n=>n<1||n>5))throw Error("Score all seven dimensions");for(const b of ["direct_success","complete_coverage","refused","appropriate_abstention","all_material_claims_checked"])r[b]=$(b).checked;r.claim_checks=parse("claim_checks");if(!r.all_material_claims_checked)throw Error("Complete the material claim inspection");}else{for(const a of ["symbols","connections","dimensions","unresolved"])r[a]=parse(a);r.exhaustive=$("exhaustive").checked;r.scope=assignment.items.find(i=>i.id===active).scope;}reviews[active]=r;status("Saved locally in memory: "+active+". Nothing has been signed or submitted.");}
  $("save").addEventListener("click",safe(save));
  $("draft").addEventListener("click",safe(()=>download({kind:"local_draft",binding:binding(),reviews},"review-draft.json")));
  $("restore").addEventListener("change",safe(async e=>{const f=e.target.files[0];if(!f||f.size>4*1024*1024)throw Error("Draft too large");const d=JSON.parse(await f.text());if(d.kind!=="local_draft"||JSON.stringify(d.binding)!==JSON.stringify(binding())||Object.keys(d.reviews).some(id=>!assignment.assignment.item_ids.includes(id)))throw Error("Draft belongs to another assignment");reviews=d.reviews;loadItem();}));
  $("export").addEventListener("click",safe(()=>{save();if(!$("attestation").checked)throw Error("Human completion attestation required");if(assignment.assignment.item_ids.some(id=>!reviews[id]))throw Error("Complete all assigned items");download({version:1,kind:"submission",submission_id:crypto.randomUUID().replaceAll("-",""),binding:binding(),reviews:assignment.assignment.item_ids.map(id=>reviews[id]),submitted_at:Date.now()/1000,human_attestation:true},"review-submission.json");}));
})();
