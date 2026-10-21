"""Independent annotation matching, with finite-sample qualification gates."""
from collections import Counter,defaultdict
from decimal import Decimal
from .protocol import PROTOCOL,validate_drawing


def overlap(a,b):
    intersection=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    union=(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-intersection
    return intersection/union if union else 0


def measure(evaluation,truth,predictions,_breakdown=True):
    if set(predictions)!={i['id'] for i in evaluation['items']}:raise ValueError('Candidate predictions must cover each frozen item')
    stats=defaultdict(Counter);totals=Counter();ious=[];sheets=set();types=defaultdict(set);violations=[]
    for item in evaluation['items']:
        actual=truth[item['id']];candidate=predictions[item['id']]
        if set(candidate)!={'annotation','label','verified_values'} or candidate['label'] not in ('Estimated','Partial','Unverified','Exact','Abstained'):raise ValueError('Invalid prediction record')
        pred=candidate['annotation'];validate_drawing(pred)
        if pred['scope']!=actual['scope']:raise ValueError('Candidate drawing source/revision/scope mismatch')
        scope=actual['scope'];sheet=(scope['source_hash'],scope['page']);sheets.add(sheet);types[scope['drawing_type']].add(sheet)
        pairs=sorted(((overlap(p['bbox'],a['bbox']),i,j) for i,p in enumerate(pred['symbols']) for j,a in enumerate(actual['symbols']) if p['page']==a['page']),reverse=True)
        used_p=set();used_a=set();mapping={}
        for score,i,j in pairs:
            if score<PROTOCOL['drawing_thresholds']['iou_match'] or i in used_p or j in used_a:continue
            used_p.add(i);used_a.add(j);p=pred['symbols'][i];a=actual['symbols'][j];mapping[p['id']]=a['id'];ious.append(score)
            stats[a['class']]['matched']+=1;totals['matched']+=1
            correct=p['class']==a['class'];stats[a['class']]['classified']+=correct;totals['classified']+=correct
            # Detection recall/precision are class-specific, not just overlap.
            if correct:stats[a['class']]['true_positive']+=1
        for p in pred['symbols']:stats[p['class']]['predicted']+=1;totals['predicted']+=1
        for a in actual['symbols']:stats[a['class']]['actual']+=1;totals['actual']+=1
        totals['count_scopes']+=1;totals['count_agree']+=len(pred['symbols'])==len(actual['symbols'])
        if candidate['label']=='Exact' and (not actual['exhaustive'] or actual['unresolved'] or len(pred['symbols'])!=len(actual['symbols']) or len(used_a)!=len(actual['symbols']) or any(pred['symbols'][i]['class']!=actual['symbols'][j]['class'] for _,i,j in pairs if i in used_p and mapping.get(pred['symbols'][i]['id'])==actual['symbols'][j]['id'])):
            violations.append({'item_id':item['id'],'kind':'falsely_verified_count'})
        def edge(e,m=None):
            ends=sorted([m.get(e['start'],'unmatched:'+e['start']),m.get(e['end'],'unmatched:'+e['end'])]) if m is not None else sorted([e['start'],e['end']])
            return tuple(ends)+(e['line_type'],e['junction'])
        expected={edge(e) for e in actual['connections']};observed={edge(e,mapping) for e in pred['connections']}
        totals['connections_actual']+=len(expected);totals['connections_predicted']+=len(observed);totals['connections_correct']+=len(expected&observed)
        for connection in pred['connections']:
            if connection.get('verified') and edge(connection,mapping) not in expected:violations.append({'item_id':item['id'],'kind':'falsely_verified_connection'})
        def dimension(d):return (d['equipment'],str(Decimal(str(d['value'])).normalize()),d['unit'],d['label'],d['source_id'])
        expected_dimensions={dimension(d) for d in actual['dimensions']}
        for value in candidate['verified_values']:
            totals['verified_values']+=1
            if dimension(value) not in expected_dimensions:violations.append({'item_id':item['id'],'kind':'falsely_verified_dimension'})
            else:totals['verified_correct']+=1
        for dimension_value in pred['dimensions']:
            if dimension_value['verified'] and dimension(dimension_value) not in expected_dimensions:violations.append({'item_id':item['id'],'kind':'falsely_verified_dimension'})
    def ratio(a,b):return a/b if b else None
    metrics={'precision':ratio(totals['matched'],totals['predicted']),'recall':ratio(totals['matched'],totals['actual']),
        'classification':ratio(totals['classified'],totals['matched']),'count_agreement':ratio(totals['count_agree'],totals['count_scopes']),
        'connection_precision':ratio(totals['connections_correct'],totals['connections_predicted']),
        'connection_recall':ratio(totals['connections_correct'],totals['connections_actual']),
        'verified_value_accuracy':ratio(totals['verified_correct'],totals['verified_values']),
        'mean_iou':sum(ious)/len(ious) if ious else None}
    thresholds=PROTOCOL['drawing_thresholds'];classes={}
    for name in set(stats)|set(evaluation['supported_classes']):
        s=stats[name];precision=ratio(s['true_positive'],s['predicted']);recall=ratio(s['true_positive'],s['actual']);classification=ratio(s['classified'],s['matched'])
        enough=s['actual']>=thresholds['minimum_class_instances'] and all(v is not None for v in (precision,recall,classification))
        classes[name]={'instances':s['actual'],'precision':precision,'recall':recall,'classification':classification,
            'status':'Not Qualified' if not enough else 'Passed' if precision>=.95 and recall>=.90 and classification>=.95 else 'Failed'}
    by_type={name:{'sheets':len(types[name]),'status':'Passed' if len(types[name])>=thresholds['minimum_type_sheets'] else 'Not Qualified'} for name in set(types)|set(evaluation['drawing_types'])}
    if _breakdown:
        for name in by_type:
            subset=[i for i in evaluation['items'] if truth[i['id']]['scope']['drawing_type']==name]
            if subset:
                details=measure({**evaluation,'items':subset},truth,{i['id']:predictions[i['id']] for i in subset},False)
                by_type[name].update(metrics=details['metrics'],counts=details['counts'])
    enough=len(sheets)>=20 and bool(classes) and bool(by_type) and all(c['status']!='Not Qualified' for c in classes.values()) and all(t['status']=='Passed' for t in by_type.values()) and all(metrics[k] is not None for k in ('precision','recall','classification','count_agreement','connection_precision','connection_recall','verified_value_accuracy'))
    passed=enough and all(metrics[k]>=thresholds[k] for k in ('precision','recall','classification','count_agreement','connection_precision','connection_recall','verified_value_accuracy')) and all(c['status']=='Passed' for c in classes.values())
    return {'status':'Failed' if violations else 'Not Qualified' if not enough else 'Passed' if passed else 'Failed',
        'metrics':metrics,'counts':dict(totals),'sheets':len(sheets),'per_class':classes,'per_drawing_type':by_type,'safety_violations':violations,
        'limitations':'Finite frozen scopes only; no general or future engineering-safety guarantee.'}
