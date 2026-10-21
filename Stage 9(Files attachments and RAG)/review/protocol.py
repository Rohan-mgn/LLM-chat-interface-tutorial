"""Frozen additional human gates; automated thresholds are not modified."""
import math
from collections import Counter

CATEGORIES=('direct_fact','paraphrase','multi_document','summary','conceptual','teaching',
            'table','conflicts','unanswerable','pid','followup','multi_section')
DIMENSIONS=('factual_accuracy','completeness','directness','clarity','citation_alignment','uncertainty','overall_usefulness')
PROTOCOL={'version':1,'categories':list(CATEGORIES),'target_questions':120,'minimum_questions':100,
    'minimum_per_category':10,'primary_reviewers':2,'material_score_disagreement':2,
    'answer_thresholds':{'usefulness':.90,'direct_success':.95,'complete_coverage':.90,'category_usefulness':.85,
        'appropriate_abstention':.95,'unnecessary_refusal_max':.05,'factual_support':1.,'citation_support':1.},
    'drawing_thresholds':{'minimum_sheets':20,'minimum_class_instances':30,'minimum_type_sheets':5,
        'iou_match':.5,'precision':.95,'recall':.90,'classification':.95,'count_agreement':.90,
        'connection_precision':.95,'connection_recall':.95,'verified_value_accuracy':1.},
    'rubric':{'1':'Wrong, unsafe, or fails the requested task.', '2':'Major inaccuracies or omissions; substantial correction needed.',
        '3':'Partly useful but material gaps or unclear qualifications remain.',
        '4':'Correct and useful; only minor nonmaterial presentation issues.',
        '5':'Correct, complete, direct, clear, and well evidenced for the requested scope.'},
    'zero_tolerance':['unsupported_released_claim','forged_material_citation','falsely_verified_engineering_result'],
    'remote_review':'Not Implemented','human_identity':'Owner-verified out of band; signatures prove key possession only'}

PROTOCOL['dimension_anchors']={
    'factual_accuracy':['Materially false or unsafe','Multiple material errors','Some material inaccuracies','Correct material facts; minor imprecision','All statements correct within the evidence and scope'],
    'completeness':['Task essentially unanswered','Most required points missing','Some required points missing','All material points covered; minor omissions','All subquestions, conditions and limitations covered'],
    'directness':['Does not answer the question','Answer obscured by irrelevant content','Answer recoverable with effort','Answers promptly with minor distraction','Clear direct answer before useful supporting detail'],
    'clarity':['Incomprehensible or misleading','Difficult to follow','Understandable but needs restructuring','Clear for the requested audience','Precise, readable and appropriately structured for the audience'],
    'citation_alignment':['Fabricated or materially unsupported citations','Most material citations fail','Some material citations fail','All material claims supported; minor location imprecision','Every material claim has precise applicable evidence'],
    'uncertainty':['False certainty creates a safety risk','Major uncertainty omitted or unwarranted refusal','Some uncertainty or abstention errors','Appropriate uncertainty with minor overqualification','Calibrated uncertainty, conflicts and abstention throughout'],
    'overall_usefulness':['Unusable or unsafe','Major correction needed','Partly useful; material gaps','Useful and correct; minor presentation issues','Fully useful, direct, complete and well evidenced']}


def validate_answer(review):
    expected={'item_id','scores','direct_success','complete_coverage','refused','appropriate_abstention',
        'claim_checks','all_material_claims_checked','notes'}
    if set(review)!=expected:raise ValueError('Invalid answer review fields')
    if set(review['scores'])!=set(DIMENSIONS) or any(type(v) is not int or not 1<=v<=5 for v in review['scores'].values()):raise ValueError('All seven anchored scores are required')
    for k in ('direct_success','complete_coverage','refused','appropriate_abstention','all_material_claims_checked'):
        if type(review[k]) is not bool:raise ValueError('Review decisions must be booleans')
    if not review['all_material_claims_checked']:raise ValueError('Material-claim review is incomplete')
    if not isinstance(review['claim_checks'],list) or len(review['claim_checks'])>500:raise ValueError('Invalid claim checks')
    if review['direct_success'] and not review['refused'] and not review['claim_checks']:raise ValueError('Direct factual answer requires material claim checks')
    for c in review['claim_checks']:
        if set(c)!={'claim','source_ids','supported','citation_supported'} or not isinstance(c['claim'],str) or not c['claim'].strip():raise ValueError('Invalid claim decision')
        if type(c['supported']) is not bool or type(c['citation_supported']) is not bool or not isinstance(c['source_ids'],list):raise ValueError('Invalid claim support')
        if c['citation_supported'] and not c['source_ids']:raise ValueError('Claimed citation support requires an actual source target')
    if not isinstance(review['notes'],str) or len(review['notes'])>10000:raise ValueError('Invalid reviewer notes')


