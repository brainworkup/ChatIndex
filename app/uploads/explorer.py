"""NiceGUI document explorer — tree visualization, node inspector, file upload.

This module defines the ``/app`` pages of the UI:
  - Patient selector / creator
  - Document upload with processing status
  - Interactive tree outline with collapsible nodes
  - Node inspector panel (text, summary, breadcrumb)
  - Export trigger
"""

from __future__ import annotations

import asyncio
import logging
import re

from nicegui import app, ui
from nicegui.events import MultiUploadEventArguments, UploadEventArguments

from app import config
from app import export as report_export
from app import patients as db
from app import service as pi
from app.components import (
    chat_bubble,
    confirm_dialog,
    copy_text_with_fallback,
    document_row,
    empty_state,
    export_format_card,
    ghost_button,
    info_callout,
    page_header,
    patient_card,
    primary_button,
    section_card,
    status_badge,
    status_indicator,
    thinking_indicator,
)
from app.theme import setup_page

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# State helpers — stored per browser tab using NiceGUI's app.storage
# ---------------------------------------------------------------------------


def _state() -> dict:
    """Return the per-tab storage dict."""
    return app.storage.tab


# ---------------------------------------------------------------------------
# UI Pages
# ---------------------------------------------------------------------------


def register_pages() -> None:
    """Register all NiceGUI page routes."""

    # ------------------------------------------------------------------
    # Landing / patient selector
    # ------------------------------------------------------------------
    @ui.page("/app")
    async def index_page():
        setup_page()

        # Header
        page_header(
            "PageIndex",
            subtitle="Neuropsychological RAG Platform",
        )

        with ui.column().classes("w-full max-w-5xl mx-auto px-6 py-8 gap-8"):
            # Two-column layout
            with ui.row().classes("w-full gap-8 items-start"):
                # --- Left: patient list ---
                with ui.column().classes("flex-grow gap-4").style("flex: 3;"):
                    ui.label("Patient Records").classes("text-2xl font-bold pi-serif").style(
                        "color: var(--pi-navy-800);"
                    )
                    ui.label(
                        "Select a patient to review documents and chat, or create a new record."
                    ).classes("text-sm").style("color: var(--pi-slate-500);")

                    patients = db.list_patients()
                    if not patients:
                        empty_state(
                            "folder_open",
                            "No patients yet",
                            "Create your first patient record to begin "
                            "uploading documents and chatting.",
                        )
                    else:
                        patient_list_container = ui.column().classes("w-full gap-2")

                        async def render_patient_list():
                            """Re-render the patient list."""
                            patient_list_container.clear()
                            with patient_list_container:
                                pts = db.list_patients()
                                if not pts:
                                    empty_state(
                                        "folder_open",
                                        "No patients yet",
                                        "Create your first patient record to begin "
                                        "uploading documents and chatting.",
                                    )
                                else:
                                    for pt in pts:
                                        doc_count = len(db.get_patient_documents(pt["patient_id"]))

                                        async def make_delete_handler(
                                            patient_id: str, patient_name: str
                                        ):
                                            async def delete_handler():
                                                result = await confirm_dialog(
                                                    f"Delete patient '{patient_name}'?",
                                                    "This will permanently delete all documents, "
                                                    "chat history, and data for this patient. "
                                                    "This action cannot be undone.",
                                                )
                                                if result:
                                                    db.delete_patient(patient_id)
                                                    ui.notify(f"Deleted patient: {patient_name}")
                                                    await render_patient_list()

                                            return delete_handler

                                        patient_card(
                                            pt,
                                            doc_count=doc_count,
                                            on_delete=await make_delete_handler(
                                                pt["patient_id"], pt["display_name"]
                                            ),
                                        )

                        await render_patient_list()

                # --- Right: new patient form ---
                with ui.column().classes("gap-4").style("flex: 2; min-width: 280px;"):
                    with section_card("New Patient", icon="person_add"):
                        name_input = (
                            ui.input("Patient display name")
                            .classes("w-full")
                            .props("outlined dense")
                        )

                        async def on_create():
                            name = name_input.value.strip()
                            if not name:
                                ui.notify("Enter a name", type="warning")
                                return
                            pid = db.create_patient(name)
                            ui.notify(f"Created patient: {name}")
                            ui.navigate.to(f"/app/patient/{pid}")

                        primary_button(
                            "Create Patient",
                            on_click=on_create,
                            icon="add",
                        )

    # ------------------------------------------------------------------
    # Patient workspace — upload, tree, chat, export
    # ------------------------------------------------------------------
    @ui.page("/app/patient/{patient_id}")
    async def patient_page(patient_id: str):
        patient = db.get_patient(patient_id)
        if not patient:
            setup_page()
            ui.label("Patient not found.").classes("text-red-500 text-xl p-8")
            return

        setup_page()

        # --- Header ---
        page_header(
            patient["display_name"],
            back_link="/app",
            back_label="Patients",
            right_content=lambda: primary_button(
                "Open Chat",
                on_click=lambda: ui.navigate.to(f"/app/chat/{patient_id}"),
                icon="chat",
            ),
        )

        # --- Tabs ---
        with (
            ui.tabs()
            .classes("w-full")
            .style("border-bottom: 1px solid var(--pi-slate-200);") as tabs
        ):
            upload_tab = ui.tab("Upload Documents").props("icon=cloud_upload")
            tree_tab = ui.tab("Document Trees").props("icon=account_tree")
            export_tab = ui.tab("Export Report").props("icon=description")

        with (
            ui.tab_panels(tabs, value=upload_tab)
            .classes("w-full max-w-6xl mx-auto")
            .props("animated swipeable=false")
        ):
            # ========== Upload tab ==========
            with ui.tab_panel(upload_tab):
                await _upload_panel(patient_id)

            # ========== Tree tab ==========
            with ui.tab_panel(tree_tab):
                await _tree_panel(patient_id)

            # ========== Export tab ==========
            with ui.tab_panel(export_tab):
                await _export_panel(patient_id)

    # ------------------------------------------------------------------
    # Chat page
    # ------------------------------------------------------------------
    @ui.page("/app/chat/{patient_id}")
    async def chat_page(patient_id: str):
        patient = db.get_patient(patient_id)
        if not patient:
            setup_page()
            ui.label("Patient not found.").classes("text-red-500 text-xl p-8")
            return

        setup_page()

        # Header
        page_header(
            f"Chat — {patient['display_name']}",
            back_link=f"/app/patient/{patient_id}",
            back_label="Workspace",
        )

        with (
            ui.column()
            .classes("w-full max-w-3xl mx-auto px-6 py-6 gap-4")
            .style("height: calc(100vh - 80px);")
        ):
            # Chat log
            chat_log = (
                ui.column()
                .classes("w-full gap-3 flex-grow overflow-y-auto p-4 pi-scroll rounded-lg")
                .style("background: var(--pi-slate-50); border: 1px solid var(--pi-slate-200);")
            )

            # Load history
            history = db.get_chat_history(patient_id, limit=50)
            for msg in history:
                _render_message(chat_log, msg["role"], msg["content"])

            # Input area
            with (
                ui.row()
                .classes("w-full gap-2 items-end")
                .style("border-top: 1px solid var(--pi-slate-200); padding-top: 12px;")
            ):
                msg_input = (
                    ui.textarea(placeholder="Ask about this patient's assessment data...")
                    .classes("flex-grow")
                    .props("outlined autogrow rows=2 dense")
                )

                async def send():
                    text = msg_input.value.strip()
                    if not text:
                        return
                    msg_input.value = ""
                    _render_message(chat_log, "user", text)

                    # Show thinking indicator
                    with chat_log:
                        thinking = thinking_indicator()

                    answer = await pi.chat(
                        patient_id,
                        text,
                        system_prompt=(
                            "You are a clinical neuropsychology assistant. "
                            "Answer questions about the patient's neuropsychological "
                            "assessment data. Be precise, cite sources, and present "
                            "test scores clearly when relevant."
                        ),
                    )
                    chat_log.remove(thinking)
                    _render_message(chat_log, "assistant", answer)

                async def send_from_keyboard(_=None):
                    await send()

                # Keyboard shortcuts:
                # - Enter sends
                # - Cmd+Enter / Ctrl+Enter also send
                # - Shift+Enter keeps newline behavior
                msg_input.on("keydown.enter.exact.prevent", send_from_keyboard)
                msg_input.on("keydown.enter.meta.prevent", send_from_keyboard)
                msg_input.on("keydown.enter.ctrl.prevent", send_from_keyboard)

                ui.button(icon="send", on_click=send).classes("pi-transition").style(
                    "background-color: var(--pi-navy-800) !important; "
                    "color: white !important; "
                    "border-radius: var(--pi-radius-sm); "
                    "width: 44px; height: 44px;"
                ).props("unelevated")


