import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

os.environ.setdefault('DATABASE_URL', 'postgresql+asyncpg://test:test@localhost/test')

from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine
from backend.api.server import app
from backend.chroma import term_repository as chroma
from backend.database import term_repository as pg
from backend.models.db_models import Term
from backend.services.ingestion import process_csv_to_db


ROOT = Path(__file__).resolve().parents[1]
TEST_DATABASE_URL = 'postgresql+asyncpg://test:test@127.0.0.1:5433/revision_test'


def make_term(term_id):
    return Term(term_id=term_id, term=term_id, definition='Definition',
                subject_id='subject', category_id='category', file_of_origin='test.csv')


class RetrievalTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url='http://test')
        self.addAsyncCleanup(self.client.aclose)

    async def test_query_response(self):
        with patch.object(chroma, 'query_natural_language', return_value=['a']) as query, \
                patch.object(pg, 'get_rows_by_id', AsyncMock(return_value=[make_term('a')])) as fetch:
            response = await self.client.post('/query', json={'query': ' example '})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['query'], 'example')
        self.assertEqual(response.json()['results'][0]['term_id'], 'a')
        query.assert_called_once_with('example', 5)
        fetch.assert_awaited_once_with(['a'])

    async def test_empty_results(self):
        with patch.object(chroma, 'query_natural_language', return_value=[]):
            response = await self.client.post('/query', json={'query': 'example'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['results'], [])

    async def test_invalid_requests(self):
        for body in [{'query': ' '}, {'query': 'example', 'top_k': 0},
                     {'query': 'example', 'top_k': 51}, {}]:
            with self.subTest(body=body):
                response = await self.client.post('/query', json=body)
                self.assertEqual(response.status_code, 422)

    async def test_postgres_preserves_rank_and_skips_missing_ids(self):
        session = MagicMock()
        result = MagicMock()
        result.all.return_value = [make_term('a'), make_term('b')]
        session.exec = AsyncMock(return_value=result)
        with patch.object(pg, 'AsyncSession') as factory:
            factory.return_value.__aenter__.return_value = session
            terms = await pg.get_rows_by_id(['b', 'missing', 'a'])
        self.assertEqual([term.term_id for term in terms], ['b', 'a'])
        session.exec.assert_awaited_once()

    async def test_empty_collection(self):
        collection = MagicMock()
        collection.count.return_value = 0
        with patch.object(chroma, 'get_collection', return_value=collection):
            self.assertEqual(chroma.query_natural_language('example'), [])
        collection.query.assert_not_called()


@unittest.skipUnless(os.getenv('RUN_RETRIEVAL_INTEGRATION') == '1',
                     'Start compose.test.yaml and set RUN_RETRIEVAL_INTEGRATION=1')
class RetrievalIntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_csv_ingestion_and_semantic_search(self):
        import chromadb

        # Never use the application's configured database for integration tests.
        admin = create_async_engine(TEST_DATABASE_URL)
        self.addAsyncCleanup(admin.dispose)
        schema = 'retrieval_' + uuid4().hex
        async with admin.begin() as conn:
            await conn.exec_driver_sql(f'CREATE SCHEMA {schema}')

        async def drop_test_schema():
            async with admin.begin() as conn:
                await conn.exec_driver_sql(f'DROP SCHEMA {schema} CASCADE')

        self.addAsyncCleanup(drop_test_schema)
        engine = create_async_engine(TEST_DATABASE_URL,
                                     connect_args={'server_settings': {'search_path': schema}})
        self.addAsyncCleanup(engine.dispose)
        async with engine.begin() as conn:
            raw = await conn.get_raw_connection()
            for migration in sorted((ROOT / 'migrations').glob('*.sql')):
                await raw.driver_connection.execute(migration.read_text(encoding='utf-8'))

        with tempfile.TemporaryDirectory(prefix='revision-retrieval-') as directory:
            folder = Path(directory)
            source = folder / 'test_terms.csv'
            shutil.copyfile(ROOT / 'tests/resources/test_terms.csv', source)
            client = chromadb.PersistentClient(path=str(folder / 'chroma'))
            try:
                collection = client.get_or_create_collection('test_terms')
                with patch.object(pg, 'engine', engine), \
                        patch.object(chroma, 'get_collection', return_value=collection):
                    async with AsyncClient(transport=ASGITransport(app=app), base_url='http://test') as api:
                        self.assertEqual((await api.get('/file/list')).json(), [])
                        empty = await api.post('/query', json={'query': 'anything'})
                        self.assertEqual(empty.json()['results'], [])
                        result = await process_csv_to_db(str(source), 'Computer Science', 'Databases')
                        self.assertEqual(result['status'], 'indexed')
                        self.assertEqual(collection.count(), 6)
                        self.assertEqual((await api.get('/file/list')).json(), [{'id': str(source), 'filename': 'test_terms.csv'}])

                        for question, expected in [
                            ('How can I uniquely identify a database row?', 'Primary Key'),
                            ('How can I reduce data redundancy?', 'Normalization'),
                            ('Which algorithm repeatedly halves the search space?', 'Binary Search'),
                        ]:
                            with self.subTest(question=question):
                                response = await api.post('/query', json={'query': question, 'top_k': 2})
                                self.assertEqual(response.status_code, 200)
                                docs = response.json()['results']
                                self.assertEqual(len(docs), 2)
                                self.assertIn(expected, [doc['term'] for doc in docs])
                                self.assertEqual([doc['term_id'] for doc in docs],
                                                 chroma.query_natural_language(question, 2))
                        deleted = await api.delete('/file/delete', params={'file_id': str(source)})
                        self.assertEqual(deleted.status_code, 200)
                        self.assertEqual((await api.get('/file/list')).json(), [])
                        self.assertEqual(collection.count(), 0)
                        self.assertEqual((await api.post('/query', json={'query': 'anything'})).json()['results'], [])
            finally:
                client.close()


if __name__ == '__main__':
    unittest.main()
