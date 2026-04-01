"""
Local document parser for multiple file types.
Produces PageIndex-compatible tree dictionaries.
"""

import hashlib
import json
import logging
import re
from pathlib import Path
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


def generate_local_doc_id(filename: str, file_hash: str) -> str:
    """
    Generate a unique local document ID.

    Args:
        filename: Original filename
        file_hash: Hash of file content

    Returns:
        Unique document ID
    """
    # Use first 8 chars of hash + filename without extension
    base_name = Path(filename).stem
    short_hash = file_hash[:8]
    return f"doc_{short_hash}_{base_name}"


def calculate_file_hash(file_path: str) -> str:
    """Calculate SHA256 hash of a file."""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def parse_pdf(file_path: str) -> Dict[str, Any]:
    """
    Parse PDF file using PyMuPDF.

    Args:
        file_path: Path to PDF file

    Returns:
        PageIndex-compatible tree dict
    """
    try:
        import fitz
    except ImportError:
        raise ImportError("PyMuPDF not installed. Install with: pip install PyMuPDF")

    try:
        doc = fitz.open(file_path)
        filename = Path(file_path).name

        pages = []
        full_text = ""

        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text()
            full_text += text + "\n"

            pages.append({
                "page_number": page_num + 1,
                "text": text[:1000]  # Store first 1000 chars per page
            })

        doc.close()

        # Generate node_id
        file_hash = calculate_file_hash(file_path)
        node_id = generate_local_doc_id(filename, file_hash)

        return {
            "title": filename,
            "node_id": node_id,
            "page_index": 0,
            "text": full_text[:5000],  # First 5000 chars as summary
            "summary": full_text[:500],  # First 500 chars as summary
            "pages": pages,
            "nodes": [],
            "metadata": {
                "type": "pdf",
                "total_pages": len(doc),
                "file_hash": file_hash
            }
        }

    except Exception as e:
        logger.error(f"Failed to parse PDF {file_path}: {e}")
        raise


