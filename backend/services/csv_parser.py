import csv
import hashlib
import tempfile
from collections.abc import Iterable
from io import TextIOWrapper
from pathlib import Path

from fastapi import UploadFile
from python_calamine import CalamineError, CalamineWorkbook


TERM_HEADER = ("term", "definition")


def _write_enriched_csv(
    numbered_rows: Iterable[tuple[int, list[str]]],
    file_format: str,
    category_id: str,
    subject_id: str,
    file_of_origin: str,
) -> str:
    outfile = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="", suffix=".csv", delete=False
    )
    try:
        with outfile:
            writer = csv.writer(outfile)
            writer.writerow(
                (*TERM_HEADER, "term_id", "subject_id", "category_id", "file_of_origin")
            )
            has_terms = False
            for index, (line_number, row) in enumerate(numbered_rows):
                if index == 0 and tuple(
                    value.strip().casefold() for value in row
                ) == TERM_HEADER:
                    continue
                if len(row) != 2 or not all(value.strip() for value in row):
                    raise ValueError(
                        f"Invalid term or definition at {file_format} line {line_number}"
                    )
                term_id = hashlib.sha1(
                    ("".join(row) + file_of_origin).encode("utf-8")
                ).hexdigest()
                writer.writerow([*row, term_id, subject_id, category_id, file_of_origin])
                has_terms = True
            if not has_terms:
                raise ValueError(f"{file_format} must contain at least one term")
    except BaseException:
        Path(outfile.name).unlink(missing_ok=True)
        raise
    return outfile.name


def enrich_csv(
    upload_file: UploadFile,
    category_id: str,
    subject_id: str,
    *,
    file_of_origin: str,
) -> str:
    upload_file.file.seek(0)
    infile = TextIOWrapper(upload_file.file, encoding="utf-8-sig", newline="")
    try:
        reader = csv.reader(infile, strict=True)
        rows = ((reader.line_num, row) for row in reader)
        return _write_enriched_csv(rows, "CSV", category_id, subject_id, file_of_origin)
    except (csv.Error, UnicodeError) as exc:
        raise ValueError("Invalid CSV format or encoding") from exc
    finally:
        infile.detach()


def enrich_excel(
    upload_file: UploadFile,
    category_id: str,
    subject_id: str,
    *,
    file_of_origin: str,
) -> str:
    upload_file.file.seek(0)
    try:
        with CalamineWorkbook.from_filelike(upload_file.file) as workbook:
            if not workbook.sheet_names:
                raise ValueError("Excel file must contain at least one sheet")
            sheet = workbook.get_sheet_by_index(0)
            if sheet.height == 0:
                raise ValueError("Excel must contain at least one term")
            if sheet.width != 2:
                raise ValueError("Excel sheet must contain exactly two columns")
            rows = (
                ["" if cell is None else str(cell) for cell in row]
                for row in sheet.iter_rows()
            )
            return _write_enriched_csv(
                enumerate(rows, start=1), "Excel", category_id, subject_id, file_of_origin
            )
    except (CalamineError, csv.Error, UnicodeError) as exc:
        raise ValueError("Invalid Excel format or encoding") from exc
