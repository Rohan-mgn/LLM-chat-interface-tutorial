"""Bounded table intent interpretation and validation before arithmetic."""
import re
from .table_tools import number


def mentioned(value, question):
    return bool(re.search(r'(?<!\w)'+re.escape(str(value))+r'(?!\w)',question,re.I))


def values(table, column):
    return list(dict.fromkeys(str(r['cells'].get(column,'')) for r in table['rows']))


def catalog(tables, question):
    result=[]
    for table in tables.values():
        columns=[]
        for column in table['headers']:
            domain=values(table,column)
            selected=list(dict.fromkeys([v for v in domain if v and mentioned(v,question)]+domain[:8]+domain[-4:]))[:24]
            columns.append({'name':column,'values':selected,'complete':len(selected)==len(domain),'distinct_count':len(domain)})
        result.append({'name':table['name'],'columns':columns,'row_count':len(table['rows'])})
    return result


def numeric_columns(table):
    result=[]
    for column in table['headers']:
        valid=0
        for value in values(table,column):
            try:valid+=number(value) is not None
            except ValueError:pass
        if valid:result.append(column)
    return result


def operation(question):
    for pattern,op in [(r'\b(average|mean)\b','average'),(r'\b(total|sum|spend|spent|spending)\b','sum'),
                       (r'\b(minimum|min)\b','min'),(r'\b(maximum|max)\b','max'),(r'\b(count|how many)\b','count')]:
        if re.search(pattern,question,re.I):return op
    return None


def deterministic(question, tables):
    if len(tables)!=1:return None
    table=next(iter(tables.values()));headers=table['headers'];q=question.strip()
    count=re.fullmatch(r'(?:how many|count(?: the)?|number of)\s+(?:rows|records|entries)(?:\s+(?:are there|are in (?:this|the) table))?\s*[?.!]*',q,re.I)
    if count:return {'table':table['name'],'group_by':[],'filters':[],'aggregates':[{'column':None,'op':'count'}],'comparisons':[],'ranking':None}
    if re.search(r'\b(exclude|excluding|except|where|between|at least|greater than|less than)\b',q,re.I):return None
    numeric=numeric_columns(table)
    measures=[h for h in numeric if mentioned(h,q)]
    if not measures and len(numeric)==1:measures=numeric
    if len(measures)!=1:return None
    measure=measures[0];op=operation(q) or 'sum'
    base={'table':table['name'],'group_by':[],'filters':[],'aggregates':[{'column':measure,'op':op}], 'comparisons':[],'ranking':None}
    subset=re.search(r'\bfor\s+(.+?)\s+only\s*,?',q,re.I)
    selector_query=q[:subset.start()]+q[subset.end():] if subset else q
    selector_query=re.sub(r'\s+using the signed (?:starting balance|baseline) as the denominator(?=[?.!]*$)','',selector_query,flags=re.I)
    change=re.search(r'\bfrom\s+(.+?)\s+to\s+(.+?)(?:\s+as\s+a\s+percentage|\s+in\s+percentage\s+points|[?.!]|$)',selector_query,re.I)
    if change and re.search(r'\b(change|increase|decrease|growth|difference|ratio)\b',q,re.I):
        before,after=(v.strip() for v in change.groups())
        groups=[h for h in headers if h!=measure and before.casefold() in {v.casefold() for v in values(table,h)}]
        if len(groups)!=1:return None
        group=groups[0];domain=values(table,group)
        # Missing requested periods remain missing, not silently substituted.
        before=next(v for v in domain if v.casefold()==before.casefold())
        after=next((v for v in domain if v.casefold()==after.casefold()),after)
        if after not in domain and not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',after):return None
        metric='percentage_point_change' if re.search(r'percentage[- ]point|percentage points',q,re.I) else 'percent_change' if re.search(r'percent',q,re.I) else 'ratio' if re.search(r'ratio',q,re.I) else 'difference'
        # Consume the only supported subset grammar completely; never drop it.
        if subset:
            matches=[(h,v) for h in headers if h not in (group,measure) for v in values(table,h) if v and v.casefold()==subset[1].casefold()]
            if len(matches)!=1:return None
            h,v=matches[0];base['filters']=[{'column':h,'op':'eq','value':v}]
        elif re.search(r'\b(for|only|with|without|and|or|before|after)\b',q[:change.start()],re.I):return None
        base['group_by']=[group]
        base['comparisons']=[{'aggregate':0,'baseline':{group:before},'current':{group:after},'metrics':[metric]}]
        validate(question,table,base)
        return base
    ranked=re.fullmatch(r'Rank (?:the )?(.+?) by (total|sum|average|mean|minimum|maximum) '+re.escape(measure)+
        r',? (highest|lowest) first\.?(?: Show the (highest|lowest) rank including ties\.)?',q,re.I)
    if ranked:
        group=next((h for h in headers if h.casefold().rstrip('s')==ranked[1].casefold().rstrip('s')),None)
        if not group or group==measure or (ranked[4] and ranked[4].casefold()!=ranked[3].casefold()):return None
        base['group_by']=[group];base['aggregates'][0]['op']=operation(ranked[2])
        base['ranking']={'aggregate':0,'direction':'descending' if ranked[3].lower()=='highest' else 'ascending',
                         'limit':1 if ranked[4] else len(values(table,group))}
        validate(question,table,base)
        return base
    rank=re.fullmatch(r'(?:which|what)\s+(.+?)\s+(?:spent|has|had)\s+(?:the\s+)?(more|most|less|least|highest|lowest)(?:\s+(?:money|total|spending|'+re.escape(measure)+r'))?(?:,?\s+and why)?[?.!]*',q,re.I)
    if rank:
        group=next((h for h in headers if h.casefold().rstrip('s')==rank[1].casefold().rstrip('s')),None)
        if not group or group==measure:return None
        base['group_by']=[group];base['aggregates'][0]['op']='sum' if 'spent' in q.casefold() else op
        base['ranking']={'aggregate':0,'direction':'ascending' if rank[2].lower() in ('less','least','lowest') else 'descending','limit':1}
        validate(question,table,base)
        return base
    return None


