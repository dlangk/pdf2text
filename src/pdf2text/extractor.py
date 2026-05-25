"""PDF extraction using Docling."""

from pathlib import Path

from docling.document_converter import DocumentConverter


def extract_pdf(pdf_path: Path) -> str:
    """Extract text from a PDF file and return as markdown.

    Args:
        pdf_path: Path to the PDF file.

    Returns:
        Extracted content as markdown string.

    Raises:
        FileNotFoundError: If PDF file doesn't exist.
        RuntimeError: If extraction fails.
    """
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    try:
        converter = DocumentConverter()
        result = converter.convert(str(pdf_path))
        markdown = result.document.export_to_markdown()
        return markdown
    except Exception as e:
        raise RuntimeError(f"Extraction failed: {e}") from e