# ---------------------------------------------------------------------------
# Panel builders
# ---------------------------------------------------------------------------


async def _upload_panel(patient_id: str) -> None:
    """File upload panel with drag-and-drop and processing status."""
    with ui.column().classes("w-full gap-5 p-4"):
        with section_card("Upload Documents", icon="cloud_upload"):
            info_callout(
                "PDF files are processed via PageIndex cloud API. "
                "CSV and Markdown (.md/.qmd) files are parsed locally. "
                "Trees are generated instantly.",
                variant="info",
                icon="info",
            )

            status_column = ui.column().classes("w-full gap-2 mt-2")

            async def handle_upload(
                e: UploadEventArguments | MultiUploadEventArguments,
            ):
                files = e.files if isinstance(e, MultiUploadEventArguments) else [e.file]

                for file_info in files:
                    name = file_info.name
                    content = await file_info.read()

                    if content is None or len(content) == 0:
                        continue

                    # Save to data dir
                    dest = config.DATA_DIR / name
                    dest.write_bytes(content)

                    with status_column:
                        si = status_indicator(f"Uploading {name}...", state="processing")
                        progress = (
                            ui.linear_progress(value=0)
                            .classes("w-full")
                            .props("instant-feedback color=primary")
                        )

                    try:
                        doc_id = await pi.upload_document(patient_id, dest)
                        status_column.remove(si)
                        status_column.remove(progress)
                        with status_column:
                            si = status_indicator(
                                f"{name} uploaded — waiting for tree...",
                                state="processing",
                            )
                            progress = (
                                ui.linear_progress(value=0, show_value=False)
                                .classes("w-full")
                                .props("indeterminate color=primary")
                            )

                        ready = await pi.poll_tree_ready(patient_id, doc_id, timeout=300)
                        status_column.remove(si)
                        status_column.remove(progress)
                        if ready:
                            await pi.fetch_tree(patient_id, doc_id)
                            with status_column:
                                status_indicator(
                                    f"{name} — tree ready! Switch to Document Trees tab.",
                                    state="success",
                                )
                        else:
                            with status_column:
                                status_indicator(
                                    f"{name} — still processing (check back later)",
                                    state="processing",
                                )
                    except Exception as exc:
                        status_column.remove(si)
                        status_column.remove(progress)
                        with status_column:
                            status_indicator(f"{name} — error: {exc}", state="error")

            ui.upload(
                label="Drop files here or click to upload",
                multiple=True,
                on_upload=handle_upload,
            ).classes("w-full mt-2").props(f'accept="{",".join(config.SUPPORTED_EXTENSIONS)}"')

        # Show existing documents
        docs = db.get_patient_documents(patient_id)
        if docs:
            with section_card("Uploaded Documents", icon="folder_open"):
                info_callout(
                    "Deleting a document also clears this patient's "
                    "chat history to avoid stale RAG context.",
                    variant="warning",
                )

                removal_status = ui.column().classes("w-full gap-2 mt-2")

                for doc in docs:

                    async def on_remove_click(_, d=doc) -> None:
                        confirmed = await confirm_dialog(
                            "Delete document?",
                            f'Remove "{d["filename"]}" from this patient and PageIndex?',
                            warning="This also clears this patient's chat history.",
                        )
                        if not confirmed:
                            return
                        with removal_status:
                            si = status_indicator(
                                f"Removing {d['filename']}...",
                                state="processing",
                            )
                        try:
                            await pi.delete_document(patient_id, d["doc_id"])
                            removal_status.remove(si)
                            with removal_status:
                                status_indicator(
                                    f"Removed {d['filename']}",
                                    state="success",
                                )
                            ui.notify(
                                "Document removed. Chat history cleared.",
                                type="positive",
                            )
                            ui.navigate.to(f"/app/patient/{patient_id}")
                        except Exception as exc:
                            removal_status.remove(si)
                            with removal_status:
                                status_indicator(
                                    f"Failed to remove {d['filename']}: {exc}",
                                    state="error",
                                )
                            ui.notify(
                                f"Failed to remove document: {exc}",
                                type="negative",
                            )

                    document_row(doc, on_remove=on_remove_click)


