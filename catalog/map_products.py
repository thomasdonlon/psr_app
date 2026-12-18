"""Load existing compiled plots only when their declared input fingerprints match."""
from hashlib import sha256
import json
from pathlib import Path
import re

FORMATS = {'.png':('image/png', b'\x89PNG\r\n\x1a\n'),
           '.jpg':('image/jpeg', b'\xff\xd8\xff'), '.jpeg':('image/jpeg', b'\xff\xd8\xff'),
           '.pdf':('application/pdf', b'%PDF-')}


def load_products(manifest_path, timing_sha256, acceleration_sha256):
    if not manifest_path:
        return {}
    path = Path(manifest_path).resolve()
    raw = path.read_bytes()
    manifest = json.loads(raw)
    expected = {'timing_inventory_sha256':timing_sha256,
                'acceleration_dataset_sha256':acceleration_sha256}
    if manifest['inputs'] != expected:
        raise ValueError('compiled map inputs do not match the configured timing and acceleration datasets')
    products = {}
    for product in manifest['products']:
        identifier = product['id']
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', identifier) or identifier in products:
            raise ValueError('compiled map IDs must be unique safe identifiers')
        if not product.get('title') or not product.get('caption') or not isinstance(product.get('provenance'), dict) or not product['provenance']:
            raise ValueError('compiled maps require a title, caption and recorded provenance')
        filename = product['file']
        target = path.parent / filename
        if Path(filename).name != filename or not target.resolve().is_relative_to(path.parent):
            raise ValueError('compiled map file must stay within its manifest directory')
        suffix = target.suffix.lower()
        if suffix not in FORMATS:
            raise ValueError('compiled plot format must be PNG, JPEG or PDF')
        data = target.read_bytes()
        if sha256(data).hexdigest() != product['sha256']:
            raise ValueError('compiled map checksum mismatch')
        mimetype, signature = FORMATS[suffix]
        if not data.startswith(signature):
            raise ValueError('compiled map file signature does not match its format')
        products[identifier] = {'record':product, 'data':data, 'mimetype':mimetype,
                                'preview':mimetype.startswith('image/'),
                                'manifest_sha256':sha256(raw).hexdigest(), 'inputs':expected}
    return products
