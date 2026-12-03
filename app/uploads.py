import csv
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZipFile

from fastapi import HTTPException, UploadFile
from openpyxl import load_workbook
from pypdf import PdfReader


def price_rows(rows):
    rows = (row for row in rows if any(value not in (None, "") for value in row))
    headers = next(rows, ())
    for row in rows:
        yield ", ".join(f"{heading}: {value}" for heading, value in zip(headers, row)
                        if heading and value not in (None, ""))


def extract(upload: UploadFile):
    data = upload.file.read(5_000_001)
    if len(data) > 5_000_000:
        raise HTTPException(413, "Choose a file smaller than 5 MB.")
    extension = Path(upload.filename or "").suffix.lower()
    try:
        if extension == ".csv":
            lines = price_rows(csv.reader(StringIO(data.decode("utf-8-sig"))))
        elif extension == ".xlsx":
            with ZipFile(BytesIO(data)) as archive:
                if sum(entry.file_size for entry in archive.infolist()) > 30_000_000:
                    raise HTTPException(413, "Workbook is too large to unpack.")
            book = load_workbook(BytesIO(data), read_only=True, data_only=True)
            try:
                lines = [line for sheet in book.worksheets for line in price_rows(sheet.values)]
            finally:
                book.close()
        elif extension == ".pdf":
            lines = (page.extract_text() or "" for page in PdfReader(BytesIO(data)).pages)
        else:
            raise HTTPException(422, "Choose a text PDF, UTF-8 CSV or .xlsx workbook.")
        body = "\n".join(lines).strip()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, "Could not read this file. Check its format and contents.") from exc
    if not body:
        raise HTTPException(422, "No text found. Use a text PDF or a price list with headers and data rows.")
    return body
