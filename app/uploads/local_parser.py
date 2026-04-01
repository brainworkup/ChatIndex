"""Local document parsing for non-PDF file types.

PageIndex's cloud API only accepts PDF files.  This module provides local
tree generation for CSV and Markdown (.md / .qmd) files, producing the same
JSON structure that the PageIndex API returns so the rest of the pipeline
(tree viewer, chat fallback, export) works transparently.

PageIndex tree node format::

    {
        "title": "Section Name",
        "node_id": "0001",        # zero-padded sequential id
        "page_index": 0,
        "text": "Full text content of this node...",
        "summary": "",            # empty for local; LLM can fill later
        "nodes": [ ... ]          # child nodes
    }
"""

from __future__ import annotations

import csv
import io
import re
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Node ID counter (zero-padded 4 digits like PageIndex uses)
# ---------------------------------------------------------------------------

_counter: int = 0


def _reset_counter() -> None:
    global _counter
    _counter = 0


def _next_id() -> str:
    global _counter
    _counter += 1
    return f"{_counter:04d}"


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def is_local_file(filename: str) -> bool:
    """Return True if this file type should be processed locally."""
    ext = Path(filename).suffix.lower()
    return ext in {".pdf", ".csv", ".md", ".qmd", ".markdown", ".txt"}


def parse_local_file(file_path: Path) -> dict[str, Any]:
    """Parse a local file into a PageIndex-compatible tree dict."""
    ext = file_path.suffix.lower()
    if ext == ".pdf":
        return parse_pdf(file_path)
    elif ext == ".csv":
        return parse_csv(file_path)
    elif ext in {".md", ".qmd", ".markdown"}:
        return parse_markdown(file_path)
    elif ext == ".txt":
        return parse_plaintext(file_path)
    else:
        raise ValueError(f"Unsupported local file type: {ext}")


def parse_pdf(file_path: Path) -> dict[str, Any]:
    """Parse a PDF locally into a PageIndex-compatible tree."""
    import fitz  # PyMuPDF

    _reset_counter()
    doc = fitz.open(str(file_path))

    root_id = _next_id()
    children: list[dict[str, Any]] = []
    page_summaries: list[str] = []

    for page_idx in range(len(doc)):
        page = doc.load_page(page_idx)
        text = page.get_text("text").strip()

        if not text:
            text = "(No extractable text on this page.)"

        preview = " ".join(text.split()[:40])
        page_summaries.append(f"Page {page_idx + 1}: {preview}")

        children.append(
            {
                "title": f"Page {page_idx + 1}",
                "node_id": _next_id(),
                "page_index": page_idx,
                "text": text,
                "summary": preview[:240],
                "nodes": [],
            }
        )

    doc.close()

    return {
        "title": file_path.stem,
        "node_id": root_id,
        "page_index": 0,
        "text": "\n".join(page_summaries[:10]),
        "summary": f"PDF with {len(children)} page(s).",
        "nodes": children,
    }


# ---------------------------------------------------------------------------
# CSV parser
# ---------------------------------------------------------------------------


def parse_csv(file_path: Path) -> dict[str, Any]:
    """Parse a CSV file into a hierarchical tree structure.

    Strategy:
    - Root node = filename (document title)
    - Attempts to detect a grouping column (e.g., "domain", "scale",
      "subtest", "category") to create a two-level hierarchy
    - If no grouping column is found, each row becomes a child of root
    - Full CSV content is stored as a markdown table in the root text
    """
    _reset_counter()
    content = file_path.read_text(encoding="utf-8-sig")  # handle BOM
    reader = csv.DictReader(io.StringIO(content))

    if reader.fieldnames is None:
        return _make_leaf(file_path.stem, "Empty CSV file — no headers found.")

    rows = list(reader)
    headers = list(reader.fieldnames)

    if not rows:
        return _make_leaf(file_path.stem, "Empty CSV file — no data rows.")

    # Build a markdown table of the full CSV for the root node text
    full_table = _csv_to_markdown_table(headers, rows)

    # Try to find a grouping column for hierarchical structure
    group_col = _detect_group_column(headers, rows)

    root_id = _next_id()

    if group_col:
        # Build grouped hierarchy
        children = _build_grouped_tree(headers, rows, group_col)
        return {
            "title": file_path.stem,
            "node_id": root_id,
            "page_index": 0,
            "text": f"Source: {file_path.name}\nColumns: {', '.join(headers)}\n\n{full_table}",
            "summary": f"CSV data with {len(rows)} rows grouped by {group_col}.",
            "nodes": children,
        }
    else:
        # Flat structure — each row is a child
        children = _build_flat_tree(headers, rows)
        return {
            "title": file_path.stem,
            "node_id": root_id,
            "page_index": 0,
            "text": f"Source: {file_path.name}\nColumns: {', '.join(headers)}\n\n{full_table}",
            "summary": f"CSV data with {len(rows)} rows across {len(headers)} columns.",
            "nodes": children,
        }


