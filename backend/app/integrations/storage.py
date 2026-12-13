"""File storage for receipt images (T-508): the `FileStore` interface and a local-disk store.

Keys are built by the app, never taken from a client: `receipts/<user id>/<receipt id>.jpg`.
The user ID in the key lets account deletion remove a user's files with one call. A key is
still checked before use, so a bug can never read or write outside the store's folder.

In production the store's folder must survive restarts (docs/DEPLOYMENT.md §7): mount an
Azure Files share there, or add a blob-storage `FileStore`.
"""

import os
import re
import shutil
import tempfile
from functools import lru_cache
from pathlib import Path
from typing import Protocol

from app.core.config import get_settings

# Lower-case letters, digits, dots, dashes and underscores per segment; no ".." segment.
_KEY = re.compile(r"[a-z0-9_-]+(/[a-z0-9_-][a-z0-9._-]*)*")


class FileStore(Protocol):
    def save(self, key: str, data: bytes) -> None: ...

    def read(self, key: str) -> bytes:
        """Raise FileNotFoundError if there is no such file."""
        ...

    def delete(self, key: str) -> None:
        """Remove one file; a missing file is not an error."""
        ...

    def delete_prefix(self, prefix: str) -> None:
        """Remove every file under `prefix/` (for example all of a user's receipts)."""
        ...


class LocalFileStore:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()

    def _path(self, key: str) -> Path:
        if not _KEY.fullmatch(key) or ".." in key.split("/"):
            raise ValueError("invalid storage key")
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("invalid storage key")
        return path

    def save(self, key: str, data: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        # Write to a temporary file first, so a reader never sees half a file.
        handle, temporary = tempfile.mkstemp(dir=path.parent, prefix=".upload-")
        try:
            with os.fdopen(handle, "wb") as file:
                file.write(data)
            os.replace(temporary, path)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def delete_prefix(self, prefix: str) -> None:
        folder = self._path(prefix)
        if folder.is_dir():
            shutil.rmtree(folder)


@lru_cache
def get_file_store() -> FileStore:
    """The configured store. Call it as `storage.get_file_store()`, so tests can replace it."""
    return LocalFileStore(get_settings().file_store_dir)
