"""Versioned claim/evidence contracts. No lexical score is an entailment proof."""
import hashlib
import re
from .evidence import terms
from .research import questions

VERSION = 1
CITATION = re.compile(r'\[(SOURCE_[a-f0-9]{24})\]')


def normalized(text):
    text=re.sub(r'(?<!\w)[*_`]+|[*_`]+(?!\w)', '', text)
    text=re.sub(r'^\s*[#>]+\s+', '', text)
    return ' '.join(text.split()).strip(' .,:;').casefold()


def without_source_frame(text):
    """Remove generic attribution only; the remaining claim still needs support.

    Named sources, causal clauses, qualifications and arbitrary suffixes are
    never stripped. This does not grant support or redirect explicit citations.
    """
    value = re.sub(r'^According to the (?:(?:provided|supplied) )?(?:document|source)'
                   r'(?: excerpt| text)?,\s*', '', text, flags=re.I)
    quoted = re.fullmatch(r'(?:However, )?(?:it is (?:mentioned|stated)|the '
                          r'(?:excerpt|document|source) (?:mentions|states)) that '
                          r'["\u201c]([^"\u201d]+)["\u201d]\.?' , value, re.I)
    if quoted:
        value = quoted[1]
    negative = re.fullmatch(r'(No .+ (?:listed|recorded|provided|specified)) in the '
                            r'(?:(?:provided|supplied) )?(?:excerpt|text)\.?', value, re.I)
    return negative[1]+'.' if negative else value


