import hashlib
import logging
from pathlib import Path
import time

from fastapi import UploadFile
from starlette.concurrency import run_in_threadpool

from backend.services.csv_parser import enrich_csv, enrich_excel
from backend.database.term_repository import process_csv_to_pg_db
from backend.services.indexing import index_file
from backend.services.file_locks import file_lock

logger = logging.getLogger(__name__)


async def retry_file_index(filepath: str):
    try:
        async with file_lock(filepath):
            await index_file(filepath)
    except LookupError:
        raise
    except Exception:
        logger.exception(
            "Indexing failed for %s; PostgreSQL data is retained", filepath)
        return {"status": "indexing_pending", "path": filepath, "retryable": True}
    return {"status": "indexed", "path": filepath, "retryable": False}


def _enrich_source(
    filepath: str, category_id: str, subject_id: str, upload_file: UploadFile | None
) -> str:

    extension = Path(filepath).suffix.lower()
    if extension == ".csv":
        enrich = enrich_csv
    elif extension in {".xls", ".xlsx"}:
        enrich = enrich_excel
    else:
        raise ValueError("Unsupported file extension")

    if upload_file is not None:
        return enrich(upload_file, category_id, subject_id, file_of_origin=filepath)
    with open(filepath, "rb") as source:
        return enrich(UploadFile(source), category_id, subject_id, file_of_origin=filepath)


async def process_csv_to_db(
    filepath: str, category: str, subject: str, *, upload_file: UploadFile | None = None
):
    subject_id = hashlib.sha1(
        subject.strip().lower().encode("utf-8")).hexdigest()
    category_id = hashlib.sha1(
        category.strip().lower().encode("utf-8")).hexdigest()
    # this way we can avoid blocking the event loop with CPU-bound operations
    enriched_path = await run_in_threadpool(_enrich_source, filepath, category_id, subject_id, upload_file)

    # this way blocks it
    # enriched_path = _enrich_source(
    #   filepath, category_id, subject_id, upload_file)
    try:
        await process_csv_to_pg_db(
            filepath, enriched_path, category, category_id, subject, subject_id
        )
    finally:
        Path(enriched_path).unlink(missing_ok=True)

    # Also handles first inserts
    # Considering postgres successful insert we need chroma indexing to be done,
    # if it fails we need to retry it otherwise one database is partially updated
    # and the other is full which isnt acceptable.
    return await retry_file_index(filepath)
