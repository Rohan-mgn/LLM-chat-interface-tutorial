"""Production routing for source-bound drawing questions, before text counters."""
import json
import re
from contextlib import closing
from .drawings import Drawings
from .operations import previous_reply
from .claim_gate import escape


METADATA_PATTERNS={
    'project_title':r'\bproject\b(?!\s+(?:no\b|number\b))',
    'drawing_title':r'\bdrawing\s+title\b',
    'project_number':r'\bproject\s+(?:no\b|number\b)',
    'drawing_number':r'\bdrawing\s+(?:no\b|number\b)',
    'revision':r'\b(?:rev|revision)\b',
}


def metadata_fields(question):
    return [key for key,pattern in METADATA_PATTERNS.items() if re.search(pattern,question,re.I)]


def requests_metadata(question):
    return bool(re.search(r'\bproject\s+(?:name|title|no|number)\b',question,re.I)
                or any(key!='project_title' for key in metadata_fields(question)))


def intent(question):
    q=question.lower()
    if re.search(r'\b(height|width|diameter|dimensions?|distance between)\b',q):return 'dimension'
    if requests_metadata(q):return 'metadata'
    if re.search(r'\b(symbol|valves?|transmitters?|instrument|p&id|drawing|diagram|figure|vessel|pump|tank|pipeline)\b',q):
        if re.search(r'\b(count|how many|occurrences|appear)\b',q):return 'symbols'
        if re.search(r'\b(height|width|length|diameter|dimension|distance|measure)\b',q):return 'dimension'
        if re.search(r'\b(connect|connects|connected|trace|upstream|downstream|discharge|branches|flow path)\b',q):return 'connectivity'
        return 'inspect'
    return None


def metadata_answer(data,question,requested=None):
    requested=requested or metadata_fields(question) or ['revision']
    answers=[];regions=[];results={}
    for field in requested:
        candidates=[f for f in data['fields'] if f['key']==field]
        observed=[f for f in candidates if f['value'] is not None and f['status']=='observed']
        if observed and len({f['value'] for f in observed})==1:
            value=observed[0]['value']
            answer=f"{field.replace('_',' ').capitalize()}: **{escape(value)}**."
            source_labels={f['source_label'] for f in observed if f.get('source_label')}
            if field=='project_number' and len(source_labels)==1:
                answer=answer[:-1]+' (labeled '+escape(next(iter(source_labels)))+').'
            if len(requested)==1 and re.search(r'what does\s+\w+\s+mean',question,re.I):answer=f"**{escape(value)}** is the {field.replace('_',' ')} shown in this drawing's title block."
            regions.extend(observed+[region for finding in observed for region in finding.get('corroborating_regions',[])])
        else:
            value=None
            answer=f"The {field.replace('_',' ')} is unresolved. The native title-block and revision-table evidence does not identify one consistent, structurally supported value."
            ocr=data.get('coverage',{}).get('title_block_ocr',{})
            if ocr.get('status')=='completed':
                answer=f"The {field.replace('_',' ')} is unresolved. No unambiguous labeled value was found in the inspected title block; it has not been inferred from other identifiers."
            elif ocr.get('status')=='unavailable':
                answer=f"The {field.replace('_',' ')} is unresolved. "+ocr['reason']
        answers.append(answer);results[field]={'value':value,'fields':candidates}
    alternatives=[]
    if 'drawing_number' in requested:
        for field in data['fields']:
            if field['key']!='alternate_drawing_number' or field['status']!='observed' or field['value'] is None:continue
            label=field.get('source_label','Alternate drawing number')
            if (label,field['value']) in alternatives:continue
            alternatives.append((label,field['value']));regions.append(field)
            answers.append(escape(label)+': **'+escape(field['value'])+'**.')
    if any(f.get('origin') in ('windows_ocr','mixed_native_ocr') for f in regions):
        answers.append('Some title-block text was read using OCR. Inspect the original evidence region to verify the transcription.')
    details={'field_results':results}
    if alternatives:details['alternate_drawing_numbers']=[{'label':label,'value':value} for label,value in alternatives]
    if len(requested)==1:details.update(field=requested[0],**results[requested[0]])
    return '\n\n'.join(answers),regions,details