def sentences(text):
    # Keep conditions and conjunctions attached. Never cut a sentence at a comma.
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+(?=[A-Z])|\n(?=\s*(?:#{1,6}\s|[-*+]\s|\d+[.)]\s))', text) if s.strip()]


def claims(draft):
    """Citations bind preceding prose up to the previous citation, never forward.

    A single trailing citation can cover several preceding sentences. Explicit
    citations on individual sentences cannot borrow another sentence's source.
    Plain line wrapping is not a claim boundary (it can separate a condition).
    """
    for paragraph in re.split(r'\n\s*\n', draft.strip()):
        cursor = 0
        groups = []
        for match in re.finditer(r'(?:\[SOURCE_[a-f0-9]{24}\]\s*)+', paragraph):
            groups.append((paragraph[cursor:match.start()], CITATION.findall(match[0])))
            cursor = match.end()
        if paragraph[cursor:].strip(' .,:;'):
            groups.append((paragraph[cursor:], []))
        for clean, ids in groups:
            for sentence in sentences(clean.strip()):
                body = re.sub(r'^\s*(?:[-*+]\s+|\d+[.)]\s+)', '', sentence).strip(' \t\r\n')
                if body:
                    yield {'text': ' '.join(body.split()), 'source_ids': list(dict.fromkeys(ids)), 'status': 'unavailable'}


def packet(question, sources, coverage=None):
    return {'version': VERSION, 'intent': {'original_request': question,
        'subquestions': questions(question), 'scope': sorted({s['file_id'] for s in sources}),
        'audience_and_format': 'Retain the original request'},
        'sources': [{'id': s['id'], 'file_id': s['file_id'],
            'fingerprint': s.get('fingerprint'), 'location': s.get('metadata', {}),
            'text_sha256': hashlib.sha256(s['text'].encode()).hexdigest()} for s in sources],
        'coverage': coverage, 'prior_answer_is_evidence': False}


def authors(source):
    """Only explicit author fields or a title followed immediately by a byline."""
    lines = [' '.join(line.split()) for line in source['text'].splitlines() if line.strip()]
    found = []
    for index, line in enumerate(lines):
        match = re.fullmatch(r'Authors?\s*:\s*(.{3,180})', line, re.I)
        if match:
            found.append((match[1].strip(), None))
        elif index and re.fullmatch(r'by\s+.{3,180}', line):
            title = lines[index-1]
            # A byline is separate from "Published by" or a narrative sentence.
            if len(title) <= 160 and not re.search(r'[.!?]$', title):
                found.append((line[3:].strip(), title))
    return found


def direct_fact(question, sources, requested_files=None):
    """Return a direct author answer only for one file and one established value."""
    if requested_files is not None and set(requested_files)!={s['file_id'] for s in sources.values()}:
        return None
    if (re.search(r'\b(who|authors?|written by)\b',question,re.I) and re.search(r'\b(date|when)\b',question,re.I)):
        return None
    if question.count('?')>1 or re.search(r'\b(?:and|then)\s+(?:what|who|when|where|how|which|explain|describe|list)\b',question,re.I):
        return None
    if len({s['file_id'] for s in sources.values()})==1 and not re.search(r';|\b(also|why|explain)\b',question,re.I) and re.search(r'\b(date|when)\b',question,re.I):
        dated=[]
        for sid,source in sources.items():
            for line in source['text'].splitlines():
                line=' '.join(line.split())
                match=re.fullmatch(r'\s*(\d{4}-\d{2}-\d{2})\s*:\s*([A-Za-z][A-Za-z -]{2,60})\s*',line)
                if match and set(terms(match[2]))<=set(terms(question.replace('-',' '))):
                    dated.append((match[1],match[2],sid))
        if dated and len({(d[0],d[1].casefold()) for d in dated})==1:
            date,label,sid=dated[0]
            return {'text':label+': '+date+'.','source_ids':[sid],'status':'supported','method':'explicit_labeled_date'}
    if not re.search(r'\b(who (?:wrote|authored)|authors?\b|written by)\b', question, re.I):
        return None
    if ';' in question or re.search(r'\b(also|why|explain|summari[sz]e)\b',question,re.I):
        return None
    if len({s['file_id'] for s in sources.values()}) != 1:
        return None
    candidates = []
    for sid, source in sources.items():
        for names, title in authors(source):
            if title and len(set(terms(title)) & set(terms(question))) < min(2, len(set(terms(title)))):
                continue
            candidates.append((names, sid))
    if not candidates or len({normalized(c[0]) for c in candidates}) != 1:
        return None
    names, sid = candidates[0]
    return {'text': 'The authors are '+names+'.', 'source_ids': [sid],
            'status': 'supported', 'method': 'explicit_authorship'}


def relation_supported(body, source, question):
    """Small auditable equivalences, preserving the subject and complete value."""
    fact = direct_fact(question, {source['id']: source})
    if fact:
        if normalized(body)==normalized(fact['text']):
            return True
        for names, title in authors(source):
            variants = [names, 'The authors are '+names, 'Written by '+names,
                        names+' wrote the book', 'The book was written by '+names]
            if title:
                variants += [title+' was written by '+names, names+' wrote '+title]
            if normalized(body) in {normalized(v) for v in variants}:
                return True
    # Explicit simple copular field equivalence; no dropped conditions/negation.
    match = re.fullmatch(r'(?:The )?([A-Za-z][A-Za-z -]{1,45}) (?:is|are) ([^\n.!?]+)[.!]?', body)
    if match:
        field, value = match.groups()
        return any(normalized(line) == normalized(field+': '+value)
                   for line in source['text'].splitlines())
    return False


def supported_by(body, sources, question):
    for sid, source in sources.items():
        text=source['text']
        # PDF line wraps do not create independently assertable sentences.
        source_parts=re.split(r'(?<=[.!?])\s+(?=[A-Z])', ' '.join(text.split()))
        source_parts += [line for line in text.splitlines() if re.fullmatch(r'[A-Za-z][A-Za-z /_-]{1,45}:\s*[^:]+',line)]
        def critical(text):
            return re.findall(r'\b\w*[_-]\w[\w_-]*\b|\b\d+(?:\.\d+)?\b|(?i:revision)\s+\S+',text)
        if any(normalized(body) == normalized(s) and critical(body)==critical(s) for s in source_parts):
            return sid, 'source_exact'
        if relation_supported(body, source, question):
            return sid, 'explicit_relationship'
        relation = simple_relation(body)
        if relation and any(relation == simple_relation(s) for s in source_parts):
            return sid, 'grammatical_equivalence'
    return None


def simple_relation(text):
    """A small reversible grammar, not a general semantic similarity score.

    Compare subject, verb and object in order. No synonym substitution, omitted
    qualifiers, compound predicates, quantities, or generic bag-of-words match.
    """
    value = normalized(text)
    if re.search(r'\b(not|never|only|unless|if|except|without|after|before|because|and|or|may|must|can)\b|[0-9,:;]', value):
        return None
    noun = r'(?:the |a |an )?[a-z]+(?: [a-z]+){0,2}'
    for active, passive in (('moves','moved'), ('contains','contained'), ('controls','controlled'), ('requires','required')):
        match = re.fullmatch(rf'({noun}) {active} ({noun})', value)
        if match: return (match[1], active, match[2])
        match = re.fullmatch(rf'({noun}) (?:is|are) {passive} by ({noun})', value)
        if match: return (match[2], active, match[1])
    return None


def claim_status(body,sources,question):
    """Deterministic decisions only where the relationship is explicit."""
    match=supported_by(body,sources,question)
    field=re.fullmatch(r'(?:The )?([A-Za-z][A-Za-z /_-]{1,45})(?: is | are |:\s*)([^\n.!?]+)[.!]?',body)
    if field:
        observed=[]
        for source in sources.values():
            for line in source['text'].splitlines():
                pair=line.split(':',1)
                if len(pair)==2 and normalized(pair[0])==normalized(field[1]):observed.append(normalized(pair[1]))
        if len(set(observed))>1:return 'conflicting'
        if observed and normalized(field[2]) not in observed:return 'contradicted'
    if match:return 'supported'
    # Opposite explicit polarity is contradiction; other mismatches remain
    # unavailable rather than pretending a lexical test establishes meaning.
    positive=re.sub(r'\b(?:not|never)\s+', '', body, flags=re.I)
    if positive!=body and supported_by(positive,sources,question):return 'contradicted'
    return 'unavailable'


def named_answer_supported(body, source, question):
    if not re.match(r'\s*(?:what|which|who)\b',question,re.I):return False
    for sentence in re.split(r'(?<=[.!?])\s+', ' '.join(source['text'].split())):
        match=re.fullmatch(r'(?:The )?([A-Za-z][A-Za-z -]{1,60}) is ([^.!?]+)[.!]?',sentence)
        if match and normalized(match[2])==normalized(body) and set(terms(match[1])) & set(terms(question)):
            if not re.search(r'\b(not|never|only|unless|if|except)\b',sentence,re.I):return True
    return False


def entity_ids(text):
    """Query relevance only; never normalize identifiers for factual approval."""
    return {value.casefold() for value in re.findall(
        r'\b[A-Za-z][A-Za-z0-9]*(?:[-_][A-Za-z0-9]+)+\b|\b[A-Za-z]+\d+\b', text)
        if any(char.isdigit() for char in value)}


def unrelated_identifier(question, statement):
    # A procedure/summary may require other equipment's safety conditions.
    # This exclusion is for narrow entity questions, not broad synthesis.
    if not re.match(r'\s*(?:who|what|which|where|when)\b', question, re.I) or re.search(
            r'\b(summarize|summarise|summary|explain|teach|compare|contrast|procedure)\b', question, re.I):
        return False
    requested, mentioned = entity_ids(question), entity_ids(statement)
    return bool(requested and mentioned and not requested & mentioned)


def unavailable_statement(text):
    """A draft's refusal requests a narrower fallback, never proves absence."""
    return bool(re.search(
        r"\bI (?:do not|don't|cannot|can't|could not|couldn't) (?:know|find|determine|verify|answer)\b"
        r"|\b(?:not|never) (?:explicitly |directly )?(?:specified|provided|mentioned|listed|available|stated)\b"
        r"|\bdoes not (?:specify|provide|mention|list|state|contain)\b"
        r"|\bno\b[^.!?\n]{0,100}\b(?:information|evidence|exists?)\b", text, re.I))


def explicit_question_subject(question, statement):
    """Exact requested subject; unrelated topic overlap cannot repair a refusal.

    A scoped 'what about X' follow-up may recover a complete requirement about X.
    The returned sentence is unchanged, including all conditions and negation.
    """
    match = re.fullmatch(r'\s*What (?:is|are) (?:the )?([^?;\n]+)\??\s*', question, re.I)
    followup = False
    if not match:
        match = re.fullmatch(r'\s*(?:What|How) about (?:the )?([A-Za-z][A-Za-z -]{1,60})[?.]?\s*', question, re.I)
        followup = bool(match)
    if not match:
        return False
    subject = normalized(match[1])
    predicates = r'is|are|requires?|do not require|does not require' if followup else r'is|are'
    relation = re.match(r'^(?:The )?(.+?) (?:'+predicates+r') ', statement, re.I)
    return bool(relation and normalized(relation[1]) == subject)


def source_synthesis(question,sources,manifest=None,maximum=10,require_relationship=False):
    """Select complete source sentences, preserving conditions; no new assertions.

    This is explicitly an extractive recovery when model synthesis fails, not a
    semantic approval of its paraphrases. Output sentences retain exact provenance.
    """
    wanted=set(terms(question));candidates=[]
    for sid,source in sources.items():
        text=' '.join(source['text'].split())
        for sentence in re.split(r'(?<=[.!?])\s+(?=[A-Z])',text):
            if not 12<=len(sentence)<=800 or not sentence[0].isupper() or not re.search(r'[.!?]$',sentence):continue
            if unrelated_identifier(question,sentence):continue
            if require_relationship and not explicit_question_subject(question,sentence):continue
            # Complete authoritative sentences can use any verb or imperative.
            # A verb whitelist silently loses scientific processes and safety
            # instructions; sentence extraction must not depend on that list.
            overlap=wanted & set(terms(sentence))
            if overlap or manifest:candidates.append({'text':sentence,'source_ids':[sid],'status':'supported','method':'extractive_recovery','overlap':overlap})
    # Once this narrow follow-up names an exact available subject, other
    # sentences sharing only a generic word (e.g. "clauses") are not useful fill.
    if re.match(r'\s*(?:What|How) about\b', question, re.I):
        exact_subject = [c for c in candidates if explicit_question_subject(question, c['text'])]
        if exact_subject:
            candidates = exact_subject
    chosen=[];seen=set();covered=set();used=0
    # For conceptual comparisons, reserve the actual definitions of requested
    # subjects before a generic paragraph mentioning all their names. This is
    # selection of complete source sentences, never synonym-based entailment.
    def topic_terms(text):
        return {t.rstrip('s') for t in terms(text)}
    requested=topic_terms(question)
    definitions=[]
    if re.search(r'\b(contrast|compare|explain|difference)\b',question,re.I):
        subjects=set()
        for c in candidates:
            match=re.match(r'(?:A |An |The )?([A-Za-z][A-Za-z -]{2,60}?) (?:is|are|means|provides|provide|seeks|seek|lie|lies)\b',c['text'])
            if not match:continue
            subject=topic_terms(match[1])
            if subject and subject<=requested and frozenset(subject) not in subjects:
                definitions.append(c);subjects.add(frozenset(subject))
        if len(definitions)>1:
            for c in definitions[:maximum]:
                if used+len(c['text'])>3500:break
                chosen.append(c);seen.add(normalized(c['text']));covered|=c['overlap'];used+=len(c['text'])
    required=(manifest or {}).get('required_sections',[])
    # Reserve one substantive sentence per required section before relevance fill.
    pools=[[c for c in candidates if c['source_ids'][0] in section['source_ids']] for section in required]
    if not pools:pools=[candidates]
    for pool in pools:
        for c in sorted(pool,key=lambda c:-len(c['overlap'])):
            key=normalized(c['text'])
            if key in seen:continue
            if used+len(c['text'])>3500 or len(chosen)>=maximum:break
            chosen.append(c);seen.add(key);covered|=c['overlap'];used+=len(c['text']);break
    while len(chosen)<maximum:
        remaining=[c for c in candidates if normalized(c['text']) not in seen and used+len(c['text'])<=3500]
        if not remaining:break
        best=max(remaining,key=lambda c:(len(c['overlap']-covered)*3+len(c['overlap']),-len(c['text'])))
        if not best['overlap'] and not required:break
        chosen.append(best);seen.add(normalized(best['text']));covered|=best['overlap'];used+=len(best['text'])
        if len(chosen)>=3 and not (wanted-covered) and not required:break
    return [{k:v for k,v in c.items() if k!='overlap'} for c in chosen]
