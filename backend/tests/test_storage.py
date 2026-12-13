"""The local file store for receipt images (T-508, app/integrations/storage.py)."""

from pathlib import Path

import pytest

from app.integrations.storage import LocalFileStore

USER = "0193a1f0-6666-7abc-8def-0011223344aa"


def test_a_file_can_be_saved_read_and_deleted(tmp_path: Path) -> None:
    store = LocalFileStore(tmp_path)
    key = f"receipts/{USER}/one.jpg"

    store.save(key, b"image bytes")

    assert store.read(key) == b"image bytes"
    store.delete(key)
    with pytest.raises(FileNotFoundError):
        store.read(key)
    store.delete(key)  # deleting again is fine


def test_a_users_folder_is_removed_in_one_call(tmp_path: Path) -> None:
    store = LocalFileStore(tmp_path)
    store.save(f"receipts/{USER}/one.jpg", b"1")
    store.save(f"receipts/{USER}/two.png", b"2")
    store.save("receipts/someone-else/three.jpg", b"3")

    store.delete_prefix(f"receipts/{USER}")
    store.delete_prefix("receipts/nobody")  # nothing there: fine

    assert not (tmp_path / "receipts" / USER).exists()
    assert store.read("receipts/someone-else/three.jpg") == b"3"


def test_no_temporary_files_are_left_behind(tmp_path: Path) -> None:
    store = LocalFileStore(tmp_path)
    store.save(f"receipts/{USER}/one.jpg", b"1")

    assert [p.name for p in (tmp_path / "receipts" / USER).iterdir()] == ["one.jpg"]


@pytest.mark.parametrize(
    "key",
    [
        "../outside.jpg",
        "receipts/../../outside.jpg",
        "receipts/..",
        "/etc/passwd",
        "C:/Windows/win.ini",
        "receipts\\..\\outside.jpg",
        "Receipts/Upper.jpg",
        "receipts//double.jpg",
        "",
    ],
)
def test_keys_that_could_leave_the_store_are_refused(tmp_path: Path, key: str) -> None:
    store = LocalFileStore(tmp_path / "store")

    with pytest.raises(ValueError, match="invalid storage key"):
        store.save(key, b"x")
    with pytest.raises(ValueError, match="invalid storage key"):
        store.read(key)
