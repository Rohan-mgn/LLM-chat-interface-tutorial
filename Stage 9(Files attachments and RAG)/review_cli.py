"""Owner/reviewer offline commands. No network and no production chat database."""
import argparse
import getpass
import json
import sys
from pathlib import Path
from review.security import read,write_new,keys,unlock,assets_valid,seal,open_envelope,canonical,digest,b64,identifier,evidence_file
from review.store import Store
from review.protocol import PROTOCOL


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['keygen','init','enroll','freeze','assign','export','open','submit','sign-withdrawal','import-withdrawal','import','revoke-reviewer','revoke-assignment','invalidate','freeze-truth','measure','status','audit','approve'])
    parser.add_argument('--public',type=Path,required=True,help='This operator\'s public key registration')
    parser.add_argument('--key',type=Path,help='Encrypted private-key file, never packaged')
    parser.add_argument('--store',type=Path,help='Owner-only evaluation.sqlite3; never chat.db')
    parser.add_argument('--input',type=Path)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--id')
    parser.add_argument('--peer',type=Path,help='Out-of-band verified peer public key')
    parser.add_argument('--evidence-root',type=Path)
    args=parser.parse_args()
    if args.command=='keygen':
        if not args.key:parser.error('--key is required')
        password=getpass.getpass('New private-key passphrase (12+ characters): ').encode()
        if password!=getpass.getpass('Repeat passphrase: ').encode():raise ValueError('Passphrases differ')
        public,private=keys(password);write_new(args.key,private);write_new(args.public,public)
        print('Keypair created. Verify the public fingerprint out of band:',public['fingerprint']);return
    public=read(args.public)
    private=None
    if args.command not in ('status','audit'):
        if not args.key:parser.error('--key is required')
        private=unlock(read(args.key),getpass.getpass('Private-key passphrase: ').encode())
    if args.command=='open':
        payload=open_envelope(read(args.input),private['encrypt'],public,read(args.peer))
        if payload.get('kind')!='assignment':raise ValueError('Not a reviewer assignment')
        assets_valid(payload['assets'])
        write_new(args.output,payload)
        print('Decrypted reviewer-local data written explicitly. Open reviewer.html and select this file; protect and delete local plaintext under your custody policy.');return
    if args.command=='sign-withdrawal':
        payload=read(args.input)
        if payload.get('kind')!='withdrawal':raise ValueError('Not a withdrawal record')
        write_new(args.output,seal(payload,private['sign'],public,read(args.peer)))
        print('Withdrawal signed and encrypted; original submission is preserved.');return
    if args.command=='submit':
        payload=read(args.input)
        if payload.get('kind')!='submission' or payload.get('human_attestation') is not True:raise ValueError('Complete and attest the offline review first')
        if payload['binding']['reviewer_fingerprint']!=public['fingerprint']:raise ValueError('Wrong assigned reviewer')
        write_new(args.output,seal(payload,private['sign'],public,read(args.peer)));print('Signed and encrypted submission created.');return
    if not args.store:parser.error('--store is required for owner commands')
    store=Store(args.store,public,private['sign'] if private else None)
    data=read(args.input) if args.input else None
    if args.command=='init':print('Separate evaluation ledger initialized. Human acceptance: Pending.');return
    if args.command=='enroll':result=store.enroll(data)
    elif args.command=='freeze':result=store.freeze(data)
    elif args.command=='assign':result=store.assign(data)
    elif args.command=='export':
        if not args.evidence_root:parser.error('--evidence-root is required')
        root=args.evidence_root.resolve(strict=True);assets=[]
        for item in data['assets']:
            identifier(item['id']);path=evidence_file(root,item['path'])
            raw=path.read_bytes();assets.append({'id':item['id'],'media_type':item['media_type'],'sha256':digest(raw),'data':b64(raw)})
        envelope=store.package(args.id,data['materials'],assets);write_new(args.output,envelope);result='Encrypted package created; transfer only through an approved confidential channel.'
    elif args.command=='import':result=store.import_review(args.id,data,private['encrypt'])
    elif args.command=='import-withdrawal':result=store.withdraw(args.id,data,private['encrypt'])
    elif args.command in ('revoke-reviewer','revoke-assignment','invalidate'):
        kind={'revoke-reviewer':'revoked_reviewer','revoke-assignment':'revoked_assignment','invalidate':'invalidated_evaluation'}[args.command]
        if not data or set(data)!={'reason'} or not data['reason'].strip():raise ValueError('Explicit reason required')
        result=store.append(kind,args.id,data)
    elif args.command=='freeze-truth':result=store.freeze_truth(args.id)
    elif args.command=='measure':result=store.measure(args.id,data)
    elif args.command=='approve':
        statement=input('Release owner: enter your explicit approval statement (blank cancels): ')
        result=store.approve(args.id,statement)
    elif args.command=='status':result=store.status(args.id)
    elif args.command=='audit':
        result={'version':1,'owner_public':public,'events':store.events(),'protocol':PROTOCOL,
                'limitation':'Signed/hash-linked, tamper-evident records; preserve protected independent receipts/backups.'}
        if args.output:write_new(args.output,result);print('Audit receipt exported.');return
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    try:main()
    except Exception as error:
        print(type(error).__name__+': '+str(error),file=sys.stderr);raise SystemExit(1)
