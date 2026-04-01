"""Local document parsing for PDF, CSV, Markdown, QMD, TXT, JSON."""
from __future__ import annotations
import hashlib
import json
import re
from pathlib import Path
from typing import Optional


def generate_local_doc_id(file_path: Path) -> str:
    """Generate a local doc ID based on file SHA256 hash."""
    with open(file_path, "rb") as f:
        file_hash = hashlib.sha256(f.read()).hexdigest()[:12]
    return f"local-{file_hash}"


def parse_document(file_path: Path) -> dict:
    """
    Parse a document and return a PageIndex-compatible tree.
    Routes to the appropriate parser based on file extension.
    """
    suffix = file_path.suffix.lower()
    
    if suffix == ".pdf":
        return parse_pdf(file_path)
    elif suffix == ".csv":
        return parse_csv(file_path)
    elif suffix in (".md", ".qmd"):
        return parse_markdown(file_path)
    elif suffix == ".json":
        return parse_json(file_path)
    elif suffix == ".txt":
        return parse_plaintext(file_path)
    else:
        raise ValueError(f"Unsupported file type: {suffix}")


def parse_pdf(file_path: Path) -> dict:
    """Parse PDF using PyMuPDF (fitz), creating one node per page."""
    try:
        import fitz
    except ImportError:
        raise ImportError("PyMuPDF not installed. Install with: pip install PyMuPDF")
    
    doc = fitz.open(str(file_path))
    nodes = []
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text()
        
        node = {
            "title": f"Page {page_num + 1}",
            "node_id": f"{page_num + 1:04d}",
            "page_index": page_num,
            "text": text.strip(),
            "summary": "",
            "nodes": [],
        }
        nodes.append(node)
    
    doc.close()
    
    return {
        "title": file_path.stem,
        "node_id": "0000",
        "page_index": 0,
        "text": "",
        "summary": "",
        "nodes": nodes,
    }


def parse_csv(file_path: Path) -> dict:
    """
    Parse CSV with intelligent hierarchy detection.
    Detects grouping columns (domain, scale, subtest, etc.) for neuropsych data.
    """
    try:
        import csv
    except ImportError:
        raise ImportError("csv module not available")
    
    with open(file_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    
    if not rows:
        return {
            "title": file_path.stem,
            "node_id": "0000",
            "page_index": 0,
            "text": "Empty CSV",
            "summary": "",
            "nodes": [],
        }
    
    # Detect grouping columns (common in neuropsych data)
    potential_groupers = ["domain", "category", "scale", "subtest", "test", "section"]
    grouping_col = None
    
    for col in potential_groupers:
        if col in [h.lower() for h in rows[0].keys()]:
            grouping_col = col
            break
    
    nodes = []
    
    if grouping_col:
        # Group by the detected column
        groups = {}
        for row in rows:
            group_key = row.get(grouping_col, "Unknown")
            if group_key not in groups:
                groups[group_key] = []
            groups[group_key].append(row)
        
        for group_name, group_rows in sorted(groups.items()):
            row_texts = []
            for row in group_rows:
                row_texts.append(" | ".join(f"{k}: {v}" for k, v in row.items()))
            
            node = {
                "title": str(group_name),
                "node_id": f"{len(nodes) + 1:04d}",
                "page_index": 0,
                "text": "\n".join(row_texts),
                "summary": "",
                "nodes": [],
            }
            nodes.append(node)
    else:
        # No grouping, each row as text
        for idx, row in enumerate(rows):
            row_text = " | ".join(f"{k}: {v}" for k, v in row.items())
            node = {
                "title": f"Row {idx + 1}",
                "node_id": f"{idx + 1:04d}",
                "page_index": 0,
                "text": row_text,
                "summary": "",
                "nodes": [],
            }
            nodes.append(node)
    
    return {
        "title": file_path.stem,
        "node_id": "0000",
        "page_index": 0,
        "text": "",
        "summary": "",
        "nodes": nodes,
    }


def parse_markdown(file_path: Path) -> dict:
    """
    Parse Markdown, splitting by ATX headings (#, ##, ###, etc.)
    and building a nested tree structure.
    """
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()
    
    # Split by headings: match lines starting with # (ATX style)
    # Pattern: ^(#{1,6})\s+(.+)$
    lines = content.split("\n")
    
    sections = []
    current_section = None
    current_level = 0
    
    for line in lines:
        match = re.match(r"^(#{1,6})\s+(.+)$", line)
        if match:
            level = len(match.group(1))
            title = match.group(2).strip()
            
            if current_section and current_level == level - 1:
                # Subsection
                current_section["nodes"].append({
                    "title": title,
                    "node_id": f"{len(sections):04d}",
                    "page_index": 0,
                    "text": "",
                    "summary": "",
                    "nodes": [],
                })
            else:
                # New top-level section
                if current_section:
                    sections.append(current_section)
                current_section = {
                    "title": title,
                    "node_id": f"{len(sections):04d}",
                    "page_index": 0,
                    "text": "",
                    "summary": "",
                    "nodes": [],
                }
                current_level = level
        else:
            # Content line
            if current_section:
                if current_section["text"]:
                    current_section["text"] += "\n" + line
                else:
                    current_section["text"] = line
    
    if current_section:
        sections.append(current_section)
    
    if not sections:
        # No headings found, treat entire file as one node
        return {
            "title": file_path.stem,
            "node_id": "0000",
            "page_index": 0,
            "text": content,
            "summary": "",
            "nodes": [],
        }
    
    return {
        "title": file_path.stem,
        "node_id": "0000",
        "page_index": 0,
        "text": "",
        "summary": "",
        "nodes": sections,
    }


def parse_json(file_path: Path) -> dict:
    """Parse JSON file, treating it as a single text node."""
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    # Pretty-print for readability
    text = json.dumps(data, indent=2)
    
    return {
        "title": file_path.stem,
        "node_id": "0000",
        "page_index": 0,
        "text": text,
        "summary": "",
        "nodes": [],
    }


def parse_plaintext(file_path: Path) -> dict:
    """Parse plain text file as a single leaf node."""
    with open(file_path, "r", encoding="utf-8") as f:
        text = f.read()
    
    return {
        "title": file_path.stem,
        "node_id": "0000",
        "page_index": 0,
        "text": text,
        "summary": "",
        "nodes": [],
    }
