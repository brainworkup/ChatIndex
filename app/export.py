"""Export pipeline for markdown, HTML, DOCX formats."""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from app.config import EXPORT_DIR
from app.database import list_documents, get_chat_history


def export_data(
    doc_ids: list[str],
    format: str,
    chat_history: Optional[list[dict]] = None,
) -> Path:
    """
    Main export entry point.
    Collects data and exports to the specified format.
    
    Args:
        doc_ids: List of document IDs to export
        format: Export format ('markdown', 'html', 'docx')
        chat_history: Optional pre-filtered chat history
        
    Returns:
        Path to the exported file
    """
    data = _collect_data(doc_ids, chat_history)
    
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    
    if format.lower() == "markdown":
        output_path = EXPORT_DIR / f"export_{timestamp}.md"
        return _export_markdown(data, output_path)
    elif format.lower() == "html":
        output_path = EXPORT_DIR / f"export_{timestamp}.html"
        return _export_html(data, output_path)
    elif format.lower() == "docx":
        output_path = EXPORT_DIR / f"export_{timestamp}.docx"
        return _export_docx(data, output_path)
    else:
        raise ValueError(f"Unsupported export format: {format}")


def _collect_data(doc_ids: list[str], chat_history: Optional[list[dict]] = None) -> dict:
    """Gather documents, trees, and chat history."""
    all_docs = list_documents()
    docs = [d for d in all_docs if d["doc_id"] in doc_ids]
    
    if chat_history is None:
        chat_history = get_chat_history()
    
    return {
        "documents": docs,
        "chat_history": chat_history,
        "export_date": datetime.utcnow().isoformat(),
    }