async def _tree_panel(patient_id: str) -> None:
    """Interactive tree explorer with node inspector."""
    docs = db.get_patient_documents(patient_id)

    if not docs:
        with ui.column().classes("w-full p-4"):
            empty_state(
                "account_tree",
                "No documents uploaded yet",
                "Upload documents in the Upload tab to see their tree structures here.",
            )
        return

    with ui.splitter(value=35).classes("w-full").style("height: calc(100vh - 200px);") as splitter:
        # --- Left: tree navigator ---
        with splitter.before:
            with ui.column().classes("w-full h-full overflow-y-auto p-3 pi-scroll gap-4"):
                ui.label("Documents").classes("text-sm font-semibold pi-serif").style(
                    "color: var(--pi-navy-800);"
                )

                # Search/filter
                ui.input(placeholder="Filter nodes...").classes("w-full").props(
                    "outlined dense"
                ).style("margin-bottom: 8px;")

                trees_container = ui.column().classes("w-full gap-4")

        # --- Right: tabbed inspector + page viewer ---
        with splitter.after:
            with ui.column().classes("w-full h-full").style("background: white;"):
                with (
                    ui.tabs()
                    .classes("w-full")
                    .style("border-bottom: 1px solid var(--pi-slate-200);") as right_tabs
                ):
                    inspector_tab = ui.tab("Inspector").props("icon=info no-caps")
                    page_view_tab = ui.tab("Page View").props("icon=picture_as_pdf no-caps")

                with (
                    ui.tab_panels(right_tabs, value=inspector_tab)
                    .classes("w-full")
                    .style("flex: 1; overflow: hidden;")
                    .props("animated swipeable=false")
                ):
                    # ====== Inspector tab (existing) ======
                    with ui.tab_panel(inspector_tab).classes("h-full"):
                        with ui.column().classes("w-full h-full overflow-y-auto p-5 pi-scroll"):
                            inspector_title = (
                                ui.label("Select a node")
                                .classes("text-xl font-bold pi-serif")
                                .style("color: var(--pi-slate-400);")
                            )
                            inspector_breadcrumb = (
                                ui.label("").classes("text-xs").style("color: var(--pi-slate-400);")
                            )

                            # Metadata chips row
                            inspector_meta = ui.row().classes("gap-2 mt-2").style("display: none;")
                            with inspector_meta:
                                inspector_node_id_badge = (
                                    ui.label("")
                                    .classes("text-xs pi-mono px-2 py-0.5 rounded")
                                    .style(
                                        "background: var(--pi-slate-100); "
                                        "color: var(--pi-slate-600);"
                                    )
                                )
                                inspector_page_badge = (
                                    ui.label("")
                                    .classes("text-xs px-2 py-0.5 rounded")
                                    .style(
                                        "background: var(--pi-navy-50); color: var(--pi-navy-800);"
                                    )
                                )

                            ui.separator().classes("my-3")

                            # Summary section
                            inspector_summary_label = (
                                ui.label("Summary")
                                .classes("text-xs font-medium uppercase tracking-wide")
                                .style("color: var(--pi-slate-400); display: none;")
                            )
                            inspector_summary = (
                                ui.label("")
                                .classes("text-sm italic")
                                .style("color: var(--pi-slate-600);")
                            )

                            # Content section
                            inspector_content_label = (
                                ui.label("Content")
                                .classes("text-xs font-medium uppercase tracking-wide mt-4")
                                .style("color: var(--pi-slate-400); display: none;")
                            )
                            inspector_text = ui.markdown("").classes("w-full")

                            # Empty state (shown initially)
                            inspector_empty = ui.column().classes("w-full mt-8")
                            with inspector_empty:
                                empty_state(
                                    "touch_app",
                                    "Select a node",
                                    "Click a node in the tree to view its content and summary.",
                                )

                    # ====== Page View tab (NEW) ======
                    with ui.tab_panel(page_view_tab).classes("h-full"):
                        with ui.column().classes("w-full h-full"):
                            # Navigation bar
                            with (
                                ui.row()
                                .classes("w-full items-center justify-between px-4 py-2")
                                .style(
                                    "border-bottom: 1px solid var(--pi-slate-200); flex-shrink: 0;"
                                )
                            ):
                                page_prev_btn = (
                                    ui.button(
                                        icon="chevron_left",
                                        on_click=lambda: None,
                                    )
                                    .props("flat dense round")
                                    .style("color: var(--pi-slate-500);")
                                )
                                page_indicator = (
                                    ui.label("No page selected")
                                    .classes("text-sm font-medium")
                                    .style("color: var(--pi-slate-600);")
                                )
                                page_next_btn = (
                                    ui.button(
                                        icon="chevron_right",
                                        on_click=lambda: None,
                                    )
                                    .props("flat dense round")
                                    .style("color: var(--pi-slate-500);")
                                )

                            # Page image display
                            with (
                                ui.column()
                                .classes(
                                    "w-full flex-grow overflow-y-auto items-center p-4 pi-scroll"
                                )
                                .style("flex: 1;")
                            ):
                                page_image = (
                                    ui.image("")
                                    .classes("w-full rounded shadow-md")
                                    .style("max-width: 100%; display: none; cursor: pointer;")
                                )
                                page_empty = ui.column().classes("w-full mt-8")
                                with page_empty:
                                    empty_state(
                                        "picture_as_pdf",
                                        "No page to display",
                                        "Select a node with a page reference to view the PDF page.",
                                    )

                    # Fullscreen dialog for page images
                    with ui.dialog().props("maximized") as fullscreen_dialog:
                        with (
                            ui.card()
                            .classes("w-full h-full items-center justify-center")
                            .style("background: rgba(0,0,0,0.9); cursor: pointer;")
                        ):
                            fullscreen_image = ui.image("").style(
                                "max-width: 95vw; max-height: 95vh; object-fit: contain;"
                            )
                        fullscreen_dialog.on("click", lambda: fullscreen_dialog.close())

    # --- Page viewer state & handlers ---
    _pv = {
        "page": 0,
        "total": 0,
        "doc_id": "",
        "patient_id": patient_id,
    }

    async def _show_page(page_num: int) -> None:
        if page_num < 1 or page_num > _pv["total"]:
            return
        _pv["page"] = page_num
        url = f"/api/patients/{_pv['patient_id']}/documents/{_pv['doc_id']}/pages/{page_num}"
        page_image.set_source(url)
        page_image.style("max-width: 100%; display: block; cursor: pointer;")
        page_empty.set_visibility(False)
        page_indicator.text = f"Page {page_num} of {_pv['total']}"
        page_prev_btn.set_enabled(page_num > 1)
        page_next_btn.set_enabled(page_num < _pv["total"])

    async def _on_prev():
        if _pv["page"] > 1:
            await _show_page(_pv["page"] - 1)

    async def _on_next():
        if _pv["page"] < _pv["total"]:
            await _show_page(_pv["page"] + 1)

    page_prev_btn.on("click", _on_prev)
    page_next_btn.on("click", _on_next)

    def _open_fullscreen():
        if _pv["page"] > 0:
            url = f"/api/patients/{_pv['patient_id']}/documents/{_pv['doc_id']}/pages/{_pv['page']}"
            fullscreen_image.set_source(url)
            fullscreen_dialog.open()

    page_image.on("click", _open_fullscreen)

    # --- Build trees ---
    node_lookup: dict[str, dict] = {}

    def _index_nodes(nodes: list[dict]) -> None:
        for n in nodes:
            node_lookup[n["id"]] = n
            _index_nodes(n.get("children", []))

    for doc in docs:
        tree = await pi.get_or_fetch_tree(patient_id, doc["doc_id"])
        if not tree:
            continue

        tree_data = pi.tree_to_nicegui_format(tree, doc["doc_id"])
        _index_nodes(tree_data)

        with trees_container:

            async def on_remove_click(_, d=doc) -> None:
                confirmed = await confirm_dialog(
                    "Delete document?",
                    f'Remove "{d["filename"]}" from this patient and PageIndex?',
                    warning="This also clears this patient's chat history.",
                )
                if not confirmed:
                    return
                try:
                    await pi.delete_document(patient_id, d["doc_id"])
                    ui.notify(
                        "Document removed. Chat history cleared.",
                        type="positive",
                    )
                    ui.navigate.to(f"/app/patient/{patient_id}")
                except Exception as exc:
                    ui.notify(
                        f"Failed to remove document: {exc}",
                        type="negative",
                    )

            with (
                ui.row()
                .classes("w-full items-center justify-between gap-2 px-2 py-1 rounded")
                .style("background: var(--pi-slate-50); border: 1px solid var(--pi-slate-100);")
            ):
                with ui.row().classes("items-center gap-2"):
                    ui.icon("description").style("color: var(--pi-slate-400); font-size: 18px;")
                    ui.label(doc["filename"]).classes("text-sm font-medium").style(
                        "color: var(--pi-slate-700);"
                    )
                    status_badge(
                        "Ready" if doc.get("tree_ready") else "Processing",
                        "success" if doc.get("tree_ready") else "processing",
                    )
                ghost_button(
                    icon="delete_outline",
                    on_click=on_remove_click,
                    tooltip="Remove document",
                ).style("color: var(--pi-danger-600) !important;")

            def on_select(e, doc_id=doc["doc_id"], doc_info=doc):
                node_id = e.value
                node = node_lookup.get(node_id)
                if node:
                    # Show inspector content, hide empty state
                    inspector_empty.set_visibility(False)
                    inspector_title.text = node["label"]
                    inspector_title.style("color: var(--pi-slate-900);")

                    nid = node.get("_node_id", "")
                    inspector_breadcrumb.text = f"Node: {nid}"

                    # Metadata chips
                    inspector_meta.style("display: flex;")
                    inspector_node_id_badge.text = nid
                    page = node.get("_page")
                    if page is not None:
                        inspector_page_badge.text = f"Page {int(page) + 1}"
                        inspector_page_badge.set_visibility(True)
                    else:
                        inspector_page_badge.set_visibility(False)

                    # Summary
                    summary = node.get("_summary", "")
                    if summary:
                        inspector_summary_label.style("color: var(--pi-slate-400); display: block;")
                        inspector_summary.text = summary
                    else:
                        inspector_summary_label.style("display: none;")
                        inspector_summary.text = ""

                    # Content
                    text_content = node.get("_text", "")
                    if text_content:
                        inspector_content_label.style("color: var(--pi-slate-400); display: block;")
                        inspector_text.content = text_content
                    else:
                        inspector_content_label.style("display: none;")
                        inspector_text.content = "*No text content*"

                    # Update page viewer
                    _pv["doc_id"] = doc_id

                    async def _update_page_view():
                        try:
                            # Determine if the source document is a PDF
                            is_pdf = doc_info.get("filename", "").lower().endswith(".pdf")

                            if not is_pdf:
                                # Non-PDF docs (CSV, MD, etc.) have no page images
                                page_image.style("display: none;")
                                page_empty.set_visibility(True)
                                page_indicator.text = "Page view is for PDF documents"
                                return

                            # Fetch page count for this PDF (will log diagnostics)
                            total = await pi.get_page_count(patient_id, doc_id)
                            _pv["total"] = total

                            if total <= 0:
                                page_image.style("display: none;")
                                page_empty.set_visibility(True)
                                page_indicator.text = "No pages rendered — check terminal log"
                                return

                            # Determine which page to show:
                            # page_index from PageIndex is 0-based; our viewer is 1-based
                            if page is not None:
                                target_page = int(page) + 1  # convert 0-based → 1-based
                            else:
                                target_page = 1  # default to first page for PDF nodes

                            # Clamp to valid range
                            target_page = max(1, min(target_page, total))
                            await _show_page(target_page)

                        except ImportError as exc:
                            logger.exception("PAGE VIEW ERROR: %s", exc)
                            page_image.style("display: none;")
                            page_empty.set_visibility(True)
                            page_indicator.text = "PyMuPDF not installed (pip install pymupdf)"
                        except Exception as exc:
                            logger.exception(
                                "PAGE VIEW ERROR: %s: %s",
                                type(exc).__name__,
                                exc,
                            )
                            page_image.style("display: none;")
                            page_empty.set_visibility(True)
                            page_indicator.text = f"Error: {type(exc).__name__}"

                    asyncio.ensure_future(_update_page_view())

            ui.tree(
                tree_data,
                label_key="label",
                children_key="children",
                node_key="id",
                on_select=on_select,
            ).classes("w-full")


