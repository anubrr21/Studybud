import base64
import hashlib
import hmac
import os
import time
import uuid
from urllib.parse import quote, urlencode

import requests
from django.core.files.base import ContentFile
from django.core.files.storage import Storage


class BlobStorage(Storage):
    def get_available_name(self, name, max_length=None):
        folder, _, file = name.replace('\\', '/').rpartition('/')
        start = f'{folder}/{uuid.uuid4().hex}-' if folder else f'{uuid.uuid4().hex}-'
        return start + file[-max(1, (max_length or 100) - len(start)):]

    def _save(self, name, content):
        from vercel.blob import sync as blob
        content.seek(0)
        blob.put_blob(name, content.read(), access='private',
                      content_type=getattr(content, 'content_type', None) or 'application/octet-stream')
        return name

    def _open(self, name, mode='rb'):
        from vercel import blob as errors
        from vercel.blob import sync as blob
        try:
            return ContentFile(blob.get_blob(name, access='private').body, name=name)
        except errors.BlobNotFoundError as e:
            raise FileNotFoundError(name) from e

    def delete(self, name):
        from vercel.blob import sync as blob
        blob.delete_blob(name)

    def exists(self, name):
        try:
            self._open(name)
            return True
        except FileNotFoundError:
            return False

    def url(self, name):
        raise NotImplementedError('Private files have no public address. Use link().')

    API = 'https://vercel.com/api/blob'
    LINK_LIFE = 3600
    _reading = None

    @property
    def _store(self):
        return os.environ['BLOB_READ_WRITE_TOKEN'].split('_')[3]

    def _permit(self, operation, life, **limits):
        r = requests.post(f'{self.API}/signed-token', timeout=15, headers={
            'authorization': f"Bearer {os.environ['BLOB_READ_WRITE_TOKEN']}", 'x-api-version': '13',
            'x-vercel-blob-store-id': self._store,
        }, json={'operations': [operation], 'validUntil': int((time.time() + life) * 1000), **limits})
        r.raise_for_status()
        return r.json()

    def _signed(self, permit, operation, name, **params):
        lines = sorted([f'operation={operation}', f'pathname={name}', *(f'{k}={v}' for k, v in params.items())], key=str.encode)
        mark = hmac.new(permit['clientSigningToken'].encode(), '\n'.join(lines).encode(), hashlib.sha256).digest()
        return urlencode({**params, 'vercel-blob-delegation': permit['delegationToken'],
                          'vercel-blob-signature': base64.urlsafe_b64encode(mark).decode().rstrip('=')})

    def link(self, name, download=False):
        now = time.time()
        if not BlobStorage._reading or BlobStorage._reading['validUntil'] / 1000 < now + 2 * self.LINK_LIFE:
            BlobStorage._reading = self._permit('get', 12 * 3600, pathname='*')
        until = {'vercel-blob-valid-until': int((now + self.LINK_LIFE) * 1000)}
        return (f'https://{self._store.lower()}.private.blob.vercel-storage.com/{quote(name)}'
                f"?{self._signed(self._reading, 'get', name, **until)}{'&download=1' if download else ''}")

    def upload_link(self, name, size, content_type):
        permit = self._permit('put', self.LINK_LIFE, pathname=name, maximumSizeInBytes=size, allowedContentTypes=[content_type])
        return {'url': f"{self.API}/?{urlencode({'pathname': name})}&{self._signed(permit, 'put', name)}",
                'headers': {'x-api-version': '13', 'x-vercel-blob-store-id': self._store,
                            'x-vercel-blob-access': 'private', 'x-content-type': content_type}}

    def size(self, name):
        from vercel import blob as errors
        from vercel.blob import sync as blob
        try:
            return blob.head_blob(name).size
        except errors.BlobNotFoundError as e:
            raise FileNotFoundError(name) from e
