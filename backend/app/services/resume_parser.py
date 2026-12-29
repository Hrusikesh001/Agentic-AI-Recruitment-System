
from pathlib import Path

from pypdf import PdfReader
from docx import Document


def extract_resume_text(file_path: str) -> str:
    """
    Extract readable text from PDF or DOCX resumes.
    """

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(
            f"Resume file not found: {path}"
        )

    extension = path.suffix.lower()

    extracted_text = ""

    # Extract text from PDF
    if extension == ".pdf":

        reader = PdfReader(str(path))

        pages_text = []

        for page in reader.pages:
            page_text = page.extract_text() or ""
            pages_text.append(page_text)

        extracted_text = "\n".join(pages_text)

    # Extract text from DOCX
    elif extension == ".docx":

        document = Document(str(path))

        paragraphs = [
            paragraph.text
            for paragraph in document.paragraphs
            if paragraph.text.strip()
        ]

        # Also extract text from tables
        table_text = []

        for table in document.tables:
            for row in table.rows:
                row_values = [
                    cell.text.strip()
                    for cell in row.cells
                    if cell.text.strip()
                ]

                if row_values:
                    table_text.append(" | ".join(row_values))

        extracted_text = "\n".join(
            paragraphs + table_text
        )

    else:
        raise ValueError(
            "Unsupported resume format. Use PDF or DOCX."
        )

    if not extracted_text.strip():
        raise ValueError(
            "No readable text found in the resume. "
            "The PDF may be scanned or image-based."
        )

    return extracted_text.strip()
