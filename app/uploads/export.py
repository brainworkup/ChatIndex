"""Clinical report export — Quarto (.qmd) + Typst (.typ) pipeline.

Generates neuropsychological reports by:
  1. Collecting patient data (chat Q&A, document trees, metadata) into JSON
  2. Writing a parameterized Quarto document (.qmd)
  3. Rendering via ``quarto render`` with Typst as the PDF engine

All processing is local — no patient data leaves the machine.

Requirements on the host:
  - Quarto CLI (https://quarto.org/docs/get-started/)
  - Typst is bundled with Quarto >= 1.4, no separate install needed
  - Optionally, R + knitr if using R-based computation chunks
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app import config
from app import patients as db

# ---------------------------------------------------------------------------
# Data collection (shared across all export formats)
# ---------------------------------------------------------------------------


def collect_report_data(
    patient_id: str,
    include_chat: bool = True,
    include_trees: bool = True,
    clinical_final: bool = False,
) -> dict[str, Any]:
    """Gather all data needed for report generation."""
    patient = db.get_patient(patient_id) or {}
    documents = db.get_patient_documents(patient_id)
    chat_history = db.get_chat_history(patient_id, limit=200) if include_chat else []

    # Collect tree summaries
    tree_summaries: list[dict] = []
    if include_trees:
        for doc in documents:
            tree = db.get_tree(patient_id, doc["doc_id"])
            if tree:
                summaries = _extract_summaries(tree)
                tree_summaries.append(
                    {
                        "filename": doc["filename"],
                        "sections": summaries,
                    }
                )

    # Pair up Q&A from chat history
    qa_pairs: list[dict] = []
    i = 0
    while i < len(chat_history):
        if chat_history[i]["role"] == "user":
            question = chat_history[i]["content"]
            answer = (
                chat_history[i + 1]["content"]
                if i + 1 < len(chat_history) and chat_history[i + 1]["role"] == "assistant"
                else "(no answer)"
            )
            qa_pairs.append({"question": question, "answer": answer})
            i += 2
        else:
            i += 1

    if clinical_final:
        qa_pairs = _curate_qa_pairs(qa_pairs)

    return {
        "patient_name": patient.get("display_name", "Unknown"),
        "patient_id": patient_id,
        "report_date": datetime.now(timezone.utc).strftime("%B %d, %Y"),
        "num_documents": len(documents),
        "documents": [
            {
                "filename": d["filename"],
                "doc_id": d["doc_id"],
                "uploaded": d["uploaded_at"][:10],
            }
            for d in documents
        ],
        "qa_pairs": qa_pairs,
        "tree_summaries": tree_summaries,
        "clinical_final": clinical_final,
    }


def _extract_summaries(node: dict | list, depth: int = 0) -> list[dict]:
    """Recursively extract title + summary from tree nodes.

    Handles both dict nodes and list-of-nodes formats returned by PageIndex API.
    """
    results = []

    # Handle list format (array of nodes)
    if isinstance(node, list):
        for item in node:
            if isinstance(item, dict):
                results.extend(_extract_summaries(item, depth))
        return results

    # Handle dict format (single node)
    if not isinstance(node, dict):
        return results

    title = node.get("title", "")
    summary = node.get("summary", "")
    if title and (summary or depth == 0):
        results.append(
            {
                "title": title,
                "summary": summary or "(no summary)",
                "depth": depth,
            }
        )

    # Recurse into children (try both "nodes" and "children" keys)
    children = node.get("nodes", node.get("children", []))
    if isinstance(children, list):
        for child in children:
            results.extend(_extract_summaries(child, depth + 1))

    return results


# ---------------------------------------------------------------------------
# Content sanitization for Quarto / Typst
# ---------------------------------------------------------------------------

# Patterns in user-generated text that Quarto or Typst would interpret:
#   {{...}}         → Quarto shortcode delimiters (include, cite, embed, etc.)
#   {{< ... >}}     → Quarto shortcode
#   #cite(...)      → Typst bibliography function call
#   #ref(...)       → Typst cross-reference function call
_QUARTO_DOUBLE_BRACE_RE = re.compile(r"\{\{.+?\}\}")
_TYPST_FUNC_RE = re.compile(r"#(cite|ref|bibliography|include)\([^)]*\)")


def _sanitize_for_qmd(text: str) -> str:
    """Escape Quarto/Typst special syntax in user-generated content.

    Prevents chat messages containing template syntax, citation commands,
    or cross-references from being interpreted during rendering.

    Strategy: wrap dangerous tokens in backticks so Pandoc treats them as
    inline code (verbatim) rather than passing them to Typst as function calls.
    """
    # Pass 1 — neutralise Quarto double-brace shortcodes  {{...}} → `{{...}}`
    text = _QUARTO_DOUBLE_BRACE_RE.sub(lambda m: f"`{m.group()}`", text)

    # After pass 1, identify all backtick code spans so we can avoid
    # re-wrapping Typst calls that are already inside inline code.
    code_spans: list[tuple[int, int]] = []
    for m in re.finditer(r"(`+)([^`]*?)\1", text):
        code_spans.append((m.start(), m.end()))

    def _in_code_span(pos: int) -> bool:
        for start, end in code_spans:
            if start <= pos < end:
                return True
        return False

    # Pass 2 — neutralise bare Typst function calls (#cite, #ref, etc.),
    # but skip any matches that fall inside a backtick code span.
    def _wrap_if_bare(m: re.Match) -> str:
        pos = m.start()
        if _in_code_span(pos):
            # Already inside inline code; leave as-is.
            return m.group()
        return f"`{m.group()}`"

    text = _TYPST_FUNC_RE.sub(_wrap_if_bare, text)
    return text


def _question_heading(question: str, index: int, max_len: int = 120) -> str:
    """Produce a short heading for a Q&A question.

    Clinical prompts can be thousands of characters long; using the whole
    text as a ``## heading`` would produce a single enormous Typst line
    that is difficult to debug and may contain special syntax.  Instead,
    extract the first meaningful sentence / line and truncate.
    """
    # Take first line only (prompts usually start with a title/role line)
    first_line = question.split("\n", 1)[0].strip()
    # Strip leading markdown heading markers (# ## ###)
    first_line = re.sub(r"^#{1,4}\s*", "", first_line).strip()
    if len(first_line) > max_len:
        first_line = first_line[:max_len].rsplit(" ", 1)[0] + " …"
    return f"## Q{index}: {first_line}"


def _section_title_from_question(question: str, max_len: int = 90) -> str:
    """Build a section title from a question prompt."""
    first_line = question.split("\n", 1)[0].strip()
    first_line = re.sub(r"^#{1,4}\s*", "", first_line).strip()
    first_line = re.sub(r"^[Qq]\d+:\s*", "", first_line).strip()
    if len(first_line) > max_len:
        first_line = first_line[:max_len].rsplit(" ", 1)[0] + " …"
    return first_line or "Clinical Section"


_META_QUESTION_PATTERNS = (
    "create a .qmd quarto file",
    "i don't really like that summary",
    "can you try again",
    "if you want, i can convert",
    "if you want, i can tailor",
)


def _is_meta_question(question: str) -> bool:
    """Detect conversational/meta prompts that should be excluded."""
    q = question.strip()
    if not q:
        return True

    q_lower = re.sub(r"\s+", " ", q.lower())
    if q_lower in {"---", "..."}:
        return True

    if q.startswith("---\n") and "role & objective" in q_lower and "style guidelines" in q_lower:
        return True

    if q_lower.startswith(("yes, do this:", "yes do this:")):
        return True

    for pattern in _META_QUESTION_PATTERNS:
        if pattern in q_lower:
            return True
    return False


def _strip_conversational_scaffolding(answer: str) -> str:
    """Remove chat scaffolding around otherwise clinical content."""
    lines = answer.strip().splitlines()
    if not lines:
        return ""

    lead_in_re = re.compile(
        r"^\s*(yes\.|below is|sure\.|absolutely\.|here(?:'s| is)|i can)\b",
        re.IGNORECASE,
    )
    while lines and lead_in_re.match(lines[0]) and not lines[0].lstrip().startswith("#"):
        lines.pop(0)
        while lines and not lines[0].strip():
            lines.pop(0)

    trailing_re = re.compile(
        r"^\s*(if you want|if you paste|tell me what felt off|i can rewrite)\b",
        re.IGNORECASE,
    )
    while lines and trailing_re.match(lines[-1]):
        lines.pop()
        while lines and not lines[-1].strip():
            lines.pop()

    while lines and re.fullmatch(r"\s*-{3,}\s*", lines[-1]):
        lines.pop()

    return "\n".join(lines).strip()


def _extract_first_heading(markdown_text: str) -> tuple[str | None, str]:
    """Extract first markdown heading and return (heading, body_without_heading)."""
    lines = markdown_text.splitlines()
    heading_re = re.compile(r"^\s{0,3}#{1,3}\s+(.+?)\s*$")

    for idx, line in enumerate(lines):
        match = heading_re.match(line)
        if not match:
            continue
        title = match.group(1).strip()
        remaining = lines[:idx] + lines[idx + 1 :]
        body = "\n".join(remaining).strip()
        return title, body

    return None, markdown_text.strip()


def _looks_clinical_answer(answer: str) -> bool:
    """Conservative check for clinically meaningful answer text."""
    trimmed = answer.strip()
    if len(trimmed) < 120:
        return False

    lower = trimmed.lower()
    if "source:" in lower:
        return True
    if any(token in lower for token in ("%ile", "t=", "ss=", "scaled", "clinical")):
        return True
    if re.search(r"^\s{0,3}#{1,4}\s+", trimmed, flags=re.MULTILINE) and len(trimmed.split()) > 40:
        return True
    return False


def _curate_qa_pairs(qa_pairs: list[dict[str, str]]) -> list[dict[str, str]]:
    """Filter/clean Q&A into report-ready clinical sections."""
    curated: list[dict[str, str]] = []
    section_index: dict[str, int] = {}

    for qa in qa_pairs:
        question = qa.get("question", "")
        answer = qa.get("answer", "")

        if _is_meta_question(question):
            continue

        cleaned = _strip_conversational_scaffolding(answer)
        if not _looks_clinical_answer(cleaned):
            continue

        answer_heading, answer_body = _extract_first_heading(cleaned)
        section_title = answer_heading or _section_title_from_question(question)
        if not answer_body:
            answer_body = cleaned

        item = {
            "question": question,
            "answer": answer_body.strip(),
            "section_title": section_title,
        }

        # Keep one section per normalized title; latest answer wins.
        key = re.sub(r"[^a-z0-9]+", " ", section_title.lower()).strip()
        if key in section_index:
            curated[section_index[key]] = item
        else:
            section_index[key] = len(curated)
            curated.append(item)

    return curated


# ---------------------------------------------------------------------------
# Quarto + Typst rendering
# ---------------------------------------------------------------------------

#: Sidecar data filename used by ``report.qmd`` via ``params$data_file``.
REPORT_DATA_FILENAME = "report-data.json"


def _write_data_json(data: dict, work_dir: Path) -> Path:
    """Write the collected data to a JSON file for the .qmd to read."""
    json_path = work_dir / REPORT_DATA_FILENAME
    json_path.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    return json_path


def _write_qmd(data: dict, work_dir: Path) -> Path:
    """Generate a parameterised .qmd file that renders the report.

    The .qmd uses ``format: typst`` with a custom Typst template for
    professional neuropsych report styling.  Data is read from a
    sidecar JSON file so the .qmd stays clean and editable.
    """
    qmd_path = work_dir / "report.qmd"
    patient_name = data["patient_name"]
    report_date = data["report_date"]
    num_docs = data["num_documents"]
    clinical_final = bool(data.get("clinical_final", False))

    lines: list[str] = []

    # --- YAML front matter ---
    # Typography standards applied across all output formats:
    #   PDF: Typst template (Equity A body / Source Sans 3 headings)
    #   HTML: CSS custom properties for font stacks
    #   DOCX: Pandoc mainfont/sansfont for Word styling
    lines.append("---")
    lines.append('title: "Neuropsychological Assessment Report"')
    lines.append(f'subtitle: "{patient_name}"')
    lines.append(f'date: "{report_date}"')
    lines.append('author: "BrainWorkup Neuropsychology, LLC"')
    lines.append("mainfont: Equity A")
    lines.append("sansfont: Source Sans 3")
    lines.append("fontsize: 11.5pt")
    lines.append("linestretch: 1.35")
    lines.append("format:")
    lines.append("  typst:")
    lines.append("    margin:")
    lines.append("      x: 1in")
    lines.append("      y: 1in")
    lines.append("    mainfont: Equity A")
    lines.append("    sansfont: Source Sans 3")
    lines.append("    fontsize: 11.5pt")
    lines.append("  pdf:")
    lines.append("    pdf-engine: xelatex")
    lines.append("  docx:")
    lines.append("    reference-doc: default")
    lines.append("    mainfont: Equity A")
    lines.append("    sansfont: Source Sans 3")
    lines.append("    fontsize: 12pt")
    lines.append("  html:")
    lines.append("    theme: cosmo")
    lines.append("    toc: true")
    lines.append("    mainfont: Equity A, Source Serif 4, Georgia, serif")
    lines.append("    fontsize: 12pt")
    lines.append("    linestretch: 1.35")
    lines.append("    css: |")
    lines.append("      h1, h2, h3, h4, h5, h6 {")
    lines.append("        font-family: 'Source Sans 3', 'Source Sans Pro', 'Inter', sans-serif;")
    lines.append("      }")
    lines.append("      table {")
    lines.append("        font-family: 'Source Sans 3', 'Source Sans Pro', 'Inter', sans-serif;")
    lines.append("        font-size: 0.85em;")
    lines.append("      }")
    lines.append("      th {")
    lines.append("        font-weight: bold;")
    lines.append("        background-color: #f0f0f0;")
    lines.append("      }")
    lines.append("params:")
    lines.append(f'  data_file: "{REPORT_DATA_FILENAME}"')
    lines.append("execute:")
    lines.append("  echo: false")
    lines.append("  warning: false")
    lines.append("  message: false")
    lines.append("knitr:")
    lines.append("  opts_chunk:")
    lines.append("    echo: false")
    lines.append("---")
    lines.append("")

    # --- Setup chunk: read JSON data in R ---
    lines.append("```{r}")
    lines.append("#| label: setup")
    lines.append("#| include: false")
    lines.append("")
    lines.append("library(jsonlite)")
    lines.append("library(knitr)")
    lines.append("")
    lines.append("report <- fromJSON(params$data_file, simplifyVector = TRUE)")
    lines.append("```")
    lines.append("")

    # --- Patient information ---
    lines.append("# Patient Information")
    lines.append("")
    lines.append(f"- **Patient:** {patient_name}")
    lines.append(f"- **Report Date:** {report_date}")
    lines.append(f"- **Documents Analyzed:** {num_docs}")
    lines.append("")

    # --- Source documents table ---
    if data["documents"]:
        lines.append("# Source Documents")
        lines.append("")
        lines.append("```{r}")
        lines.append("#| label: tbl-documents")
        lines.append('#| tbl-cap: "Documents analyzed in this report"')
        lines.append("")
        lines.append("docs_df <- report$documents")
        lines.append("if (!is.null(docs_df) && nrow(docs_df) > 0) {")
        lines.append("  kable(")
        lines.append("    docs_df,")
        lines.append('    col.names = c("Filename", "Doc ID", "Uploaded"),')
        lines.append('    align = c("l", "l", "c")')
        lines.append("  )")
        lines.append("}")
        lines.append("```")
        lines.append("")

    # --- Tree summaries ---
    if data["tree_summaries"]:
        lines.append("# Document Summaries")
        lines.append("")
        for ts in data["tree_summaries"]:
            lines.append(f"## {ts['filename']}")
            lines.append("")
            for section in ts["sections"]:
                indent = "  " * section["depth"]
                title = _sanitize_for_qmd(section["title"])
                summary = _sanitize_for_qmd(section["summary"])
                if section["depth"] == 0:
                    lines.append(f"**{title}**")
                else:
                    lines.append(f"{indent}- **{title}:** {summary}")
            lines.append("")

    # --- Q&A section ---
    if data["qa_pairs"]:
        lines.append("# Clinical Summary" if clinical_final else "# Clinical Q&A")
        lines.append("")
        if clinical_final:
            lines.append(
                "Curated sections synthesized from clinically relevant "
                "question-and-answer exchanges."
            )
        else:
            lines.append(
                "The following questions were asked during the clinical review "
                "and answered by the RAG system using the source documents."
            )
        lines.append("")

        for i, qa in enumerate(data["qa_pairs"], 1):
            question = _sanitize_for_qmd(qa["question"])
            answer = _sanitize_for_qmd(qa["answer"])

            if clinical_final:
                raw_title = qa.get("section_title", _section_title_from_question(question))
                section_title = _sanitize_for_qmd(raw_title)
                lines.append(f"## {section_title}")
                lines.append("")
                lines.append(answer.strip())
                lines.append("")
                continue

            # Short heading (long prompts get truncated)
            lines.append(_question_heading(question, i))
            lines.append("")

            # If the question is longer than the heading, show the full text
            # in a collapsible Quarto callout so the reader can see the original prompt.
            full_q = question.replace("\n", " ").strip()
            if len(full_q) > 140:
                lines.append("::: {.callout-tip collapse='true' title='Full prompt'}")
                lines.append("")
                lines.append(question.strip())
                lines.append("")
                lines.append(":::")
                lines.append("")

            lines.append(answer)
            lines.append("")

    # --- Footer ---
    lines.append("---")
    lines.append("")
    lines.append("::: {.callout-note appearance='minimal'}")
    lines.append("Report generated by PageIndex Neuropsych RAG — BrainWorkup Neuropsychology, LLC")
    lines.append(":::")

    qmd_path.write_text("\n".join(lines), encoding="utf-8")
    return qmd_path


def _write_typst_template(work_dir: Path) -> Path:
    """Write the Typst partial template for Quarto's typst format.

    This is a Quarto "template-partial" that customises the Typst output.
    The template uses Quarto's built-in Typst variables ($title$, $body$, etc.)
    so it integrates seamlessly with the .qmd front matter.
    """
    typ_path = work_dir / "typst-template.typ"

    # Check if user has a custom template in the templates dir
    user_template = config.TEMPLATE_DIR / "typst-template.typ"
    if user_template.exists():
        shutil.copy2(user_template, typ_path)
        return typ_path

    # Otherwise write the default template
    typ_path.write_text(_DEFAULT_TYPST_TEMPLATE, encoding="utf-8")
    return typ_path


async def render_quarto(
    patient_id: str,
    fmt: str = "pdf",
    include_chat: bool = True,
    include_trees: bool = True,
    clinical_final: bool = False,
) -> Path:
    """Full pipeline: collect data → write .qmd + .json + .typ → quarto render.

    Parameters
    ----------
    fmt : str
        Output format — ``"pdf"`` (via Typst), ``"typst"`` (raw Typst source),
        ``"html"``, or ``"docx"`` (Quarto renders all of these).
    """
    data = collect_report_data(
        patient_id,
        include_chat=include_chat,
        include_trees=include_trees,
        clinical_final=clinical_final,
    )

    # Working directory for this render
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    work_dir = config.EXPORT_DIR / f"render_{patient_id}_{ts}"
    work_dir.mkdir(parents=True, exist_ok=True)

    # Write all files into working directory
    _write_data_json(data, work_dir)
    qmd_path = _write_qmd(data, work_dir)

    # Quarto output format
    if fmt in ("pdf", "typst"):
        quarto_fmt = "typst"
    elif fmt in ("html", "docx"):
        quarto_fmt = fmt
    else:
        quarto_fmt = "typst"

    # Render (use relative path to avoid issues with absolute paths)
    result = subprocess.run(
        ["quarto", "render", "report.qmd", "--to", quarto_fmt],
        cwd=str(work_dir),
        capture_output=True,
        text=True,
        timeout=120,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"quarto render failed (exit {result.returncode}):\n"
            f"STDOUT: {result.stdout}\n"
            f"STDERR: {result.stderr}"
        )

    # Find rendered output
    ext_map = {"typst": ".pdf", "html": ".html", "docx": ".docx"}
    expected_ext = ext_map.get(quarto_fmt, ".pdf")
    rendered = qmd_path.with_suffix(expected_ext)

    if not rendered.exists():
        candidates = sorted(work_dir.glob("report.*"))
        rendered = next(
            (c for c in candidates if c.suffix in (".pdf", ".html", ".docx")),
            None,
        )
        if rendered is None:
            raise FileNotFoundError(
                f"Rendered output not found in {work_dir}.\n"
                f"Quarto stdout: {result.stdout}\n"
                f"Quarto stderr: {result.stderr}"
            )

    # Copy to final export location
    final_name = f"report_{patient_id}_{ts}{rendered.suffix}"
    final_path = config.EXPORT_DIR / final_name
    shutil.copy2(rendered, final_path)

    return final_path


# ---------------------------------------------------------------------------
# Standalone .qmd export (for manual editing in Positron/RStudio/VS Code)
# ---------------------------------------------------------------------------


async def export_json(
    patient_id: str,
    include_chat: bool = True,
    include_trees: bool = True,
    clinical_final: bool = False,
) -> Path:
    """Export just the ``report-data.json`` sidecar file — no Quarto required.

    Returns the path to the JSON file.  Works for both new patients (with no
    documents or chat history yet) and existing patients.  The file can be
    placed next to any ``report.qmd`` and rendered with::

        quarto render report.qmd

    or loaded directly in R / Python for custom processing.
    """
    data = collect_report_data(
        patient_id,
        include_chat=include_chat,
        include_trees=include_trees,
        clinical_final=clinical_final,
    )
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    work_dir = config.EXPORT_DIR / f"json_{patient_id}_{ts}"
    work_dir.mkdir(parents=True, exist_ok=True)
    return _write_data_json(data, work_dir)


async def export_qmd(
    patient_id: str,
    include_chat: bool = True,
    include_trees: bool = True,
    clinical_final: bool = False,
) -> Path:
    """Export editable .qmd + data JSON + Typst template without rendering.

    Returns the path to the .qmd file.  Open the containing folder in
    Positron or RStudio and run ``quarto render report.qmd`` when ready.
    """
    data = collect_report_data(
        patient_id,
        include_chat=include_chat,
        include_trees=include_trees,
        clinical_final=clinical_final,
    )
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    work_dir = config.EXPORT_DIR / f"qmd_{patient_id}_{ts}"
    work_dir.mkdir(parents=True, exist_ok=True)

    _write_data_json(data, work_dir)
    qmd_path = _write_qmd(data, work_dir)

    return qmd_path


# ---------------------------------------------------------------------------
# Unified entry point (called by the UI and REST API)
# ---------------------------------------------------------------------------


async def generate_report(
    patient_id: str,
    fmt: str = "pdf",
    include_chat: bool = True,
    include_trees: bool = True,
    clinical_final: bool = False,
) -> Path:
    """Generate a clinical report in the requested format.

    Supported formats:
      - ``"pdf"``   — Quarto → Typst → PDF  (default, best quality)
      - ``"docx"``  — Quarto → Word
      - ``"html"``  — Quarto → HTML
      - ``"typst"`` — Quarto → Typst → PDF (same as pdf)
      - ``"qmd"``   — editable .qmd + JSON + .typ (no render)
      - ``"json"``  — ``report-data.json`` only (no Quarto required)
    """
    if fmt == "json":
        return await export_json(
            patient_id,
            include_chat=include_chat,
            include_trees=include_trees,
            clinical_final=clinical_final,
        )

    if fmt == "qmd":
        return await export_qmd(
            patient_id,
            include_chat=include_chat,
            include_trees=include_trees,
            clinical_final=clinical_final,
        )

    return await render_quarto(
        patient_id,
        fmt=fmt,
        include_chat=include_chat,
        include_trees=include_trees,
        clinical_final=clinical_final,
    )


# ---------------------------------------------------------------------------
# Default Typst template partial
# ---------------------------------------------------------------------------

_DEFAULT_TYPST_TEMPLATE = r"""
// Typst template partial for Quarto neuropsych reports
// Typography standards: TYPOGRAPHY_STANDARDS.md
// Fonts: Equity A (body), Source Sans 3 (headings/tables)
// Fallbacks: Source Serif 4 (body), Inter (headings)
// Place your own version at templates/typst-template.typ to override.

