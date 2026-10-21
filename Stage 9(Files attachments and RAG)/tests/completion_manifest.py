"""Immutable final candidate manifest; reads but never opens the live application."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import sqlite3
import sys
import time
import urllib.request
from run_regression import hashes,STAGE


def manifest():
    db=STAGE.parent/'data/stage9/chat.db'
    before=hashlib.sha256(db.read_bytes()).hexdigest()
    connection=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)
    try:
        connection.execute('PRAGMA query_only=ON')
        state=connection.execute('SELECT * FROM vector_control').fetchall()
        count=connection.execute('SELECT COUNT(*) FROM files').fetchone()[0]
    finally:connection.close()
    after=hashlib.sha256(db.read_bytes()).hexdigest()
    if before!=after:raise ValueError('Live database changed during read-only inspection')
    models=json.load(urllib.request.urlopen('http://localhost:11434/api/tags',timeout=10))['models']
    return {'version':1,'created_at':time.time(),'source_hashes':hashes(),
        'specification_sha256':hashlib.sha256((STAGE/'Stage_9_Revised_Completion_and_Human_Acceptance_Plan.md').read_bytes()).hexdigest(),
        'database_sha256':after,'storage_state':state,'live_files':count,
        'python':sys.version,'platform':platform.platform(),
        'models':[{k:m[k] for k in ('name','digest')} for m in models if m['name'] in ('llama3.2:3b','embeddinggemma:latest')],
        'settings':{k:os.getenv(k) for k in ('CHAT_MODEL','EMBED_MODEL','RAG_CLAIM_REVIEW','MODEL_CONTEXT_TOKENS','TEXT_MODEL_CONCURRENCY')},
        'effective_frozen_settings':{
            'answering_model':os.getenv('CHAT_MODEL','llama3.2:3b'),
            'embedding_model':os.getenv('EMBED_MODEL','embeddinggemma:latest'),
            'claim_review':os.getenv('RAG_CLAIM_REVIEW','off'),
            'context_tokens':int(os.getenv('MODEL_CONTEXT_TOKENS','16384')),
            'text_model_concurrency':int(os.getenv('TEXT_MODEL_CONCURRENCY','1')),
            'retrieval_rounds':2,'planner_decisions':4,'tool_executions':8,'answer_repairs':1},
        'dependencies':{d.metadata['Name']:d.version for d in importlib.metadata.distributions()},
        'human_acceptance':{'general':'Pending','real_pid':'Pending','release_owner':'Pending'}}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    report=manifest();args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open('x',encoding='utf8') as stream:json.dump(report,stream,indent=2)
    print('Manifest captured',len(report['source_hashes']),'files; live database unchanged.')