def _detect_group_column(headers: list[str], rows: list[dict]) -> str | None:
    """Heuristic: find a column suitable for grouping rows.

    Looks for columns named like 'domain', 'scale', 'category', 'subtest',
    'measure', 'test', 'section', 'area', 'group', 'type', 'index',
    'composite' — common in neuropsych score tables.

    Falls back to the first column with between 2 and 15 unique values
    (reasonable grouping cardinality).
    """
    # Priority names for neuropsych data
    priority_names = [
        "domain", "scale", "category", "subtest", "measure",
        "test", "section", "area", "group", "type", "index",
        "composite", "test_name", "test name", "broad",
        "narrow", "classification",
    ]

    headers_lower = {h.lower().strip(): h for h in headers}

    for name in priority_names:
        if name in headers_lower:
            col = headers_lower[name]
            unique_vals = {r.get(col, "").strip() for r in rows if r.get(col, "").strip()}
            if 2 <= len(unique_vals) <= 20:
                return col

    # Fallback: first column with reasonable cardinality
    for h in headers:
        unique_vals = {r.get(h, "").strip() for r in rows if r.get(h, "").strip()}
        if 2 <= len(unique_vals) <= 15 and len(unique_vals) < len(rows) * 0.8:
            return h

    return None


def _build_grouped_tree(
    headers: list[str], rows: list[dict], group_col: str
) -> list[dict[str, Any]]:
    """Build child nodes grouped by a column value."""
    from collections import OrderedDict

    groups: OrderedDict[str, list[dict]] = OrderedDict()
    for row in rows:
        key = row.get(group_col, "").strip() or "(ungrouped)"
        groups.setdefault(key, []).append(row)

    children = []
    other_cols = [h for h in headers if h != group_col]

    for group_name, group_rows in groups.items():
        child_id = _next_id()
        table = _csv_to_markdown_table(other_cols, group_rows)

        # Build per-row text for each item in the group
        row_items = []
        for row in group_rows:
            parts = [f"{k}: {row.get(k, '')}" for k in other_cols if row.get(k, "").strip()]
            row_items.append("; ".join(parts))
        detail_text = "\n".join(f"- {item}" for item in row_items) if row_items else ""

        children.append({
            "title": group_name,
            "node_id": child_id,
            "page_index": 0,
            "text": f"{table}\n\n{detail_text}".strip(),
            "summary": f"{len(group_rows)} item(s) in {group_name}.",
            "nodes": [],
        })

    return children


def _build_flat_tree(headers: list[str], rows: list[dict]) -> list[dict[str, Any]]:
    """Build child nodes — one per row (for CSVs without a natural grouping)."""
    children = []
    # Use first column as label if available
    label_col = headers[0] if headers else None

    for i, row in enumerate(rows):
        child_id = _next_id()
        label = row.get(label_col, f"Row {i + 1}") if label_col else f"Row {i + 1}"
        parts = [f"{k}: {row.get(k, '')}" for k in headers if row.get(k, "").strip()]
        text = "\n".join(parts)

        children.append({
            "title": str(label).strip() or f"Row {i + 1}",
            "node_id": child_id,
            "page_index": 0,
            "text": text,
            "summary": "",
            "nodes": [],
        })

    return children


def _csv_to_markdown_table(headers: list[str], rows: list[dict]) -> str:
    """Convert CSV rows to a markdown table string."""
    if not headers or not rows:
        return ""

    # Header row
    header_line = "| " + " | ".join(headers) + " |"
    sep_line = "| " + " | ".join("---" for _ in headers) + " |"

    # Data rows
    data_lines = []
    for row in rows:
        cells = [str(row.get(h, "")).replace("|", "\\|") for h in headers]
        data_lines.append("| " + " | ".join(cells) + " |")

    return "\n".join([header_line, sep_line] + data_lines)


# ---------------------------------------------------------------------------
# Markdown / QMD parser
# ---------------------------------------------------------------------------