// Page setup — US Letter, 1in margins, professional header/footer
#set page(
  paper: "us-letter",
  margin: (x: 1in, y: 1in),
  // Running header on pages 2+ (page 1 reserved for letterhead)
  header: context {
    if counter(page).get().first() > 1 [
      #set text(font: "Source Sans 3", size: 8pt, fill: gray)
      #smallcaps[CONFIDENTIAL]
      #h(1fr)
      #counter(page).display("1 of 1", both: true)
      #v(2pt)
      #line(length: 100%, stroke: 0.5pt + gray)
    ]
  },
  // Footer on pages 2+
  footer: context {
    if counter(page).get().first() > 1 [
      #set text(font: "Source Sans 3", size: 8pt, fill: gray)
      BrainWorkup Neuropsychology, LLC
      #h(1fr)
      CONFIDENTIAL
    ]
  },
)

// ---------------------------------------------------------------------------
// Body typography
// ---------------------------------------------------------------------------
// Primary: Equity A (professional serif for clinical documentation)
// Fallback: Source Serif 4 if Equity A unavailable
#set text(
  font: ("Equity A", "Source Serif 4", "Libertinus Serif"),
  size: 12pt,
  lang: "en",
  region: "US",
)

#set par(
  justify: true,
  leading: 0.65em,
  spacing: 0.65em,
)