def parse_csv(file_path: str) -> Dict[str, Any]:
    """
    Parse CSV file.

    Args:
        file_path: Path to CSV file

    Returns:
        PageIndex-compatible tree dict
    """
    try:
        import csv
    except ImportError:
        raise ImportError("csv module not available")

    try:
        filename = Path(file_path).name
        file_hash = calculate_file_hash(file_path)
        node_id = generate_local_doc_id(filename, file_hash)

        rows = []
        with open(file_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for i, row in enumerate(reader):
                rows.append(row)
                if i > 100:  # Limit to first 100 rows for preview
                    break

        # Create summary
        summary = f"CSV file with {len(rows)} rows. "
        if rows:
            summary += f"Columns: {', '.join(rows[0].keys())}"

        full_text = json.dumps(rows[:50], indent=2)  # First 50 rows as JSON

        return {
            "title": filename,
            "node_id": node_id,
            "page_index": 0,
            "text": full_text,
            "summary": summary,
            "nodes": [],
            "metadata": {
                "type": "csv",
                "row_count": len(rows),
                "file_hash": file_hash
            }
        }

    except Exception as e:
        logger.error(f"Failed to parse CSV {file_path}: {e}")
        raise


def parse_markdown(file_path: str) -> Dict[str, Any]:
    """
    Parse Markdown file.

    Args:
        file_path: Path to Markdown file

    Returns:
        PageIndex-compatible tree dict
    """
    try:
        filename = Path(file_path).name
        file_hash = calculate_file_hash(file_path)
        node_id = generate_local_doc_id(filename, file_hash)

        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()

        # Extract headings as sections
        heading_pattern = r"^(#+)\s+(.+)$"
        headings = re.findall(heading_pattern, content, re.MULTILINE)

        summary = content[:500]
        if headings:
            summary = f"Markdown document with {len(headings)} sections. "
            summary += f"Sections: {', '.join(h[1] for h in headings[:5])}"

        return {
            "title": filename,
            "node_id": node_id,
            "page_index": 0,
            "text": content,
            "summary": summary,
            "nodes": [],
            "metadata": {
                "type": "markdown",
                "heading_count": len(headings),
                "file_hash": file_hash
            }
        }

    except Exception as e:
        logger.error(f"Failed to parse Markdown {file_path}: {e}")
        raise


def parse_qmd(file_path: str) -> Dict[str, Any]:
    """
    Parse Quarto Markdown file.

    Args:
        file_path: Path to QMD file

    Returns:
        PageIndex-compatible tree dict
    """
    try:
        filename = Path(file_path).name
        file_hash = calculate_file_hash(file_path)
        node_id = generate_local_doc_id(filename, file_hash)

        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()

        # Extract YAML frontmatter
        yaml_match = re.match(r"^---\n(.*?)\n---", content, re.DOTALL)
        yaml_content = yaml_match.group(1) if yaml_match else ""

        summary = content[:500]
        if yaml_content:
            summary = f"Quarto document. YAML: {yaml_content[:200]}"

        return {
            "title": filename,
            "node_id": node_id,
            "page_index": 0,
            "text": content,
            "summary": summary,
            "nodes": [],
            "metadata": {
                "type": "qmd",
                "has_yaml": bool(yaml_match),
                "file_hash": file_hash
            }
        }

    except Exception as e:
        logger.error(f"Failed to parse QMD {file_path}: {e}")
        raise


def parse_plaintext(file_path: str) -> Dict[str, Any]:
    """
    Parse plaintext file.

    Args:
        file_path: Path to text file

    Returns:
        PageIndex-compatible tree dict
    """
    try:
        filename = Path(file_path).name
        file_hash = calculate_file_hash(file_path)
        node_id = generate_local_doc_id(filename, file_hash)

        with open(file_path, "r", encoding="utf-8") as f:
            content = f.read()

        summary = content[:500]
        line_count = len(content.split("\n"))

        return {
            "title": filename,
            "node_id": node_id,
            "page_index": 0,
            "text": content,
            "summary": summary,
            "nodes": [],
            "metadata": {
                "type": "plaintext",
                "line_count": line_count,
                "file_hash": file_hash
            }
        }

    except Exception as e:
        logger.error(f"Failed to parse plaintext {file_path}: {e}")
        raise


def parse_json(file_path: str) -> Dict[str, Any]:
    """
    Parse JSON file.

    Args:
        file_path: Path to JSON file

    Returns:
        PageIndex-compatible tree dict
    """
    try:
        filename = Path(file_path).name
        file_hash = calculate_file_hash(file_path)
        node_id = generate_local_doc_id(filename, file_hash)

        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        # Pretty print for display
        text = json.dumps(data, indent=2)
        summary = text[:500]

        return {
            "title": filename,
            "node_id": node_id,
            "page_index": 0,
            "text": text,
            "summary": summary,
            "nodes": [],
            "metadata": {
                "type": "json",
                "is_array": isinstance(data, list),
                "file_hash": file_hash
            }
        }

    except Exception as e:
        logger.error(f"Failed to parse JSON {file_path}: {e}")
        raise


def parse_document(file_path: str) -> Dict[str, Any]:
    """
    Parse document based on file extension.

    Args:
        file_path: Path to document file

    Returns:
        PageIndex-compatible tree dict

    Raises:
        ValueError: If file type not supported
    """
    path = Path(file_path)
    suffix = path.suffix.lower()

    logger.info(f"Parsing document: {path.name} ({suffix})")

    if suffix == ".pdf":
        return parse_pdf(file_path)
    elif suffix == ".csv":
        return parse_csv(file_path)
    elif suffix == ".md":
        return parse_markdown(file_path)
    elif suffix == ".qmd":
        return parse_qmd(file_path)
    elif suffix == ".txt":
        return parse_plaintext(file_path)
    elif suffix == ".json":
        return parse_json(file_path)
    else:
        raise ValueError(f"Unsupported file type: {suffix}")
