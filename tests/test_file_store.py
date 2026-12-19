"""
Tests for app/file_store.py: safe file names, saving uploads, finding and deleting files.
"""

import io

import pytest
from werkzeug.datastructures import FileStorage

from file_store import MAX_FILE_NAME_LENGTH, PARTIAL_UPLOAD_SUFFIX, make_safe_file_name


def make_upload(file_name: str, content: bytes = b"hello") -> FileStorage:
    """An upload like the one Flask gives web_app.py."""
    return FileStorage(stream=io.BytesIO(content), filename=file_name)


@pytest.mark.parametrize("original_name, expected_name", [
    ("report.pdf", "report.pdf"),
    ("\u6d4b\u8bd5.txt", "\u6d4b\u8bd5.txt"),              # Names in other languages are kept.
    (r"C:\Users\me\photo.jpg", "photo.jpg"),                 # Some browsers send the full path.
    ("../../secret.txt", "secret.txt"),                      # Cannot climb out of the folder.
    ('what?<is>"this".txt', "what__is__this_.txt"),          # Characters Windows does not allow.
    ("name. . ", "name"),                                    # Windows drops ending dots and spaces.
    ("CON.txt", "_CON.txt"),                                 # A name Windows keeps for devices.
    ("lpt1", "_lpt1"),
    ("", "file"),
    ("...", "file"),
])
def test_safe_file_names(original_name, expected_name):
    assert make_safe_file_name(original_name) == expected_name


def test_long_name_keeps_its_extension():
    safe_name = make_safe_file_name("a" * 500 + ".mp4")
    assert len(safe_name) <= MAX_FILE_NAME_LENGTH
    assert safe_name.endswith(".mp4")


def test_saved_upload_is_listed(file_store):
    saved_name = file_store.save_upload(make_upload("notes.txt", b"12345"))
    assert saved_name == "notes.txt"
    listed_files = file_store.list_files()
    assert [shared_file["name"] for shared_file in listed_files] == ["notes.txt"]
    assert listed_files[0]["sizeInBytes"] == 5


def test_same_name_gets_a_number(file_store):
    names = [file_store.save_upload(make_upload("photo.jpg")) for _ in range(3)]
    assert names == ["photo.jpg", "photo (1).jpg", "photo (2).jpg"]


def test_unfinished_uploads_are_hidden(file_store):
    (file_store.uploads_folder / ("big.zip" + PARTIAL_UPLOAD_SUFFIX)).write_bytes(b"half")
    assert file_store.list_files() == []
    assert file_store.find_file("big.zip" + PARTIAL_UPLOAD_SUFFIX) is None


def test_unfinished_upload_name_is_not_reused(file_store):
    (file_store.uploads_folder / ("big.zip" + PARTIAL_UPLOAD_SUFFIX)).write_bytes(b"half")
    assert file_store.save_upload(make_upload("big.zip")) == "big (1).zip"


def test_find_file_refuses_paths_outside_the_folder(file_store, tmp_path):
    (tmp_path / "outside.txt").write_text("private")
    assert file_store.find_file("../outside.txt") is None
    assert file_store.find_file(str(tmp_path / "outside.txt")) is None


def test_find_file_returns_none_for_unknown_name(file_store):
    assert file_store.find_file("missing.txt") is None


def test_delete_file(file_store):
    file_store.save_upload(make_upload("old.txt"))
    assert file_store.delete_file("old.txt") is True
    assert file_store.list_files() == []
    assert file_store.delete_file("old.txt") is False


def test_failed_upload_leaves_no_files(file_store):
    class BrokenUpload:
        filename = "broken.bin"

        def save(self, _destination):
            raise OSError("disk full")

    with pytest.raises(OSError):
        file_store.save_upload(BrokenUpload())
    assert list(file_store.uploads_folder.iterdir()) == []
