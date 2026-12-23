import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from app.main import make_app

ORIGIN = 'http://127.0.0.1:8765'


class MailboxIdentity(unittest.TestCase):
    def test_database_identity_and_stale_client(self):
        with tempfile.TemporaryDirectory() as tmp:
            identities = []
            for dirname in ['a', 'b', 'a']:
                with patch.dict(os.environ, {'NEXT_DATA': str(Path(tmp) / dirname)}, clear=True):
                    with TestClient(make_app(), base_url=ORIGIN, headers={'Origin': ORIGIN}) as client:
                        cat = client.get('/api/catalog').json()
                        identity = str(UUID(cat['mailbox']))
                        self.assertFalse(cat['configured'])
                        if len(identities) == 1:
                            self.assertNotEqual(identities[0], identity)
                            client.headers['X-Mailbox-ID'] = identities[0]
                            changed = client.post('/api/worlds', json=dict(name='A', lore='A', language='A', render='A'))
                            self.assertEqual(changed.status_code, 409)
                            self.assertEqual(changed.headers['X-Mailbox-Changed'], '1')
                            self.assertEqual(client.get('/api/catalog').json()['worlds'], [])
                        client.headers['X-Mailbox-ID'] = identity
                        letter = dict(person=1, body='Synthetic test', request=str(uuid4()))
                        self.assertEqual(client.post('/api/letters', json=letter).status_code, 503)
                        identities.append(identity)
            self.assertEqual(identities[0], identities[-1])
