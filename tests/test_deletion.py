from backend.chroma import term_repository as chroma
from backend.services import deletion
from backend.api.server import app
from httpx import ASGITransport, AsyncClient
import os
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

os.environ.setdefault(
    'DATABASE_URL', 'postgresql+asyncpg://test:test@localhost/test')


class DeletionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.api = AsyncClient(transport=ASGITransport(
            app=app), base_url='http://test')
        self.addAsyncCleanup(self.api.aclose)
        for name, mock in [('file_exists', AsyncMock(return_value=True)),
                           ('delete_file_from_db', AsyncMock()), ('index_file', AsyncMock())]:
            patcher = patch.object(deletion, name, mock)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.vectors = patch.object(deletion, 'delete_vectors_by_file').start()
        self.addCleanup(patch.stopall)

    async def test_success(self):
        selected_file = r'C:\uploads\first\terms & notes.csv'
        other_file = r'C:\uploads\second\terms & notes.csv'
        with patch('backend.api.files_router.get_uploaded_files',
                   AsyncMock(return_value=[selected_file, other_file])):
            listing = await self.api.get('/file/list')
        self.assertEqual(listing.status_code, 200)
        first, second = listing.json()
        self.assertEqual(first['filename'], second['filename'])
        self.assertNotEqual(first['id'], second['id'])

        def check_order(path):
            deletion.delete_file_from_db.assert_not_awaited()
        self.vectors.side_effect = check_order
        response = await self.api.delete('/file/delete', params={'file_id': first['id']})
        self.assertEqual(response.status_code, 200)
        self.vectors.assert_called_once_with(selected_file)
        deletion.delete_file_from_db.assert_awaited_once_with(selected_file)
        deletion.index_file.assert_not_awaited()

    async def test_missing_file(self):
        deletion.file_exists.return_value = False
        response = await self.api.delete('/file/delete', params={'file_id': 'missing'})
        self.assertEqual(response.status_code, 404)
        self.vectors.assert_not_called()
        deletion.delete_file_from_db.assert_not_awaited()

    async def test_chroma_failure_stops_postgres_deletion(self):
        self.vectors.side_effect = RuntimeError('offline')
        response = await self.api.delete('/file/delete', params={'file_id': 'unique/terms.csv'})
        self.assertEqual(response.status_code, 503)
        deletion.delete_file_from_db.assert_not_awaited()
        deletion.index_file.assert_not_awaited()

    async def test_postgres_failure_restores_index(self):
        deletion.delete_file_from_db.side_effect = RuntimeError('offline')
        response = await self.api.delete('/file/delete', params={'file_id': 'unique/terms.csv'})
        self.assertEqual(response.status_code, 503)
        deletion.index_file.assert_awaited_once_with('unique/terms.csv')
        self.assertIn('restored', response.json()['detail'])

    async def test_recovery_failure_reported(self):
        deletion.delete_file_from_db.side_effect = RuntimeError('offline')
        deletion.index_file.side_effect = RuntimeError('offline')
        response = await self.api.delete('/file/delete', params={'file_id': 'unique/terms.csv'})
        self.assertEqual(response.status_code, 503)
        self.assertIn('retry indexing', response.json()['detail'])


class ChromaDeletionTests(unittest.TestCase):
    def test_only_selected_file_vectors_deleted(self):
        import chromadb
        with tempfile.TemporaryDirectory() as directory:
            client = chromadb.PersistentClient(path=directory)
            try:
                collection = client.get_or_create_collection('test_deletion')
                collection.upsert(ids=['a', 'b', 'c'], embeddings=[[1., 0.], [0., 1.], [1., 1.]],
                                  metadatas=[{'file_of_origin': 'first/terms.csv'},
                                             {'file_of_origin': 'first/terms.csv'},
                                             {'file_of_origin': 'second/terms.csv'}])
                with patch.object(chroma, 'get_collection', return_value=collection):
                    chroma.delete_vectors_by_file('first/terms.csv')
                    chroma.delete_vectors_by_file('first/terms.csv')
                self.assertEqual(collection.get(include=[])['ids'], ['c'])
            finally:
                client.close()
