import os
import uuid
import mimetypes
import requests

from urllib.parse import quote
from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.conf import settings


class VercelMediaStorage(Storage):

    def url(self, name):
        return settings.MEDIA_URL.rstrip('/') + '/' + quote(name, safe='/')

    def exists(self, name):
        response = requests.head(
            self.url(name),
            timeout=30
        )
        if response.status_code == 404:
            return False
        response.raise_for_status()
        return True

    def _open(self, name, mode='rb'):
        response = requests.get(
            self.url(name),
            timeout=30
        )
        if response.status_code == 404:
            raise FileNotFoundError(name)
        response.raise_for_status()
        return ContentFile(response.content, name=name)

    def _save(self, name, content):
        folder, filename = os.path.split(name)
        filename = uuid.uuid4().hex + '_' + filename
        name = '/'.join(filter(None, [folder, filename]))

        content.seek(0)
        response = requests.put(
            'https://blob.vercel-storage.com/' + quote(name, safe='/'),
            data=content.read(),
            headers={
                'Authorization': 'Bearer ' + os.environ['BLOB_READ_WRITE_TOKEN'],
                'x-api-version': '7',
                'x-add-random-suffix': '0',
                'Content-Type': mimetypes.guess_type(name)[0] or 'application/octet-stream',
            },
            timeout=60
        )
        response.raise_for_status()
        return response.json()['pathname']

    def size(self, name):
        response = requests.head(self.url(name), timeout=30)
        response.raise_for_status()
        return int(response.headers['Content-Length'])


    def save(self, name, content, max_length=None):
        folder = name.split('/')[0]
        if folder not in (
            'products', 'categories', 'banners',
            'hero_flowers', 'store_memories'
        ):
            raise ValueError("This upload requires private storage.")
        return super().save(name, content, max_length=max_length)

