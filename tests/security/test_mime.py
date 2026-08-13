import pytest

from tdd_bot import UnsupportedFileType, validate_file_type


@pytest.mark.parametrize("filename", ["malware.exe", "script.bat", "payload.cmd"])
def test_dangerous_extensions_are_rejected(filename):
    with pytest.raises(UnsupportedFileType):
        validate_file_type(filename, b"fake")


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        ("note.txt", "text"),
        ("note.md", "text"),
        ("recording.m4a", "audio"),
        ("clip.webm", "video"),
        ("paper.pdf", "pdf"),
    ],
)
def test_supported_extensions_are_classified(filename, expected):
    assert validate_file_type(filename, b"content") == expected
