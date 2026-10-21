(async()=>{
 const assert=(v,m)=>{if(!v)throw Error(m);};const tick=()=>new Promise(r=>setTimeout(r,80));
 const frame=document.getElementById('appFrame');frame.style.width=new URLSearchParams(location.search).has('mobile')?'390px':'100%';
 try{
  await new Promise(r=>{frame.onload=r;frame.src='/__offline_review/reviewer.html';});
  const w=frame.contentWindow,d=w.document,$=id=>d.getElementById(id);
  const assignment={version:1,kind:'assignment',issue_id:'synthetic_issue',reviewer_fingerprint:'test',sources:{},
    assignment:{id:'synthetic_assignment',reviewer_id:'synthetic_reviewer',item_ids:['a'],expires_at:Date.now()/1000+3600},
    evaluation:{id:'synthetic',track:'answer',synthetic:true},items:[{id:'a',category:'direct_fact',scope:null}],assets:[],
    materials:{a:{question:'<img src=x onerror="window.injected=true">',answer:'The pump moves water.'}},protocol:{rubric:{1:'Wrong',5:'Complete'}}};
  const load=async object=>{const data=new w.DataTransfer();data.items.add(new w.File([JSON.stringify(object)],'test.json',{type:'application/json'}));$('package').files=data.files;$('package').dispatchEvent(new w.Event('change'));for(let i=0;i<30&&$('workspace').hidden;i++)await tick();await tick();};
  await load(assignment);assert(!$('workspace').hidden,'Assignment loads');assert(!w.injected&&!$('material').querySelector('img'),'Untrusted material remains text');
  $('save').click();await tick();assert($('status').textContent.includes('Score all'),'Incomplete score rejected');
  for(const id of ['factual_accuracy','completeness','directness','clarity','citation_alignment','uncertainty','overall_usefulness'])$(id).value='5';
  $('all_material_claims_checked').checked=true;$('direct_success').checked=true;$('complete_coverage').checked=true;
  $('save').click();assert($('status').textContent.includes('Saved locally'),'Explicit item save');
  $('export').click();await tick();assert($('status').textContent.includes('attestation required'),'No automatic human attestation');
  let downloaded=null;w.URL.createObjectURL=blob=>{downloaded=blob;return 'blob:synthetic';};w.HTMLAnchorElement.prototype.click=function(){};
  $('attestation').checked=true;$('export').click();await tick();const submitted=JSON.parse(await downloaded.text());
  assert(submitted.kind==='submission'&&submitted.reviews.length===1,'Completed unsigned draft produced for CLI');
  assert(submitted.human_attestation===true,'Explicit attestation recorded');
  assignment.evaluation.track='drawing';assignment.items[0].scope={source_id:'sheet',source_hash:'a'.repeat(64),revision:'01',page:1,bbox:[0,0,500,500],symbol_class:'valve',profile_version:1,inclusion_rules:'all visible',drawing_type:'synthetic',nts:true};
  assignment.materials.a={instructions:'Annotate originals before predictions',scope:assignment.items[0].scope};await load(assignment);
  $('class').value='valve';['x1','y1','x2','y2'].forEach((id,i)=>$(id).value=[10,10,30,30][i]);$('add-symbol').click();await tick();
  assert(JSON.parse($('symbols').value).length===1,'Keyboard coordinate entry works');assert($('boxes').children.length===1,'Annotation appears');
  assert(d.documentElement.scrollWidth<=frame.clientWidth+2,'Mobile/desktop page avoids horizontal overflow');
  assert(d.querySelector('meta[http-equiv="Content-Security-Policy"]').content.includes("connect-src 'none'"),'Offline tool disallows network connections');
  await fetch('/__stage9_result',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({result:'PASS',checks:12})});
 }catch(e){await fetch('/__stage9_result',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({result:'FAIL',error:e.stack})});}
})();
