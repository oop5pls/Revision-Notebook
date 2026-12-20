"""Evaluate real ChromaDB and PostgreSQL retrieval without a generation model.

Start the test database with `docker compose -f compose.test.yaml up -d --wait`.
Set RUN_RETRIEVAL_INTEGRATION=1 and run from the project root:
    python -m unittest tests.automated_rag_tests.test_discrete_mathematics_retrieval

Standard output has one JSON line per question with the worksheet number and
the ranked term/definition pairs. Unittest reports assertion results on stderr.
"""

from contextlib import redirect_stdout
import csv
from io import StringIO
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4


TESTS_DIR = Path(__file__).resolve().parents[1]
GLOSSARY = TESTS_DIR / "resources" / "discrete_mathematics_terms.csv"
QUESTIONS = TESTS_DIR / "llm_impact_tests" / "discrete_mathematics_questions.md"
MIGRATIONS = TESTS_DIR.parent / "migrations"
TEST_DATABASE_URL = "postgresql+asyncpg://test:test@127.0.0.1:5433/revision_test"
TOP_K = 5
QUESTION_ROW = re.compile(r"^\|\s*(\d{2})\.\s*(.*?)\s*\|\s*\*\*(.*?)\.\*\*", re.MULTILINE)
PARTIAL_ANSWER_TERMS = {
    39: "Hall's marriage condition",
    40: "Dijkstra's algorithm",
}


@unittest.skipUnless(
    os.getenv("RUN_RETRIEVAL_INTEGRATION") == "1",
    "Start compose.test.yaml and set RUN_RETRIEVAL_INTEGRATION=1",
)
class DiscreteMathematicsRetrievalTests(unittest.IsolatedAsyncioTestCase):
    async def test_all_worksheet_questions(self):
        import chromadb
        from sqlalchemy.ext.asyncio import create_async_engine

        with patch.dict(os.environ, {"DATABASE_URL": TEST_DATABASE_URL}):
            from backend.chroma import term_repository as chroma
            from backend.database import term_repository as pg
            from backend.models.query_models import QueryRequest
            from backend.services.ingestion import process_csv_to_db
            from backend.services.retrieval import incoming_query

        questions = QUESTION_ROW.findall(QUESTIONS.read_text(encoding="utf-8"))
        self.assertEqual([int(number) for number, _, _ in questions], list(range(1, 41)))

        with GLOSSARY.open(encoding="utf-8-sig", newline="") as stream:
            corpus = {row["term"]: row["definition"] for row in csv.DictReader(stream)}

        admin = create_async_engine(TEST_DATABASE_URL)
        self.addAsyncCleanup(admin.dispose)
        schema = "rag_evaluation_" + uuid4().hex
        async with admin.begin() as connection:
            await connection.exec_driver_sql(f"CREATE SCHEMA {schema}")

        async def drop_schema():
            async with admin.begin() as connection:
                await connection.exec_driver_sql(f"DROP SCHEMA {schema} CASCADE")

        self.addAsyncCleanup(drop_schema)
        engine = create_async_engine(
            TEST_DATABASE_URL, connect_args={"server_settings": {"search_path": schema}}
        )
        self.addAsyncCleanup(engine.dispose)
        async with engine.begin() as connection:
            raw = await connection.get_raw_connection()
            for migration in sorted(MIGRATIONS.glob("*.sql")):
                await raw.driver_connection.execute(migration.read_text(encoding="utf-8"))

        with tempfile.TemporaryDirectory(prefix="revision-rag-test-") as directory:
            client = chromadb.PersistentClient(path=directory)
            try:
                collection = client.get_or_create_collection("discrete_mathematics")
                with patch.object(pg, "engine", engine), patch.object(
                    chroma, "get_collection", return_value=collection
                ):
                    with redirect_stdout(StringIO()):
                        indexed = await process_csv_to_db(
                            str(GLOSSARY), "Mathematics", "Discrete Mathematics"
                        )
                    self.assertEqual(indexed["status"], "indexed")
                    self.assertEqual(collection.count(), len(corpus))

                    for number, question, target in questions:
                        question_id = int(number)
                        with self.subTest(question=question_id):
                            response = await incoming_query(QueryRequest(query=question, top_k=TOP_K))
                            hits = [
                                {"term": doc.term, "definition": doc.definition}
                                for doc in response.results
                            ]
                            print(json.dumps({"question_id": question_id, "results": hits}))

                            terms = [hit["term"] for hit in hits]
                            self.assertLessEqual(len(terms), TOP_K)
                            self.assertEqual(len(terms), len(set(terms)))
                            for hit in hits:
                                self.assertIn(hit["term"], corpus)
                                self.assertEqual(hit["definition"], corpus[hit["term"]])

                            if question_id <= 30:
                                self.assertIn(target, corpus)
                                self.assertEqual(terms[:1], [target], f"Ranked hits: {terms}")
                            elif question_id in PARTIAL_ANSWER_TERMS:
                                self.assertIn(PARTIAL_ANSWER_TERMS[question_id], terms)
                            # Unsupported questions can still return neighbors. Retrieval
                            # does not decide whether those hits can answer the question.
            finally:
                client.close()
