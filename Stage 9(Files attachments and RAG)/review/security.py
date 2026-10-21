"""Signed, recipient-encrypted data envelopes; no archives or executable imports."""
import base64
import hashlib
import json
import math
import os
import re
from pathlib import Path
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, x25519
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

MAX_BYTES=64*1024*1024
MAX_FILES=64
VERSION='stage9-review-envelope-v1'


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode('utf8')


def digest(value):return hashlib.sha256(value).hexdigest()
def b64(value):return base64.b64encode(value).decode('ascii')
def unb64(value):
    if not isinstance(value,str) or len(value)>MAX_BYTES*2:raise ValueError('Invalid encoded data')
    return base64.b64decode(value,validate=True)


def identifier(value):
    if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}',value):raise ValueError('Invalid identifier')
    return value


def parse(data):
    if not isinstance(data,bytes) or len(data)>MAX_BYTES:raise ValueError('Review input exceeds 64 MiB')
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:raise ValueError('Duplicate JSON key')
            result[key]=value
        return result
    def invalid(_):raise ValueError('Nonfinite JSON value')
    value=json.loads(data,object_pairs_hook=pairs,parse_constant=invalid)
    def depth(node,n=0):
        if n>24:raise ValueError('Review nesting exceeds limit')
        if isinstance(node,float) and not math.isfinite(node):raise ValueError('Nonfinite JSON value')
        if isinstance(node,dict):
            if len(node)>10000:raise ValueError('Too many object fields')
            for v in node.values():depth(v,n+1)
        elif isinstance(node,list):
            if len(node)>10000:raise ValueError('Too many items')
            for v in node:depth(v,n+1)
    depth(value)
    return value


def read(path):
    path=Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size>MAX_BYTES:raise ValueError('Invalid review input file')
    return parse(path.read_bytes())


def evidence_file(root,relative):
    """Resolve only regular files beneath the approved root, without link hops."""
    root=Path(root).resolve(strict=True);relative=Path(relative)
    if relative.is_absolute() or relative.drive or '..' in relative.parts:raise ValueError('Unsafe evidence path')
    path=root
    for part in relative.parts:
        path=path/part
        if path.is_symlink() or (hasattr(path,'is_junction') and path.is_junction()):raise ValueError('Evidence links are prohibited')
    path=path.resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file() or path.stat().st_size>16*1024*1024:raise ValueError('Evidence path escapes approved root or exceeds limits')
    return path


def write_new(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as output:output.write(canonical(value))


def keys(password):
    if not isinstance(password,bytes) or len(password)<12:raise ValueError('Use a private-key passphrase of at least 12 bytes')
    sign=ed25519.Ed25519PrivateKey.generate();encrypt=x25519.X25519PrivateKey.generate()
    public={'sign':b64(sign.public_key().public_bytes_raw()),'encrypt':b64(encrypt.public_key().public_bytes_raw())}
    public['fingerprint']=digest(canonical(public))
    private={kind:b64(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,
            serialization.BestAvailableEncryption(password))) for kind,key in [('sign',sign),('encrypt',encrypt)]}
    return public,private


def unlock(private,password):
    return {kind:serialization.load_pem_private_key(unb64(private[kind]),password=password) for kind in ('sign','encrypt')}


def validate_public(public):
    if set(public)!={'sign','encrypt','fingerprint'}:raise ValueError('Invalid public key registration')
    if public['fingerprint']!=digest(canonical({k:public[k] for k in ('sign','encrypt')})):raise ValueError('Public key fingerprint mismatch')
    ed25519.Ed25519PublicKey.from_public_bytes(unb64(public['sign']))
    x25519.X25519PublicKey.from_public_bytes(unb64(public['encrypt']))


def sign(value,key):return b64(key.sign(canonical(value)))
def verify(value,signature,public):
    validate_public(public)
    ed25519.Ed25519PublicKey.from_public_bytes(unb64(public['sign'])).verify(unb64(signature),canonical(value))


def seal(payload,sender_key,sender_public,recipient_public):
    validate_public(sender_public);validate_public(recipient_public)
    raw=canonical(payload)
    if len(raw)>MAX_BYTES//2:raise ValueError('Package plaintext exceeds 32 MiB')
    ephemeral=x25519.X25519PrivateKey.generate();nonce=os.urandom(12)
    header={'version':VERSION,'sender':sender_public['fingerprint'],'recipient':recipient_public['fingerprint'],
        'ephemeral':b64(ephemeral.public_key().public_bytes_raw()),'nonce':b64(nonce)}
    shared=ephemeral.exchange(x25519.X25519PublicKey.from_public_bytes(unb64(recipient_public['encrypt'])))
    key=HKDF(algorithm=hashes.SHA256(),length=32,salt=nonce,info=VERSION.encode()).derive(shared)
    envelope={**header,'ciphertext':b64(AESGCM(key).encrypt(nonce,raw,canonical(header)))}
    return {**envelope,'signature':sign(envelope,sender_key)}


def open_envelope(envelope,recipient_key,recipient_public,sender_public):
    expected={'version','sender','recipient','ephemeral','nonce','ciphertext','signature'}
    if not isinstance(envelope,dict) or set(envelope)!=expected:raise ValueError('Only the signed data envelope format is supported; archives are prohibited')
    if envelope['version']!=VERSION or envelope['sender']!=sender_public['fingerprint'] or envelope['recipient']!=recipient_public['fingerprint']:raise ValueError('Wrong envelope identity/version')
    signed={k:v for k,v in envelope.items() if k!='signature'}
    verify(signed,envelope['signature'],sender_public)
    header={k:v for k,v in signed.items() if k!='ciphertext'};nonce=unb64(header['nonce'])
    shared=recipient_key.exchange(x25519.X25519PublicKey.from_public_bytes(unb64(header['ephemeral'])))
    key=HKDF(algorithm=hashes.SHA256(),length=32,salt=nonce,info=VERSION.encode()).derive(shared)
    ciphertext=unb64(envelope['ciphertext'])
    if len(ciphertext)>MAX_BYTES//2+16:raise ValueError('Package plaintext exceeds 32 MiB')
    return parse(AESGCM(key).decrypt(nonce,ciphertext,canonical(header)))


def assets_valid(assets):
    if not isinstance(assets,list) or len(assets)>MAX_FILES:raise ValueError('Too many evidence files')
    seen=set();total=0
    for asset in assets:
        if set(asset)!={'id','media_type','sha256','data'}:raise ValueError('Invalid evidence asset')
        identifier(asset['id'])
        if asset['id'] in seen:raise ValueError('Duplicate evidence asset')
        seen.add(asset['id']);raw=unb64(asset['data']);total+=len(raw)
        if len(raw)>16*1024*1024 or total>24*1024*1024:raise ValueError('Evidence byte limit exceeded')
        if digest(raw)!=asset['sha256']:raise ValueError('Evidence hash mismatch')
        media=asset['media_type']
        if media not in ('application/pdf','image/png','text/plain','text/csv'):raise ValueError('Executable/unsupported evidence type')
        if media=='application/pdf' and not raw.startswith(b'%PDF-'):raise ValueError('Invalid PDF signature')
        if media=='image/png' and not raw.startswith(b'\x89PNG\r\n\x1a\n'):raise ValueError('Invalid PNG signature')
    return seen