// ---------------------------------------------------------------------------
// Heading hierarchy — Source Sans 3 (humanist sans-serif)
// ---------------------------------------------------------------------------
#show heading: set text(
  font: ("Source Sans 3", "Inter", "Source Sans Pro"),
  fill: rgb("#1a1a1a"),
)

// Level 1 — Report sections (14pt bold, navy underline)
#show heading.where(level: 1): it => {
  v(1.5em)
  set text(size: 14pt, weight: "bold")
  block(below: 8pt)[#it.body]
  line(length: 100%, stroke: 0.5pt + rgb("#1a365d"))
  v(4pt)
}

// Level 2 — Subsections (13pt bold)
#show heading.where(level: 2): it => {
  v(1em)
  set text(size: 13pt, weight: "bold")
  block(below: 6pt)[#it.body]
}

// Level 3 — Topic headers (12pt bold)
#show heading.where(level: 3): it => {
  v(0.8em)
  set text(size: 12pt, weight: "bold")
  block(below: 4pt)[#it.body]
}

// Level 4+ — Run-in clinical sections (12pt bold italic, flows into paragraph)
#show heading: it => {
  if it.level > 3 {
    parbreak()
    text(12pt, weight: "bold", style: "italic", it.body + [: ])
  } else {
    it
  }
}

// ---------------------------------------------------------------------------
// Tables — Source Sans 3 for numerical clarity
// ---------------------------------------------------------------------------
#show table: set text(
  font: ("Source Sans 3", "Inter", "Source Sans Pro"),
  size: 9pt,
)

#set table(
  // Header: 1pt solid black bottom; rows: 0.5pt light gray
  stroke: (x, y) => if y == 0 {
    (bottom: 1pt + black)
  } else {
    (bottom: 0.5pt + luma(200))
  },
  inset: 8pt,
  // Header row: light gray background
  fill: (x, y) => if y == 0 { luma(240) },
)

// ---------------------------------------------------------------------------
// Special blocks (clinical notes, validity statements)
// ---------------------------------------------------------------------------
#show quote: it => {
  block(
    fill: luma(245),
    inset: 12pt,
    radius: 4pt,
    width: 100%,
  )[#it.body]
}

// Strong emphasis — navy for clinical authority
#show strong: set text(fill: rgb("#1a365d"))

// ---------------------------------------------------------------------------
// Quarto body injection point
// ---------------------------------------------------------------------------
#show: body => {
  body
}
"""
