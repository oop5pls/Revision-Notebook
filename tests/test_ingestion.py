import asyncio
import csv
import io
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

os.environ.setdefault('DATABASE_URL', 'postgresql+asyncpg://test:test@localhost/test')
from fastapi import FastAPI
from httpx import AsyncClient, ASGITransport
from starlette.datastructures import UploadFile
from backend.api.files_router import router
from backend.services import ingestion, file_storage


class IngestionTests(unittest.IsolatedAsyncioTestCase):
    async def test_cleanup_and_pending_after_commit(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'source.csv'
            source.write_text('a,b\n', encoding='utf-8')
            committed = AsyncMock()

            async def fail_index(_):
                committed.assert_awaited_once()
                self.assertFalse(Path(committed.await_args.args[1]).exists())
                raise RuntimeError('index offline')

            with patch.object(ingestion, 'process_csv_to_pg_db', committed), patch.object(
                ingestion, 'index_file', fail_index
            ):
                result = await ingestion.process_csv_to_db(str(source), 'Category', 'Subject')
            self.assertEqual(result['status'], 'indexing_pending')
            self.assertTrue(result['retryable'])

    async def test_cleanup_on_database_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'source.csv'
            source.write_text('a,b\n', encoding='utf-8')
            with patch.object(
                ingestion, 'process_csv_to_pg_db', AsyncMock(side_effect=RuntimeError('db offline'))
            ) as store, patch.object(ingestion, 'index_file', AsyncMock()) as index:
                with self.assertRaises(RuntimeError):
                    await ingestion.process_csv_to_db(str(source), 'Category', 'Subject')
                index.assert_not_awaited()
                store.assert_awaited_once()
                self.assertFalse(Path(store.await_args.args[1]).exists())

    async def test_same_filename_unique_storage(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(file_storage, 'UPLOAD_ROOT', Path(directory)):
            first = await file_storage.save_upload_file(UploadFile(io.BytesIO(b'one'), filename='terms.csv'))
            second = await file_storage.save_upload_file(UploadFile(io.BytesIO(b'two'), filename='terms.csv'))
            self.assertNotEqual(first, second)
            self.assertEqual(Path(first).name, 'terms.csv')
            self.assertEqual(Path(first).read_bytes(), b'one')
            self.assertEqual(Path(second).read_bytes(), b'two')


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        app = FastAPI()
        app.include_router(router)
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()

    async def test_list_uploaded_files(self):
        paths = [r'C:\uploads\abc\terms.csv', '/uploads/def/terms.csv', '/uploads/ghi/notes.csv']
        with patch('backend.api.files_router.get_uploaded_files', AsyncMock(return_value=paths)):
            response = await self.client.get('/file/list')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [
            {'id': paths[0], 'filename': 'terms.csv'}, {'id': paths[1], 'filename': 'terms.csv'}, {'id': paths[2], 'filename': 'notes.csv'}
        ])

    async def test_list_empty(self):
        with patch('backend.api.files_router.get_uploaded_files', AsyncMock(return_value=[])):
            response = await self.client.get('/file/list')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    async def test_validation_error_and_cleanup(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(
            file_storage, 'UPLOAD_ROOT', Path(directory)
        ), patch.object(ingestion, 'process_csv_to_pg_db', AsyncMock()) as store:
            response = await self.client.post('/file/upload', files={'file': ('terms.csv', b'invalid')}, data={'category': 'c', 'subject': 's'})
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json()['detail'], 'Invalid term or definition at CSV line 1')
            store.assert_not_awaited()
            self.assertEqual(list(Path(directory).iterdir()), [])

    async def test_upload_csv_with_optional_header(self):
        async def store(filepath, enriched_path, _category, category_id, _subject, subject_id):
            with open(enriched_path, encoding='utf-8', newline='') as stream:
                rows = list(csv.reader(stream))
            self.assertEqual(
                rows[0], ['term', 'definition', 'term_id', 'subject_id', 'category_id', 'file_of_origin']
            )
            self.assertEqual([row[:2] for row in rows[1:]], [
                ['a', 'definition with a comma, and more text'],
                ['b', 'another definition'],
            ])
            self.assertTrue(all(row[3:] == [subject_id, category_id, filepath] for row in rows[1:]))

        data_rows = b'a,"definition with a comma, and more text"\nb,another definition\n'
        for header in (b'', b'Term,Definition\n', b'\xef\xbb\xbfTerm,Definition\n'):
            with self.subTest(header=header), tempfile.TemporaryDirectory() as directory:
                with patch.object(file_storage, 'UPLOAD_ROOT', Path(directory)), patch.object(
                    ingestion, 'process_csv_to_pg_db', AsyncMock(side_effect=store)
                ) as persist, patch.object(ingestion, 'index_file', AsyncMock()):
                    response = await self.client.post(
                        '/file/upload',
                        files={'file': ('terms.csv', header + data_rows)},
                        data={'category': 'c', 'subject': 's'},
                    )
                self.assertEqual(response.status_code, 200)
                persist.assert_awaited_once()

    async def test_server_failure_is_not_success(self):
        with patch('backend.api.files_router.save_upload_file', AsyncMock(side_effect=OSError('disk full'))):
            response = await self.client.post('/file/upload', files={'file': ('terms.csv', b'term,definition\na,b')}, data={'category': 'c', 'subject': 's'})
        self.assertEqual(response.status_code, 500)

    async def test_original_upload_removed_after_processing(self):
        for status, retryable, code in [('indexed', False, 200), ('indexing_pending', True, 202)]:
            with self.subTest(status=status), tempfile.TemporaryDirectory() as directory:
                async def process(path, category, subject, *, upload_file):
                    self.assertTrue(Path(path).is_file())
                    self.assertEqual(upload_file.filename, 'terms.csv')
                    return {'status': status, 'path': path, 'retryable': retryable}

                with patch.object(file_storage, 'UPLOAD_ROOT', Path(directory)), patch(
                    'backend.api.files_router.process_csv_to_db', side_effect=process
                ):
                    response = await self.client.post('/file/upload',
                        files={'file': ('terms.csv', b'term,definition\na,b')},
                        data={'category': 'c', 'subject': 's'})
                self.assertEqual(response.status_code, code)
                self.assertEqual(response.json()['status'], status)
                self.assertFalse(Path(response.json()['path']).exists())
                self.assertEqual(list(Path(directory).iterdir()), [])

    async def test_retry_missing_and_success(self):
        with patch('backend.services.ingestion.index_file', AsyncMock(side_effect=LookupError())):
            self.assertEqual((await self.client.post('/file/retry-index', json={'path': 'missing'})).status_code, 404)
        with patch('backend.services.ingestion.index_file', AsyncMock()):
            response = await self.client.post('/file/retry-index', json={'path': 'saved.csv'})
        self.assertEqual(response.json()['status'], 'indexed')


class ChromaTests(unittest.TestCase):
    def test_persistent_upsert_query_delete(self):
        from backend.chroma import connection, term_repository
        with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {'CHROMA_PATH': directory, 'CHROMA_COLLECTION': 'test_terms'}):
            connection.get_client.cache_clear()
            connection.get_collection.cache_clear()
            try:
                term_repository.upsert_vectors(['a'], [[1., 0., 0.]], [{'term': 'first'}])
                term_repository.upsert_vectors(['a'], [[0., 1., 0.]], [{'term': 'updated'}])
                import chromadb
                reopened_client = chromadb.PersistentClient(path=directory)
                reopened = reopened_client.get_collection('test_terms')
                self.assertEqual(reopened.count(), 1)
                self.assertEqual(reopened.get(ids=['a'])['metadatas'][0]['term'], 'updated')
                reopened_client.close()
                self.assertEqual(term_repository.query_vectors([0., 1., 0.]), ['a'])
                term_repository.delete_vector('a')
                self.assertEqual(term_repository.query_vectors([0., 1., 0.]), [])
            finally:
                connection.get_client().close()
                connection.get_collection.cache_clear()
                connection.get_client.cache_clear()


if __name__ == '__main__':
    unittest.main()