def parse_markdown(file_path: Path) -> dict[str, Any]:
    """Parse a Markdown or Quarto (.qmd) file into a hierarchical tree.

    Splits on ATX headings (# through ######) and builds a nested structure
    matching the heading hierarchy.
    """
    _reset_counter()
    content = file_path.read_text(encoding="utf-8")

    # For .qmd files, strip YAML front matter
    if file_path.suffix.lower() == ".qmd":
        content = _strip_yaml_frontmatter(content)

    blocks = _split_markdown_by_headings(content)

    if not blocks:
        # No headings found — treat entire content as a single node
        return _make_leaf(file_path.stem, content.strip())

    # Build tree from heading blocks
    root_id = _next_id()

    # Determine document title from the first heading (or fallback to filename)
    doc_title = next((title for depth, title, _ in blocks if depth > 0), file_path.stem)

    # If there's text before the first heading, include it as root text
    root_text = ""
    child_blocks = blocks
    if blocks and blocks[0][0] == 0:
        root_text = blocks[0][2]
        child_blocks = blocks[1:]

    children = _build_markdown_tree(child_blocks)

    return {
        "title": doc_title,
        "node_id": root_id,
        "page_index": 0,
        "text": root_text,
        "summary": "",
        "nodes": children,
    }



def _strip_yaml_frontmatter(content: str) -> str:
    """Remove YAML front matter delimited by --- from Quarto files."""
    if content.startswith("---"):
        end = content.find("\n---", 3)
        if end != -1:
            return content[end + 4:].lstrip("\n")
    return content


def _split_markdown_by_headings(content: str) -> list[tuple[int, str, str]]:
    """Split markdown into (depth, title, body_text) blocks.

    depth=0 means preamble text before any heading.
    """
    heading_re = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)
    blocks: list[tuple[int, str, str]] = []

    # Find all heading positions
    matches = list(heading_re.finditer(content))

    if not matches:
        # No headings — return everything as depth-0 preamble
        text = content.strip()
        if text:
            return [(0, "Document", text)]
        return []

    # Preamble before first heading
    preamble = content[:matches[0].start()].strip()
    if preamble:
        blocks.append((0, "Preamble", preamble))

    for i, match in enumerate(matches):
        depth = len(match.group(1))
        title = match.group(2).strip()
        start = match.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(content)
        body = content[start:end].strip()
        blocks.append((depth, title, body))

    return blocks


def _build_markdown_tree(blocks: list[tuple[int, str, str]]) -> list[dict[str, Any]]:
    """Convert a flat list of (depth, title, text) blocks into a nested tree.

    Uses a stack-based approach to nest nodes according to heading depth.
    """
    if not blocks:
        return []

    # Create nodes
    nodes = []
    for depth, title, text in blocks:
        if depth == 0:
            continue  # skip preamble
        nodes.append({
            "title": title,
            "node_id": _next_id(),
            "page_index": 0,
            "text": text,
            "summary": "",
            "nodes": [],
            "_depth": depth,  # temporary, removed later
        })

    if not nodes:
        return []

    # Build hierarchy using a stack
    result: list[dict] = []
    stack: list[dict] = []  # (node, depth) pairs via _depth key

    for node in nodes:
        depth = node["_depth"]

        # Pop stack until we find a parent with lower depth
        while stack and stack[-1]["_depth"] >= depth:
            stack.pop()

        if stack:
            stack[-1]["nodes"].append(node)
        else:
            result.append(node)

        stack.append(node)

    # Clean up temporary _depth keys
    _remove_depth_keys(result)
    return result


def _remove_depth_keys(nodes: list[dict]) -> None:
    """Recursively remove the temporary _depth key from nodes."""
    for node in nodes:
        node.pop("_depth", None)
        _remove_depth_keys(node.get("nodes", []))


# ---------------------------------------------------------------------------
# Plain text parser
# ---------------------------------------------------------------------------


def parse_plaintext(file_path: Path) -> dict[str, Any]:
    """Parse a plain text file as a single-node tree."""
    _reset_counter()
    content = file_path.read_text(encoding="utf-8").strip()
    return _make_leaf(file_path.stem, content)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_leaf(title: str, text: str) -> dict[str, Any]:
    """Create a single leaf node tree."""
    return {
        "title": title,
        "node_id": _next_id(),
        "page_index": 0,
        "text": text,
        "summary": "",
        "nodes": [],
    }


def generate_local_doc_id(file_path: Path) -> str:
    """Generate a deterministic doc_id for a locally processed file.

    Uses ``local-`` prefix so the rest of the system can distinguish
    local docs from PageIndex cloud docs.
    """
    import hashlib
    h = hashlib.sha256(file_path.read_bytes()).hexdigest()[:12]
    return f"local-{h}"
