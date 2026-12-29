"""Helpers for the PDF files that the app makes or stores."""

from fastapi import HTTPException, Response, UploadFile, status

MAX_MEGABYTES = 10
MAX_SIZE = MAX_MEGABYTES * 1024 * 1024


def read_pdf(file: UploadFile) -> bytes:
    """Read an uploaded file, and refuse it if it is too large or not a PDF."""
    content = file.file.read(MAX_SIZE + 1)
    if len(content) > MAX_SIZE:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE, f"The file is larger than {MAX_MEGABYTES} MB"
        )
    # Look at the content itself: the name and type sent by the browser prove nothing.
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "This file is not a PDF")
    return content


def printable(text: str) -> str:
    """The built-in PDF font has only Latin letters. Others become "?"."""
    return text.encode("latin-1", "replace").decode("latin-1")


def pdf_response(content: bytes, filename: str) -> Response:
    """Send a PDF as a download. `filename` must be plain ASCII."""
    return Response(
        content,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