async def _export_panel(patient_id: str) -> None:
    """Report export panel with format selection cards."""
    patient = db.get_patient(patient_id)

    docs = db.get_patient_documents(patient_id)
    chat_history = db.get_chat_history(patient_id, limit=1)

    with ui.column().classes("w-full gap-5 p-4"):
        with section_card("Export Report", icon="description"):
            ui.label(
                f"Generate a clinical report for "
                f"{patient['display_name']} "
                "with document summaries and chat Q&A."
            ).classes("text-sm").style("color: var(--pi-slate-500);")

            # Data availability
            with ui.row().classes("gap-4 mt-3"):
                status_indicator(
                    f"{len(docs)} document{'s' if len(docs) != 1 else ''} uploaded",
                    state="success" if docs else "idle",
                )
                status_indicator(
                    f"{len(chat_history)} chat message{'s' if len(chat_history) != 1 else ''}",
                    state="success" if chat_history else "idle",
                )

            ui.separator().classes("my-3")

            # Format selection cards
            ui.label("Output Format").classes("text-sm font-medium").style(
                "color: var(--pi-slate-700);"
            )

            format_options = [
                ("PDF (Typst)", "pdf", "picture_as_pdf", "Publication quality"),
                ("Word", "docx", "description", "Editable .docx"),
                ("HTML", "html", "language", "Web-viewable with TOC"),
                ("Quarto (.qmd)", "qmd", "code", "Editable source"),
                ("Data JSON", "json", "data_object", "report-data.json only"),
            ]

            # Track selected format
            selected_fmt = {"value": "pdf"}

            format_cards: dict[str, ui.card] = {}

            def select_format(fmt: str):
                selected_fmt["value"] = fmt
                for f, card in format_cards.items():
                    if f == fmt:
                        card.style(
                            "background: var(--pi-navy-50); "
                            "border: 2px solid var(--pi-navy-600); "
                            "border-radius: var(--pi-radius-md); "
                            "min-width: 120px; box-shadow: none;"
                        )
                    else:
                        card.style(
                            "background: white; "
                            "border: 2px solid var(--pi-slate-200); "
                            "border-radius: var(--pi-radius-md); "
                            "min-width: 120px; box-shadow: none;"
                        )

            with ui.row().classes("gap-3 mt-2 flex-wrap"):
                for label, fmt, icon, desc in format_options:
                    card = export_format_card(
                        label,
                        desc,
                        icon,
                        selected=(fmt == "pdf"),
                        on_click=lambda _, f=fmt: select_format(f),
                    )
                    format_cards[fmt] = card

            ui.separator().classes("my-3")

            # Options
            with ui.row().classes("gap-6"):
                include_chat = ui.checkbox("Include chat history", value=True)
                include_trees = ui.checkbox("Include tree summaries", value=True)
                clinical_final = ui.checkbox("Clinical final mode (curated)", value=True)

            # Quarto info
            with ui.expansion("About rendering", icon="info").classes("w-full mt-2").props("dense"):
                ui.label(
                    "Reports are generated using Quarto + Typst. "
                    'Choose "Quarto (.qmd)" to get an editable file '
                    "you can customize in Positron or RStudio "
                    'before rendering. Choose "Data JSON" to download '
                    "report-data.json without Quarto installed — works for "
                    "new and existing patients."
                ).classes("text-xs").style("color: var(--pi-slate-500);")

            # Status area
            export_status = ui.column().classes("w-full gap-2 mt-3")

            async def do_export():
                fmt = selected_fmt["value"]
                with export_status:
                    si = status_indicator("Collecting data...", state="processing")
                    progress = (
                        ui.linear_progress(value=0, show_value=False)
                        .classes("w-full")
                        .props("indeterminate color=primary")
                    )

                ui.notify("Generating report...", type="info")
                try:
                    export_status.remove(si)
                    with export_status:
                        si = status_indicator(
                            "Rendering with Quarto...",
                            state="processing",
                        )

                    path = await report_export.generate_report(
                        patient_id=patient_id,
                        include_chat=include_chat.value,
                        include_trees=include_trees.value,
                        clinical_final=clinical_final.value,
                        fmt=fmt,
                    )

                    export_status.remove(si)
                    export_status.remove(progress)
                    with export_status:
                        status_indicator(
                            f"Report generated: {path.name}",
                            state="success",
                        )
                    ui.notify(f"Report saved: {path.name}", type="positive")
                    ui.download(str(path))
                    # For QMD exports, also download the sidecar data JSON so
                    # the user can render report.qmd locally (params$data_file).
                    if fmt == "qmd":
                        json_path = path.parent / report_export.REPORT_DATA_FILENAME
                        if json_path.exists():
                            ui.download(str(json_path))

                except Exception as exc:
                    export_status.remove(si)
                    export_status.remove(progress)
                    error_msg = f"Export failed: {type(exc).__name__}: {exc}"
                    with export_status:
                        status_indicator(error_msg[:100], state="error")
                    ui.notify(error_msg[:200], type="negative", timeout=10000)
                    logger.exception("EXPORT ERROR: %s", error_msg)

            primary_button(
                "Generate Report",
                on_click=do_export,
                icon="download",
            )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _render_message(container, role: str, content: str) -> None:
    """Add a styled chat bubble to the container."""
    is_user = role == "user"

    def copy_raw(_, text: str = content) -> None:
        copy_text_with_fallback(text)
        ui.notify("Copied response text.")

    def copy_qmd(_, text: str = content) -> None:
        formatted = _format_for_qmd(text)
        copy_text_with_fallback(formatted)
        ui.notify("Copied Quarto-friendly markdown.")

    with container:
        chat_bubble(
            role,
            content,
            on_copy=None if is_user else copy_raw,
            on_copy_qmd=None if is_user else copy_qmd,
        )


def _format_for_qmd(text: str) -> str:
    """Normalize model output so it pastes cleanly into report.qmd."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = normalized.replace("\u00a0", " ")
    normalized = re.sub(r"\n{3,}", "\n\n", normalized).strip()

    lines: list[str] = []
    bullet_pattern = re.compile(r"^(\s*)[•◦▪●]\s+")
    numbered_pattern = re.compile(r"^(\s*)(\d+)\)\s+")
    for line in normalized.split("\n"):
        line = bullet_pattern.sub(r"\1- ", line.rstrip())
        line = numbered_pattern.sub(r"\1\2. ", line)
        lines.append(line)

    return "\n".join(lines).strip()
