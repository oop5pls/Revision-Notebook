import logging
from asyncio import to_thread

from backend.chroma.term_repository import delete_vectors_by_file
from backend.database.term_repository import delete_file_from_db, file_exists
from backend.services.file_locks import file_lock
from backend.services.indexing import index_file


logger = logging.getLogger(__name__)


class DeletionError(RuntimeError):
    pass


async def delete_file(filepath: str) -> None:
    async with file_lock(filepath):
        if not await file_exists(filepath):
            raise LookupError(filepath)

        try:
            await to_thread(delete_vectors_by_file, filepath)
        except Exception as exc:
            raise DeletionError(
                'ChromaDB deletion failed; PostgreSQL records were not deleted') from exc

        try:
            await delete_file_from_db(filepath)
        except Exception as exc:
            try:
                # if postgre fails we need to restore the index to avoid databases falling out of sync
                await index_file(filepath)
            except Exception:
                logger.exception(
                    'Could not restore the file index after PostgreSQL deletion failed')
                raise DeletionError(
                    'PostgreSQL deletion failed and index recovery failed; retry indexing') from exc
            raise DeletionError(
                'PostgreSQL deletion failed; ChromaDB index was restored') from exc