def _export_markdown(data: dict, output_path: Path) -> Path:
    """Export data to markdown format."""
    lines = []
    
    lines.append("# ChatIndex Export Report")
    lines.append("")
    lines.append(f"**Generated:** {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    lines.append("")
    
    # Document summaries
    if data["documents"]:
        lines.append("## Documents")
        lines.append("")
        
        for doc in data["documents"]:
            lines.append(f"### {doc['filename']}")
            lines.append("")
            
            if doc.get("description"):
                lines.append(f"**Description:** {doc['description']}")
                lines.append("")
            
            if doc.get("doc_metadata"):
                lines.append("**Metadata:**")
                for key, value in doc["doc_metadata"].items():
                    lines.append(f"- {key}: {value}")
                lines.append("")
            
            if doc.get("tree_json"):
                tree = doc["tree_json"]
                lines.append(_format_tree_as_markdown(tree))
                lines.append("")
    
    # Chat history
    if data["chat_history"]:
        lines.append("## Conversation")
        lines.append("")
        
        for msg in data["chat_history"]:
            role = msg["role"].upper()
            lines.append(f"**{role}:**")
            lines.append(f"> {msg['content']}")
            lines.append("")
            
            if msg.get("doc_ids"):
                sources = ", ".join(msg["doc_ids"])
                lines.append(f"*Sources: {sources}*")
                lines.append("")
    
    output_path.write_text("\n".join(lines), encoding="utf-8")
    return output_path


def _format_tree_as_markdown(tree: dict, level: int = 1) -> str:
    """Recursively format tree as markdown."""
    lines = []
    
    if tree.get("text"):
        lines.append("#" * (level + 1) + " " + tree.get("title", "Untitled"))
        lines.append("")
        lines.append(tree["text"])
        lines.append("")
    
    if tree.get("nodes"):
        for node in tree["nodes"]:
            lines.append(_format_tree_as_markdown(node, level + 1))
    
    return "\n".join(lines)


def _export_html(data: dict, output_path: Path) -> Path:
    """Export data to HTML format (styled, standalone)."""
    html = []
    
    html.append("""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ChatIndex Export</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #1a1a1a;
            color: #e0e0e0;
            line-height: 1.6;
            padding: 20px;
        }
        .container {
            max-width: 900px;
            margin: 0 auto;
            background: #2a2a2a;
            border-radius: 8px;
            padding: 40px;
            box-shadow: 0 4px 6px rgba(0, 0, 0, 0.3);
        }
        h1 {
            color: #4a9eff;
            margin-bottom: 10px;
            font-size: 2em;
        }
        h2 {
            color: #6bb6ff;
            margin-top: 30px;
            margin-bottom: 15px;
            font-size: 1.5em;
            border-bottom: 2px solid #4a9eff;
            padding-bottom: 8px;
        }
        h3 {
            color: #8ac9ff;
            margin-top: 20px;
            margin-bottom: 10px;
            font-size: 1.1em;
        }
        .meta {
            color: #999;
            font-size: 0.9em;
            margin-bottom: 30px;
        }
        .document {
            margin-bottom: 30px;
            border-left: 4px solid #4a9eff;
            padding-left: 15px;
        }
        .description {
            font-style: italic;
            color: #aaa;
            margin: 10px 0;
        }
        .metadata {
            background: #333;
            padding: 10px;
            border-radius: 4px;
            font-size: 0.9em;
            margin: 10px 0;
        }
        .metadata dt {
            color: #6bb6ff;
            font-weight: bold;
        }
        .metadata dd {
            margin-left: 20px;
            margin-bottom: 5px;
        }
        .chat-item {
            margin: 20px 0;
            padding: 15px;
            border-radius: 6px;
            background: #333;
        }
        .chat-role {
            color: #4a9eff;
            font-weight: bold;
            margin-bottom: 8px;
        }
        .chat-content {
            color: #e0e0e0;
            white-space: pre-wrap;
            word-wrap: break-word;
        }
        .sources {
            font-size: 0.85em;
            color: #999;
            margin-top: 8px;
            font-style: italic;
        }
        .tree-content {
            background: #1a1a1a;
            padding: 15px;
            border-radius: 4px;
            margin: 10px 0;
            font-family: 'Monaco', 'Menlo', monospace;
            font-size: 0.9em;
            overflow-x: auto;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>ChatIndex Export Report</h1>
        <div class="meta">Generated: """)
    
    html.append(datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"))
    html.append("</div>")
    
    # Documents
    if data["documents"]:
        html.append("<h2>Documents</h2>")
        for doc in data["documents"]:
            html.append(f'<div class="document">')
            html.append(f'<h3>{doc["filename"]}</h3>')
            
            if doc.get("description"):
                html.append(f'<div class="description">{doc["description"]}</div>')
            
            if doc.get("doc_metadata"):
                html.append('<div class="metadata"><dl>')
                for key, value in doc["doc_metadata"].items():
                    html.append(f'<dt>{key}</dt><dd>{value}</dd>')
                html.append('</dl></div>')
            
            if doc.get("tree_json"):
                tree_str = json.dumps(doc["tree_json"], indent=2)
                html.append(f'<div class="tree-content">{tree_str}</div>')
            
            html.append('</div>')
    
    # Chat history
    if data["chat_history"]:
        html.append("<h2>Conversation</h2>")
        for msg in data["chat_history"]:
            html.append('<div class="chat-item">')
            html.append(f'<div class="chat-role">{msg["role"].upper()}</div>')
            html.append(f'<div class="chat-content">{msg["content"]}</div>')
            
            if msg.get("doc_ids"):
                sources = ", ".join(msg["doc_ids"])
                html.append(f'<div class="sources">Sources: {sources}</div>')
            
            html.append('</div>')
    
    html.append("""    </div>
</body>
</html>""")
    
    output_path.write_text("\n".join(html), encoding="utf-8")
    return output_path


def _export_docx(data: dict, output_path: Path) -> Path:
    """Export data to DOCX format using python-docx."""
    try:
        from docx import Document
        from docx.shared import Pt, RGBColor, Inches
        from docx.enum.text import WD_ALIGN_PARAGRAPH
    except ImportError:
        raise ImportError("python-docx not installed. Install with: pip install python-docx")
    
    doc = Document()
    
    # Title
    title = doc.add_heading("ChatIndex Export Report", 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    # Metadata
    meta_para = doc.add_paragraph()
    meta_run = meta_para.add_run(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    meta_run.font.size = Pt(10)
    meta_run.font.color.rgb = RGBColor(128, 128, 128)
    
    # Documents
    if data["documents"]:
        doc.add_heading("Documents", 1)
        
        for document in data["documents"]:
            doc.add_heading(document["filename"], 2)
            
            if document.get("description"):
                doc.add_paragraph(document["description"], style="Normal")
            
            if document.get("doc_metadata"):
                doc.add_heading("Metadata", 3)
                for key, value in document["doc_metadata"].items():
                    doc.add_paragraph(f"{key}: {value}", style="List Bullet")
            
            if document.get("tree_json"):
                doc.add_heading("Content Structure", 3)
                tree_str = json.dumps(document["tree_json"], indent=2)
                code_para = doc.add_paragraph(tree_str, style="Normal")
                for run in code_para.runs:
                    run.font.name = "Courier New"
                    run.font.size = Pt(9)
    
    # Chat history
    if data["chat_history"]:
        doc.add_heading("Conversation", 1)
        
        for msg in data["chat_history"]:
            role = msg["role"].upper()
            heading = doc.add_heading(f"{role}", 3)
            
            doc.add_paragraph(msg["content"], style="Normal")
            
            if msg.get("doc_ids"):
                sources = ", ".join(msg["doc_ids"])
                sources_para = doc.add_paragraph(f"Sources: {sources}", style="Normal")
                for run in sources_para.runs:
                    run.font.italic = True
                    run.font.size = Pt(9)
    
    doc.save(str(output_path))
    return output_path
