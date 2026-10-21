"""Create a clearly synthetic handoff demo and a 120-item curation workbook.

Never qualifies a holdout, enrolls a human, scores an answer, or signs approval.
"""
import argparse
import json
from pathlib import Path
import sys

STAGE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(STAGE))
from review.protocol import CATEGORIES
from review.security import canonical,digest,write_new


def workbook():
    cases=[]
    for n in range(1,11):
        subject=f'Pump P-{100+n}'
        source=f'# Inspection\nInspect {subject} for debris.\n# Operation\nStop {subject} if pressure exceeds {80+n} kPa.\n# Shutdown\nTurn {subject} off before opening its casing.\nAuthors: Author Example {n}\n'
        prompts={
            'direct_fact':f'Who is explicitly listed as the author of procedure {n}?',
            'paraphrase':f'When must {subject} be stopped? Explain in one sentence.',
            'multi_document':f'Compare the stopping conditions of procedures {n} and {n%10+1}, citing both.',
            'summary':f'Summarize every section of procedure {n} in order, preserving its safety conditions.',
            'conceptual':f'Does procedure {n} establish why the pressure limit was chosen? Distinguish instructions from unsupported reasons.',
            'teaching':f'Teach procedure {n} to a new operator. Include one practice question per section and an answer key.',
            'table':f'For table {n}, calculate the relative percentage change in Sales from March to April; show the baseline, current value, formula and row evidence.',
            'conflicts':f'Procedure {n} and its alternate both name {subject} but specify different pressure limits. Which limit is established? Explain the unresolved conflict.',
            'unanswerable':f'What is the manufacturer and physical height of {subject}?',
            'pid':f'In independently supplied sheet {n}, count the specified valve class within the frozen region. Separate estimated results from exhaustive, reconciled human scope attestations.',
            'followup':f'After the procedure {n} summary on this branch: repeat its shutdown condition with the underlying citation, without using the prior assistant answer as evidence.',
            'multi_section':f'Explain both Inspection and Shutdown in procedure {n}; cite each and preserve the casing condition.'}
        for category in CATEGORIES:
            table=f'Month,Sales\nMarch,{80*n}\nApril,{60*n}\n'
            evidence=[source]
            if category=='table':evidence=[table]
            if category=='conflicts':evidence.append(source.replace(f'{80+n} kPa',f'{100+n} kPa'))
            if category=='multi_document':evidence.append(f'Procedure {n%10+1}: stop Pump P-{100+n%10+1} if pressure exceeds {80+n%10+1} kPa.')
            if category=='pid':evidence=[]
            cases.append({'id':f'{category}_{n:02d}','category':category,'question':prompts[category],
                'development_sources':evidence,'source_hashes':[digest(s.encode()) for s in evidence],
                'expected_evidence':{'status':'independent curation required','development_reference':evidence,
                    'limitations':'No source supports manufacturer, geometry-derived height, or a causal reason for the pressure limit.'},
                'candidate_answer':None,'trace':None,'human_scores':None,'eligible_holdout':False})
    return {'version':1,'status':'Development material; Not Qualified as independent holdout',
        'authorship':'Implementation-authored synthetic curation workbook',
        'independent_curation_approval':None,'target':120,'counts':{c:10 for c in CATEGORIES},'cases':cases,
        'handoff':'Independent curators must replace/approve questions and expected evidence, supply real drawings, enroll eligible reviewers and freeze a new unseen evaluation before candidate exposure.'}


def demo(output):
    # Reuse security fixture machinery. Synthetic identity strings are not humans.
    from check_review_security import OfflineReviewSecurity
    fixture=OfflineReviewSecurity('test_encrypted_signed_roundtrip_and_no_private_key_in_package')
    fixture.setUp()
    try:
        _,envelope,payload=fixture.assignment()
        write_new(output/'synthetic-assignment.enc.json',envelope)
        write_new(output/'synthetic-reviewer-local.json',payload)
        write_new(output/'synthetic-owner-public.json',fixture.owner)
        write_new(output/'synthetic-reviewer-public.json',fixture.reviewers['synthetic_a'][0])
        write_new(output/'synthetic-status.json',fixture.store.status(fixture.ev['id']))
        # No private keys, submissions, scores, attestations or approvals exported.
    finally:fixture.doCleanups()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workbook',type=Path)
    parser.add_argument('--demo',type=Path)
    args=parser.parse_args()
    if args.workbook:write_new(args.workbook,workbook())
    if args.demo:demo(args.demo)
