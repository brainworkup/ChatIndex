"""
Export pipeline for ChatIndex data.
Supports markdown, HTML, and DOCX formats.
"""

import logging
import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional
from app.config import EXPORT_DIR

logger = logging.getLogger(__name__)


def sanitize_text(text: str) -> str:
    """Sanitize text for export (remove special characters)."""
    if not isinstance(text, str):
        return str(text)
    # Replace problematic characters
    text = text.replace("\x00", "")
    text = text.replace("\r", "\n")
    return text


def export_markdown(
    documents: List[Dict[str, Any]],
    trees: List[Dict[str, Any]],
    chat_history: List[Dict[str, Any]],
    output_path: Optional[str] = None
) -> str:
    """
    Export data to Markdown format.

    Args:
        documents: List of document metadata
        trees: List of document trees
        chat_history: List of chat messages
        output_path: Optional custom output path

    Returns:
        Path to exported file
    """
    if output_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = EXPORT_DIR / f"export_{timestamp}.md"
    else:
        output_path = Path(output_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    content = []
    content.append("# ChatIndex Export\n")
    content.append(f"Generated: {datetime.now().isoformat()}\n")

    # Documents section
    content.append("## Documents\n")
    for doc in documents:
        content.append(f"### {sanitize_text(doc.get('filename', 'Unknown'))}\n")
        content.append(f"- ID: `{doc.get('doc_id', 'N/A')}`\n")
        content.append(f"- Uploaded: {doc.get('uploaded_at', 'N/A')}\n")

        if "metadata" in doc:
            metadata = doc["metadata"]
            if isinstance(metadata, dict):
                content.append(f"- Type: {metadata.get('type', 'N/A')}\n")
                for key, value in metadata.items():
                    if key != "type":
                        content.append(f"- {key}: {value}\n")
        content.append("\n")

    # Tree structures section
    if trees:
        content.append("## Document Trees\n")
        for tree in trees:
            if tree:
                content.append(f"### Tree Structure\n")
                content.append("```json\n")
                content.append(json.dumps(tree, indent=2)[:5000])  # Limit to 5000 chars
                content.append("\n```\n\n")

    # Chat history section
    if chat_history:
        content.append("## Chat History\n")
        for msg in chat_history:
            role = msg.get("role", "unknown").upper()
            msg_content = sanitize_text(msg.get("content", ""))
            timestamp = msg.get("timestamp", "N/A")
            content.append(f"**{role}** ({timestamp}):\n\n{msg_content}\n\n")

    # Write to file
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("".join(content))

    logger.info(f"Exported to markdown: {output_path}")
    return str(output_path)


def export_html(
    documents: List[Dict[str, Any]],
    trees: List[Dict[str, Any]],
    chat_history: List[Dict[str, Any]],
    output_path: Optional[str] = None
) -> str:
    """
    Export data to HTML format.

    Args:
        documents: List of document metadata
        trees: List of document trees
        chat_history: List of chat messages
        output_path: Optional custom output path

    Returns:
        Path to exported file
    """
    if output_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = EXPORT_DIR / f"export_{timestamp}.html"
    else:
        output_path = Path(output_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    html_content = []
    html_content.append("""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="UTF-8">
        <title>ChatIndex Export</title>
        <style>
            body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 20px; }
            h1 { color: #333; }
            h2 { color: #666; margin-top: 30px; }
            h3 { color: #999; }
            .document { background: #f5f5f5; padding: 15px; margin: 10px 0; border-radius: 5px; }
            .message { margin: 15px 0; padding: 10px; border-left: 3px solid #0066cc; }
            .user { background: #e3f2fd; }
            .assistant { background: #f3e5f5; }
            code { background: #f0f0f0; padding: 2px 5px; border-radius: 3px; }
            pre { background: #f0f0f0; padding: 10px; overflow-x: auto; }
            .timestamp { color: #999; font-size: 0.9em; }
        </style>
    </head>
    <body>
    """)

    html_content.append(f"<h1>ChatIndex Export</h1>")
    html_content.append(f"<p>Generated: {datetime.now().isoformat()}</p>")

    # Documents section
    html_content.append("<h2>Documents</h2>")
    for doc in documents:
        html_content.append('<div class="document">')
        html_content.append(f"<h3>{sanitize_text(doc.get('filename', 'Unknown'))}</h3>")
        html_content.append(f"<p><strong>ID:</strong> <code>{doc.get('doc_id', 'N/A')}</code></p>")
        html_content.append(f"<p><strong>Uploaded:</strong> {doc.get('uploaded_at', 'N/A')}</p>")

        if "metadata" in doc:
            metadata = doc["metadata"]
            if isinstance(metadata, dict):
                for key, value in metadata.items():
                    html_content.append(f"<p><strong>{key}:</strong> {value}</p>")

        html_content.append("</div>")

    # Chat history section
    if chat_history:
        html_content.append("<h2>Chat History</h2>")
        for msg in chat_history:
            role = msg.get("role", "unknown").lower()
            css_class = "user" if role == "user" else "assistant"
            msg_content = sanitize_text(msg.get("content", ""))
            timestamp = msg.get("timestamp", "N/A")

            html_content.append(f'<div class="message {css_class}">')
            html_content.append(f"<strong>{role.upper()}</strong>")
            html_content.append(f'<span class="timestamp"> ({timestamp})</span>')
            html_content.append(f"<p>{msg_content}</p>")
            html_content.append("</div>")

    html_content.append("""
    </body>
    </html>
    """)

    # Write to file
    with open(output_path, "w", encoding="utf-8") as f:
        f.write("".join(html_content))

    logger.info(f"Exported to HTML: {output_path}")
    return str(output_path)


def export_docx(
    documents: List[Dict[str, Any]],
    trees: List[Dict[str, Any]],
    chat_history: List[Dict[str, Any]],
    output_path: Optional[str] = None
) -> str:
    """
    Export data to DOCX format.

    Args:
        documents: List of document metadata
        trees: List of document trees
        chat_history: List of chat messages
        output_path: Optional custom output path

    Returns:
        Path to exported file
    """
    try:
        from docx import Document
        from docx.shared import Pt, RGBColor
    except ImportError:
        raise ImportError("python-docx not installed. Install with: pip install python-docx")

    if output_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = EXPORT_DIR / f"export_{timestamp}.docx"
    else:
        output_path = Path(output_path)

    output_path.parent.mkdir(parents=True, exist_ok=True)

    doc = Document()

    # Title
    doc.add_heading("ChatIndex Export", 0)
    doc.add_paragraph(f"Generated: {datetime.now().isoformat()}")

    # Documents section
    doc.add_heading("Documents", level=1)
    for document in documents:
        doc.add_heading(sanitize_text(document.get("filename", "Unknown")), level=2)
        doc.add_paragraph(f"ID: {document.get('doc_id', 'N/A')}")
        doc.add_paragraph(f"Uploaded: {document.get('uploaded_at', 'N/A')}")

        if "metadata" in document:
            metadata = document["metadata"]
            if isinstance(metadata, dict):
                for key, value in metadata.items():
                    doc.add_paragraph(f"{key}: {value}")

    # Chat history section
    if chat_history:
        doc.add_heading("Chat History", level=1)
        for msg in chat_history:
            role = msg.get("role", "unknown").upper()
            msg_content = sanitize_text(msg.get("content", ""))
            timestamp = msg.get("timestamp", "N/A")

            # Add role and timestamp as paragraph
            p = doc.add_paragraph()
            p.add_run(f"{role} ({timestamp})").bold = True
            # Add message content
            doc.add_paragraph(msg_content)

    doc.save(output_path)
    logger.info(f"Exported to DOCX: {output_path}")
    return str(output_path)


def export_data(
    documents: List[Dict[str, Any]],
    trees: List[Dict[str, Any]],
    chat_history: List[Dict[str, Any]],
    format_type: str = "markdown",
    output_path: Optional[str] = None
) -> str:
    """
    Export ChatIndex data in the specified format.

    Args:
        documents: List of document metadata
        trees: List of document trees
        chat_history: List of chat messages
        format_type: Export format ("markdown", "html", "docx")
        output_path: Optional custom output path

    Returns:
        Path to exported file

    Raises:
        ValueError: If format not supported
    """
    format_type = format_type.lower()

    if format_type == "markdown":
        return export_markdown(documents, trees, chat_history, output_path)
    elif format_type == "html":
        return export_html(documents, trees, chat_history, output_path)
    elif format_type == "docx":
        return export_docx(documents, trees, chat_history, output_path)
    else:
        raise ValueError(f"Unsupported export format: {format_type}")