def validate(question, table, spec):
    """Fail closed on provable intent mismatches. Schema correctness is separate."""
    headers=table['headers'];groups=spec.get('group_by',[]);filters=spec.get('filters',[])
    requested=operation(question)
    # Bind explicit aggregate words to their column rather than applying the
    # first operation in the question to every measure.
    explicit={}
    for column in headers:
        match=re.search(r'\b(total|sum|average|mean|minimum|min|maximum|max|count)\s+(?:of\s+)?'+re.escape(column)+r'(?!\w)',question,re.I)
        if match:explicit[column]=operation(match[1])
    mentioned_measures={h for h in numeric_columns(table) if mentioned(h,question)}
    selected_measures={a.get('column') for a in spec['aggregates'] if a.get('column') is not None}
    if mentioned_measures and selected_measures-mentioned_measures:
        raise ValueError('The selected measure does not match the requested column.')
    if set(explicit)-selected_measures:
        raise ValueError('A requested measure is missing.')
    if not filters and re.search(r'\b(where|only|excluding|exclude|except|at least|at most)\b',question,re.I):
        raise ValueError('The requested population restriction is missing.')
    for aggregate in spec['aggregates']:
        if aggregate.get('column') is not None and aggregate['column'] not in headers:raise ValueError('Unknown measure column.')
        expected=explicit.get(aggregate.get('column')) if explicit else requested
        if expected and aggregate['op']!=expected:raise ValueError('The selected aggregation does not match the requested operation.')
    equalities={}
    for f in filters:
        if f['column'] not in headers:raise ValueError('Unknown filter column.')
        if f['op']=='eq':
            if f['column'] in equalities and str(equalities[f['column']]).casefold()!=str(f['value']).casefold():
                raise ValueError('Comparison groups cannot be combined as mutually exclusive equality filters.')
            equalities[f['column']]=f['value']
        if not mentioned(f['value'],question):raise ValueError('A proposed filter excludes rows without a requested condition.')
        if f['op']=='eq' and not re.search(r'\b(for|only|where|with|in|within|equals|equal)\b',question,re.I):raise ValueError('An equality filter was not requested.')
        if f['op']=='ne' and not re.search(r'\b(exclude|excluding|except|not|without)\b',question,re.I):
            raise ValueError('An exclusion filter was not requested.')
        if f['op'] in ('gt','gte','lt','lte','contains') and not re.search(r'\b(above|below|over|under|greater|less|at least|at most|contains|containing)\b',question,re.I):
            raise ValueError('The filter operator is not established by the question.')
        if f['op'] in ('gt','gte','lt','lte','contains'):
            operators={'gt':r'above|over|greater than', 'gte':r'at least|greater than or equal to',
                'lt':r'below|under|less than', 'lte':r'at most|less than or equal to', 'contains':r'contains|containing'}
            pattern=r'\b(?:'+operators[f['op']]+r')\s+[\"\x27]?'+re.escape(str(f['value']))+r'(?!\w)'
            if not re.search(pattern,question,re.I):raise ValueError('The filter direction/value does not match the requested condition.')
    for comparison in spec.get('comparisons',[]):
        if set(comparison['baseline'])!=set(groups) or set(comparison['current'])!=set(groups):raise ValueError('Comparison selectors must use the requested grouping columns.')
        if comparison['baseline']==comparison['current']:raise ValueError('Choose distinct baseline and current groups.')
        if re.search(r'\bfrom\b.*\bto\b',question,re.I):
            before=question.lower().split('from',1)[1].split('to',1)[0]
            after=question.lower().split('from',1)[1].split('to',1)[1]
            if any(not mentioned(v,before) for v in comparison['baseline'].values()) or any(not mentioned(v,after) for v in comparison['current'].values()):raise ValueError('Baseline/current order does not match the question.')
        for side in ('baseline','current'):
            for column,value in comparison[side].items():
                if column not in headers or not mentioned(value,question):raise ValueError('The comparison period or group is not established by the question.')
                if column in equalities:raise ValueError('A filter must not eliminate one of the requested comparison groups.')
        if not re.search(r'\b(compare|comparison|change|increase|decrease|growth|difference|ratio)\b',question,re.I):raise ValueError('An extra comparison was not requested.')
        wants_points=bool(re.search(r'percentage[- ]point|percentage points',question,re.I))
        if wants_points != ('percentage_point_change' in comparison['metrics']):raise ValueError('Percentage points and relative percent change are different operations.')
        metrics=set()
        if wants_points:metrics.add('percentage_point_change')
        elif re.search(r'\bpercent(?:age)?\b',question,re.I):metrics.add('percent_change')
        if re.search(r'\bratio\b',question,re.I):metrics.add('ratio')
        if re.search(r'\b(?:absolute difference|absolute change|difference)\b',question,re.I):metrics.add('difference')
        if metrics and set(comparison['metrics'])!=metrics:raise ValueError('The comparison metric does not match the requested operation.')
    if spec.get('ranking') and not re.search(r'\b(rank|ranking|highest|lowest|most|least|more|less|top|bottom)\b',question,re.I):
        raise ValueError('An extra ranking was not requested.')
    return spec
