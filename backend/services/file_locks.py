from asyncio import Lock
from weakref import WeakValueDictionary


# Serialize indexing and deletion for the same file within this server process.
_locks: WeakValueDictionary[str, Lock] = WeakValueDictionary()


def file_lock(filepath: str) -> Lock:
    lock = _locks.get(filepath)
    if lock is None:
        lock = Lock()
        _locks[filepath] = lock
    return lock
