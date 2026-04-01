"""FastAPI REST API endpoints.

These ``/api`` routes allow programmatic access to the same functionality
exposed by the NiceGUI and Chainlit UIs — useful for testing, scripting,
or integrating with other tools (e.g., an R/Quarto pipeline).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app import config
from app import export as report_export
from app import patients as db
from app import service as pi

router = APIRouter(prefix="/api", tags=["api"])


# ---------------------------------------------------------------------------
# Request / Response models
# ---------------------------------------------------------------------------


class CreatePatientRequest(BaseModel):
    display_name: str
    patient_id: str | None = None


class ChatRequest(BaseModel):
    patient_id: str
    message: str
    system_prompt: str | None = None
    # Optional metadata filters — when set, only documents matching ALL
    # supplied fields are included in the retrieval step.
    instrument_name: str | None = None
    domain: str | None = None
    administration_date: str | None = None


class ExportRequest(BaseModel):
    patient_id: str
    fmt: str = "pdf"  # pdf, docx, html, qmd, json
    include_chat: bool = True
    include_trees: bool = True
    clinical_final: bool = False


class UploadDocumentResponse(BaseModel):
    doc_id: str
    filename: str
    metadata: dict[str, str] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    answer: str


# ---------------------------------------------------------------------------
# Patient endpoints
# ---------------------------------------------------------------------------


@router.post("/patients")
async def create_patient(req: CreatePatientRequest) -> dict[str, str]:
    pid = db.create_patient(req.display_name, req.patient_id)
    return {"patient_id": pid, "display_name": req.display_name}


@router.get("/patients")
async def list_patients() -> list[dict[str, Any]]:
    return db.list_patients()


@router.get("/patients/{patient_id}")
async def get_patient(patient_id: str) -> dict[str, Any]:
    patient = db.get_patient(patient_id)
    if not patient:
        raise HTTPException(404, "Patient not found")
    return patient


@router.delete("/patients/{patient_id}")
async def delete_patient(patient_id: str) -> dict[str, str]:
    db.delete_patient(patient_id)
    return {"status": "deleted"}


# ---------------------------------------------------------------------------
# Document endpoints
# ---------------------------------------------------------------------------


@router.post("/patients/{patient_id}/documents")
async def upload_document(
    patient_id: str,
    file: UploadFile = File(...),
    instrument_name: str | None = Form(None),
    domain: str | None = Form(None),
    administration_date: str | None = Form(None),
) -> UploadDocumentResponse:
    """Upload a document for a patient.

    Optional form fields attach metadata used for pre-filtering retrieval:

    - **instrument_name** — e.g. ``"WISC-V"``, ``"BASC-3"``, ``"BRIEF-2"``
    - **domain** — e.g. ``"cognitive"``, ``"behavioral"``, ``"executive"``
    - **administration_date** — ISO-8601 date string, e.g. ``"2024-01-15"``
    """
    patient = db.get_patient(patient_id)
    if not patient:
        raise HTTPException(404, "Patient not found")

    safe_name = Path(file.filename or "").name
    if not safe_name:
        raise HTTPException(400, "Filename is required")
    if not pi.is_supported_filename(safe_name):
        raise HTTPException(
            400,
            f"Unsupported file type for '{safe_name}'. "
            f"Supported types: {', '.join(config.SUPPORTED_EXTENSIONS)}",
        )

    # Save uploaded file
    dest = config.DATA_DIR / safe_name
    with open(dest, "wb") as f:
        content = await file.read()
        f.write(content)

    metadata = {
        k: v
        for k, v in {
            "instrument_name": instrument_name,
            "domain": domain,
            "administration_date": administration_date,
        }.items()
        if v is not None
    }

    try:
        doc_id = await pi.upload_document(patient_id, dest, metadata=metadata or None)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc
    return UploadDocumentResponse(doc_id=doc_id, filename=safe_name, metadata=metadata)


@router.get("/patients/{patient_id}/documents")
async def list_documents(patient_id: str) -> list[dict[str, Any]]:
    return db.get_patient_documents(patient_id)


@router.delete("/patients/{patient_id}/documents/{doc_id}")
async def delete_document(patient_id: str, doc_id: str) -> dict[str, Any]:
    patient = db.get_patient(patient_id)
    if not patient:
        raise HTTPException(404, "Patient not found")
    try:
        return await pi.delete_document(patient_id, doc_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc


@router.get("/patients/{patient_id}/documents/{doc_id}/tree")
async def get_tree(patient_id: str, doc_id: str) -> dict[str, Any]:
    tree = await pi.get_or_fetch_tree(patient_id, doc_id)
    if not tree:
        raise HTTPException(404, "Tree not found or not ready")
    return tree


@router.get("/patients/{patient_id}/documents/{doc_id}/tree/nicegui")
async def get_tree_nicegui(patient_id: str, doc_id: str) -> list[dict]:
    """Return tree in NiceGUI ui.tree format."""
    tree = await pi.get_or_fetch_tree(patient_id, doc_id)
    if not tree:
        raise HTTPException(404, "Tree not found or not ready")
    return pi.tree_to_nicegui_format(tree, doc_id)


# ---------------------------------------------------------------------------
# Page image endpoints
# ---------------------------------------------------------------------------


@router.get("/patients/{patient_id}/documents/{doc_id}/pages/{page_num}")
async def get_page_image(patient_id: str, doc_id: str, page_num: int):
    """Serve a rendered page image (JPEG). Renders lazily on first request."""
    patient = db.get_patient(patient_id)
    if not patient:
        raise HTTPException(404, "Patient not found")

    page_images = await pi.get_page_images(patient_id, doc_id)
    if not page_images:
        raise HTTPException(404, "Page images not available (not a PDF or file missing)")

    if page_num not in page_images:
        raise HTTPException(
            404, f"Page {page_num} not found (document has {len(page_images)} pages)"
        )

    return FileResponse(
        path=str(page_images[page_num]),
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/patients/{patient_id}/documents/{doc_id}/page-count")
async def get_page_count(patient_id: str, doc_id: str) -> dict[str, int]:
    """Return the page count for a document."""
    count = await pi.get_page_count(patient_id, doc_id)
    return {"page_count": count}


# ---------------------------------------------------------------------------
# Chat endpoint
# ---------------------------------------------------------------------------


@router.post("/chat")
async def chat(req: ChatRequest) -> ChatResponse:
    patient = db.get_patient(req.patient_id)
    if not patient:
        raise HTTPException(404, "Patient not found")

    try:
        answer = await pi.chat(
            patient_id=req.patient_id,
            user_message=req.message,
            system_prompt=req.system_prompt,
            instrument_name=req.instrument_name,
            domain=req.domain,
            administration_date=req.administration_date,
        )
    except RuntimeError as exc:
        # Provider/network failures (e.g., Ollama not running)
        raise HTTPException(502, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(500, f"Chat failed: {exc}") from exc

    return ChatResponse(answer=answer)


@router.get("/patients/{patient_id}/chat-history")
async def get_chat_history(patient_id: str, limit: int = 50) -> list[dict[str, Any]]:
    return db.get_chat_history(patient_id, limit=limit)


# ---------------------------------------------------------------------------
# Export endpoint
# ---------------------------------------------------------------------------


@router.get("/patients/{patient_id}/report-data")
async def get_report_data(
    patient_id: str,
    include_chat: bool = True,
    include_trees: bool = True,
    clinical_final: bool = False,
) -> dict[str, Any]:
    """Return the report data JSON for a patient.

    This is the same payload written to ``report-data.json`` alongside
    ``report.qmd`` during a QMD export.  Use this endpoint to retrieve the
    sidecar data file when rendering the report locally.

    Works for both new patients (with no documents yet) and existing patients.
    """
    patient = db.get_patient(patient_id)
    if not patient:
        raise HTTPException(404, "Patient not found")

    return report_export.collect_report_data(
        patient_id,
        include_chat=include_chat,
        include_trees=include_trees,
        clinical_final=clinical_final,
    )


@router.get("/patients/{patient_id}/report-data/download")
async def download_report_data(
    patient_id: str,
    include_chat: bool = True,
    include_trees: bool = True,
    clinical_final: bool = False,
) -> FileResponse:
    """Download ``report-data.json`` as a file for a patient.

    Generates and saves the sidecar data file used by ``report.qmd``
    (``params$data_file``).  Suitable for both new patients and existing
    patients — returns an empty ``qa_pairs`` / ``tree_summaries`` when no
    chat history or documents are present yet.

    Query parameters:
      - ``include_chat`` (bool, default ``true``) — include chat Q&A pairs
      - ``include_trees`` (bool, default ``true``) — include document tree summaries
      - ``clinical_final`` (bool, default ``false``) — curate report-ready sections
    """
    patient = db.get_patient(patient_id)
    if not patient:
        raise HTTPException(404, "Patient not found")

    path = await report_export.export_json(
        patient_id,
        include_chat=include_chat,
        include_trees=include_trees,
        clinical_final=clinical_final,
    )
    return FileResponse(
        path=str(path),
        media_type="application/json",
        filename=report_export.REPORT_DATA_FILENAME,
    )


@router.post("/export")
async def export_report(req: ExportRequest) -> dict[str, str]:
    patient = db.get_patient(req.patient_id)
    if not patient:
        raise HTTPException(404, "Patient not found")

    path = await report_export.generate_report(
        patient_id=req.patient_id,
        fmt=req.fmt,
        include_chat=req.include_chat,
        include_trees=req.include_trees,
        clinical_final=req.clinical_final,
    )
    return {"path": str(path), "filename": path.name}


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "version": "0.1.0"}