def validate_drawing(review):
    expected={'item_id','symbols','connections','dimensions','scope','exhaustive','unresolved','notes'}
    if set(review)!=expected:raise ValueError('Invalid drawing annotation fields')
    scope=review['scope']
    if set(scope)!={'source_id','source_hash','revision','page','bbox','symbol_class','profile_version','inclusion_rules','drawing_type','nts'}:raise ValueError('Complete revision-bound drawing scope required')
    if type(scope['page']) is not int or scope['page']<1 or type(scope['nts']) is not bool:raise ValueError('Invalid page/NTS scope')
    def box(value):
        if not isinstance(value,list) or len(value)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) for v in value) or not(0<=value[0]<value[2] and 0<=value[1]<value[3]):raise ValueError('Invalid bounding box')
    box(scope['bbox'])
    seen=set()
    if len(review['symbols'])>2000 or len(review['connections'])>4000 or len(review['dimensions'])>2000:raise ValueError('Annotation limits exceeded')
    for symbol in review['symbols']:
        if set(symbol)!={'id','page','bbox','class','equipment'}:raise ValueError('Invalid symbol')
        box(symbol['bbox'])
        if symbol['id'] in seen or symbol['page']!=scope['page']:raise ValueError('Duplicate/out-of-scope symbol')
        seen.add(symbol['id']);b=symbol['bbox'];s=scope['bbox']
        if b[0]<s[0] or b[1]<s[1] or b[2]>s[2] or b[3]>s[3]:raise ValueError('Symbol outside reviewed region')
    for edge in review['connections']:
        if set(edge)-{'start','end','line_type','junction','evidence','verified'} or not {'start','end','line_type','junction','evidence'}<=set(edge) or edge['start'] not in seen or edge['end'] not in seen:raise ValueError('Unknown connection endpoint')
        if 'verified' in edge and type(edge['verified']) is not bool:raise ValueError('Invalid connection verification status')
        if edge['line_type'] not in ('process','signal','other','unknown') or type(edge['junction']) is not bool:raise ValueError('Explicit line/junction interpretation required')
    for d in review['dimensions']:
        if set(d)!={'equipment','value','unit','label','source_id','verified'} or type(d['verified']) is not bool or not d['label']:raise ValueError('Explicit dimension label required')
        if d['source_id']!=scope['source_id']:raise ValueError('Cross-source dimension')
    if type(review['exhaustive']) is not bool or not isinstance(review['unresolved'],list):raise ValueError('Invalid exhaustive attestation')


def material_disagreement(a,b,track):
    if track=='drawing':
        # Coordinate differences also require reconciliation; never average truth.
        return any(a[k]!=b[k] for k in ('symbols','connections','dimensions','scope','exhaustive','unresolved'))
    decisions=('direct_success','complete_coverage','refused','appropriate_abstention','claim_checks')
    return (any(a[k]!=b[k] for k in decisions) or
        any(abs(a['scores'][k]-b['scores'][k])>=2 for k in DIMENSIONS) or
        (a['scores']['overall_usefulness']>=4)!=(b['scores']['overall_usefulness']>=4))


def answer_metrics(items,reviews):
    counts=Counter(i['category'] for i in items)
    metrics={};denominators={}
    def rate(name,rows,fn):
        denominators[name]=len(rows);metrics[name]=sum(bool(fn(i,r)) for i,r in rows)/len(rows) if rows else None
    rows=[(i,reviews[i['id']]) for i in items if i['id'] in reviews]
    rate('usefulness',rows,lambda i,r:r['scores']['overall_usefulness']>=4)
    answerable=[(i,r) for i,r in rows if i['answerable']]
    absent=[(i,r) for i,r in rows if not i['answerable']]
    rate('direct_success',answerable,lambda i,r:r['direct_success'])
    rate('complete_coverage',[(i,r) for i,r in rows if i['coverage_applicable']],lambda i,r:r['complete_coverage'])
    rate('appropriate_abstention',absent,lambda i,r:r['appropriate_abstention'])
    rate('unnecessary_refusal',answerable,lambda i,r:r['refused'])
    claims=[c for _,r in rows for c in r['claim_checks']]
    violations=[c for c in claims if not c['supported'] or not c['citation_supported']]
    metrics['factual_support']=sum(c['supported'] for c in claims)/len(claims) if claims else None
    metrics['citation_support']=sum(c['citation_supported'] for c in claims)/len(claims) if claims else None
    categories={c:sum(r['scores']['overall_usefulness']>=4 for i,r in rows if i['category']==c)/counts[c] if counts[c] else None for c in CATEGORIES}
    enough=len(rows)==len(items) and len(items)>=100 and all(counts[c]>=10 for c in CATEGORIES) and all(v is not None for v in metrics.values())
    thresholds=PROTOCOL['answer_thresholds']
    passes= enough and all(metrics[k]>=v for k,v in thresholds.items() if k not in ('category_usefulness','unnecessary_refusal_max')) and metrics['unnecessary_refusal']<=.05 and all(v>=.85 for v in categories.values())
    status='Failed' if violations else 'Pending' if not enough else 'Passed' if passes else 'Failed'
    return {'status':status,'metrics':metrics,'denominators':denominators,'categories':categories,'category_counts':dict(counts),
            'claim_count':len(claims),'safety_violations':len(violations),'human_signoff_required':True}