async def prepare(docs,job,question,files,_kind=None):
    kind=_kind or intent(question);pdfs=[f for f in files if f['mime_type']=='application/pdf']
    if not pdfs:return None
    if _kind is None:
        clean=question.casefold()
        for file in files:clean=clean.replace(file['original_filename'].casefold(),'')
        requested=[]
        if requests_metadata(clean):requested.append('metadata')
        if re.search(r'\b(count|how many|occurrences)\b',clean) and re.search(r'\b(symbols?|valves?|transmitters?|instruments?)\b',clean):requested.append('symbols')
        if re.search(r'\b(height|width|length|diameter|dimensions?|distance)\b',clean):requested.append('dimension')
        if re.search(r'\b(connects?|connected|trace|upstream|downstream|discharge|flow path)\b',clean):requested.append('connectivity')
        if len(requested)>1:
            parts=[await prepare(docs,job,question,files,k) for k in requested]
            tools=[tool for part in parts for tool in part['tools']]
            versions={}
            for tool in tools:
                if tool['file_id'] in versions and versions[tool['file_id']]!=tool['drawing_revision']:
                    from .evidence_release import SourceInvalidated
                    raise SourceInvalidated()
                versions[tool['file_id']]=tool['drawing_revision']
            Drawings(docs).check(job['conversation_id'],versions);job['drawing_versions']=versions
            return {'sources':[],'tools':tools,'direct':'\n\n'.join(p['direct'] for p in parts),'instructions':'',
                'debug':{'route':'DRAWING_MIXED','requested_operations':requested,'drawing_context':parts[-1]['debug'].get('drawing_context'),
                    'claim_gate':{'before_release':True,'method':'deterministic_mixed_drawing_tools'}}}
    previous=previous_reply(docs,job)
    context=json.loads(previous['details']).get('drawing_context') if previous and previous.get('details') else None
    if not kind and context and re.search(r'\b(what does|what about|same|that|its)\b',question,re.I):kind='metadata'
    if not kind:return None
    named=[f for f in pdfs if f['original_filename'].casefold() in question.casefold()]
    unnamed=question.casefold()
    for file in files:unnamed=unnamed.replace(file['original_filename'].casefold(),'')
    missing=re.findall(r'[\w.-]+\.pdf\b',unnamed)
    if missing:
        return {'sources':[],'tools':[],'direct':'Select or attach the requested PDF before asking again: '+', '.join(escape(n) for n in missing)+'.',
            'instructions':'','debug':{'route':'DRAWING_AMBIGUITY'}}
    selected=named
    all_selected=bool(re.search(r'\b(all|across|each|these|drawings|pdfs)\b',question,re.I))
    with closing(docs.connect()) as db:
        attached={r[0] for r in db.execute('SELECT file_id FROM message_files WHERE message_id=?',(job['user_message_id'],))}
    if not selected and not all_selected:
        selected=[f for f in pdfs if f['id'] in attached]
    followup=bool(re.search(r'\b(its|that|same|previous|what about|what does)\b',question,re.I))
    if not selected and context and not all_selected and followup:
        selected=[f for f in pdfs if f['id'] in context['files']]
        if any(f['sha256']!=context['files'][f['id']] for f in selected):
            raise ValueError('The earlier drawing changed. Identify the current drawing and operation.')
    selected=selected or pdfs
    if len(selected)>1 and not re.search(r'\b(all|across|each|these|drawings|pdfs)\b',question,re.I):
        return {'sources':[],'tools':[],'direct':'Which selected drawing should I inspect? '+', '.join(escape(f['original_filename']) for f in selected),
            'instructions':'','debug':{'route':'DRAWING_AMBIGUITY'}}
    clean=question
    for f in files:clean=clean.replace(f['original_filename'],'')
    page_match=re.search(r'\bpage\s+(\d+)\b',clean,re.I)
    same_scope=context and {f['id'] for f in selected}==set(context['files'])
    page=int(page_match[1]) if page_match else (context.get('page',1) if same_scope and followup and not named else 1)
    requested_fields=metadata_fields(question)
    if kind=='metadata' and not requested_fields and followup and context:
        requested_fields=context.get('metadata_fields') or metadata_fields(json.loads(previous['details']).get('original_query',''))
    service=Drawings(docs);answers=[];tools=[]
    for file in selected:
        job['queue'].put_nowait({'type':'status','message':'Inspecting native drawing geometry and title-block evidence...'})
        try:
            data=await service.analyze(job['conversation_id'],file['id'],page)
        except (OSError,TimeoutError) as error:
            # Worker/process failures are not evidence of zero symbols, and are
            # unrelated to the answering model. Preserve a narrow safe refusal.
            answers.append('**Unverified:** native drawing analysis is unavailable for '+escape(file['original_filename'])+
                '. The requested count, dimension or connection could not be verified; no engineering result has been established.')
            job.setdefault('drawing_unavailable',[]).append({'file_id':file['id'],'page':page,'reason':type(error).__name__})
            continue
        evidence_revision=service.revision(job['conversation_id'],file['id'])
        from .drawing_annotations import latest,trace_reviewed
        corrections=latest(service,job['conversation_id'],file['id'])
        if corrections:
            corrections={**corrections,'objects':[obj for obj in corrections['objects'] if obj['page']==page]}
            data['dimensions']+= [{'id':d['id'],'page':d['page'],'bbox':d['bbox'],'label':d['label'].lower(),'object_id':d['object_id'],'value_text':d['value'],'unit':d['unit'],'status':'observed','origin':'human_review_attestation','verification_id':corrections['id']} for d in corrections['objects'] if d['kind']=='dimension']
        location=f"{file['original_filename']} · PDF page {page}"
        regions=[];result={'page':page,'analysis_id':data['id'],'geometry_processed':True,'coverage':data['coverage']}
        if kind=='metadata':
            answer,regions,fields=metadata_answer(data,question,requested_fields);result.update(fields)
        elif kind=='symbols':
            templates=service.templates(job['conversation_id'],file['id'])
            matching=[key for key,t in templates.items() if any(alias in question.casefold() for alias in [t['name'].casefold(),*[a.casefold() for a in t.get('aliases',[])]])]
            if len(matching)!=1:
                answer='**Unverified:** select a symbol reference or define a supported template in the drawing viewer. No symbol total has been established.'
                result.update(label='Unverified',count=None)
            else:
                pages=list(range(1,data['page_count']+1)) if re.search(r'\b(all pages|across)\b',question,re.I) else [page]
                counted=await service.count(job['conversation_id'],file['id'],pages,matching[0])
                answer=f"**{counted['display_label']}: {counted['count']}** matches for {escape(templates[matching[0]]['name'])} in PDF page(s) {', '.join(map(str,pages))}."
                if counted['label']=='Exact':
                    answer+=' This is a local reviewer attestation. Independent expert acceptance remains Pending.'
                else:answer+=' This is not an independently verified total; missed or misclassified symbols remain possible.'
                result.update(counted);regions=counted['detections']
        elif kind=='dimension':
            result.update(dimensions=data['dimensions'],not_to_scale=data['not_to_scale']);regions=data['dimensions']
            dimensions=[d for d in data['dimensions'] if d.get('object_id') and d['object_id'].casefold() in question.casefold()
                        and d['label'] in question.casefold() and d['status']=='observed']
            if dimensions and len({(d['value_text'],d['unit']) for d in dimensions})==1:
                d=dimensions[0];answer=f"The explicitly stated {escape(d['label'])} of {escape(d['object_id'])} is **{escape(d['value_text'])} {escape(d['unit'])}**."
                if d.get('origin')=='human_review_attestation':answer+=' This is a published human-reviewed annotation; see the linked reviewer record.'
                target=re.search(r'\bin\s+(mm|cm|m|in|ft)\b',question,re.I)
                if target and target[1].lower()!=d['unit']:
                    from .drawing_validation import convert
                    converted=convert(d['value_text'],d['unit'],target[1].lower())
                    answer+=f" Converted: **{converted} {target[1].lower()}**."
                    result['calculation']={'value':converted,'unit':target[1].lower(),'source_id':d['id']}
            else:answer='A dimension for the requested object has not been established from an unambiguous associated specification or dimension line.'
            if data['not_to_scale']:answer+=' This drawing is marked NTS (not to scale), so image distances cannot establish physical dimensions.'
            if data['dimensions'] and not dimensions:answer+=' Native dimension annotations are available in the evidence viewer; select a supported equipment label and dimension.'
        elif kind=='connectivity':
            reviewed=trace_reviewed(corrections,question)
            result.update(graph=data['graph'],reviewed_path=reviewed)
            if reviewed and reviewed['status']=='human_reviewed_path':
                names=[e['label'] for e in reviewed['edges']]
                answer=f"The published human review connects **{escape(reviewed['start'])}** to **{escape(reviewed['end'])}** through "+', '.join(escape(n) for n in names)+'.'
                answer+=' '+reviewed['limitation']
                if reviewed['direction']!='supported':answer+=' Flow direction is not established along the entire path.'
                regions=reviewed['edges']
            else:answer='The native linework was inspected, but the requested engineering connection is unverified. Review and publish the relevant objects and process connections in the drawing viewer. Unresolved crossings are not treated as junctions, and flow direction is not assumed.'
        else:
            observed=[f for f in data['fields'] if f['value'] is not None]
            answer='\n'.join(f"{f['key'].replace('_',' ').capitalize()}: **{escape(f['value'])}**." for f in observed)
            answer+='\n\nNative text and vector geometry were processed. Title-block OCR, when available, is limited to the recorded evidence region. Full-page OCR, general image interpretation, and unspecified engineering classifications are unavailable in this drawing tool.'
            result['fields']=observed;regions=observed
        evidence_revision=result.get('analysis_revision',evidence_revision)
        service.check(job['conversation_id'],{file['id']:evidence_revision})
        answers.append(answer+'\n\nSource: '+escape(location)+'. Open the drawing evidence to inspect the original region.')
        tools.append({'operation':'drawing_'+kind,'file_id':file['id'],'files':[file['id']],'filename':file['original_filename'],
            'fingerprint':file['sha256'],'arguments':{'question':question,'page':page},'result':result,
            'source_regions':[{'page':r.get('page',page),'bbox':r['bbox'],'label':r.get('class',r.get('key',r.get('label','evidence')))} for r in regions],
            'drawing_revision':evidence_revision})
    job['drawing_versions']={t['file_id']:t['drawing_revision'] for t in tools}
    service.check(job['conversation_id'],job['drawing_versions'])
    return {'sources':[],'tools':tools,'direct':'\n\n'.join(answers),'instructions':'',
        'debug':{'route':'DRAWING_'+kind.upper(),'original_query':question,
            'drawing_unavailable':job.get('drawing_unavailable',[]),
            'drawing_context':{'files':{f['id']:f['sha256'] for f in selected},'page':page,'kind':kind,'metadata_fields':requested_fields},
            'claim_gate':{'before_release':True,'method':'deterministic_drawing_tool','independent_semantic_verification':False}}}
