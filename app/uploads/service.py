"""Thin wrapper around the PageIndex Python SDK.

Centralizes client construction and adds async-friendly helpers for the UI
layer (upload polling, tree fetching, streaming chat).
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import re
import time
from collections import Counter
from pathlib import Path
from typing import Any

import anthropic
import openai
from pageindex import PageIndexClient

from app import config
from app import patients as db
from app.instrumentation_helpers import instrument_stage
from app.local_parser import generate_local_doc_id, is_local_file, parse_local_file

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# LLM dispatcher — supports "anthropic", "ollama", "openai", and "lm_studio" providers
# ---------------------------------------------------------------------------

async def call_llm(
    prompt: str,
    temperature: float = 0,
    max_tokens: int | None = None,
    system_prompt: str | None = None,
) -> str:
    """Call the configured LLM provider and return the text response."""
    max_tokens = max_tokens or 700

    def _extract_anthropic_text(response: Any) -> str:
        parts: list[str] = []
        for block in getattr(response, "content", []) or []:
            if getattr(block, "type", None) != "text":
                continue
            text = getattr(block, "text", None)
            if text:
                parts.append(str(text))
        joined = "\n".join(parts).strip()
        if joined:
            return joined
        raise RuntimeError("Anthropic response did not include text content.")

    def _extract_openai_text(response: Any) -> str:
        choices = getattr(response, "choices", None) or []
        if not choices:
            raise RuntimeError("LLM response did not include choices.")
        message = getattr(choices[0], "message", None)
        content = getattr(message, "content", None) if message else None
        # Try reasoning_content if content is empty (LM Studio compatibility)
        if not content:
            reasoning = getattr(message, "reasoning_content", None) if message else None
            if isinstance(reasoning, str) and reasoning.strip():
                return reasoning.strip()
        if isinstance(content, str):
            text = content.strip()
            if text:
                return text
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, dict):
                    text = item.get("text")
                else:
                    text = getattr(item, "text", None)
                if text:
                    parts.append(str(text))
            joined = "\n".join(parts).strip()
            if joined:
                return joined
        raise RuntimeError("LLM response did not include text content.")

    if config.LLM_PROVIDER == "anthropic":
        if not config.ANTHROPIC_API_KEY:
            raise RuntimeError("ANTHROPIC_API_KEY is not set.")
        client = anthropic.AsyncAnthropic(api_key=config.ANTHROPIC_API_KEY)
        try:
            response = await client.messages.create(
                model=config.ANTHROPIC_MODEL,
                max_tokens=max_tokens,
                system=system_prompt or "",
                messages=[{"role": "user", "content": prompt}],
            )
        except Exception as exc:
            raise RuntimeError(f"Anthropic request failed: {exc}") from exc
        return _extract_anthropic_text(response)

    if config.LLM_PROVIDER == "ollama":
        client = openai.AsyncOpenAI(
            api_key="ollama",
            base_url=config.OLLAMA_BASE_URL,
        )
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            response = await client.chat.completions.create(
                model=config.OLLAMA_MODEL,
                messages=messages,
                temperature=config.OLLAMA_TEMPERATURE if temperature == 0 else temperature,
                max_tokens=max_tokens,
                extra_body={
                    "options": {
                        "num_ctx": config.OLLAMA_NUM_CTX,
                        "num_predict": min(max_tokens, config.OLLAMA_NUM_PREDICT),
                    }
                },
            )
        except openai.APIConnectionError as exc:
            raise RuntimeError(
                f"Cannot connect to Ollama at {config.OLLAMA_BASE_URL}. "
                "Start Ollama with `ollama serve`."
            ) from exc
        except openai.NotFoundError as exc:
            raise RuntimeError(
                f"Ollama model '{config.OLLAMA_MODEL}' not found. "
                f"Run `ollama pull {config.OLLAMA_MODEL}` or set OLLAMA_MODEL."
            ) from exc
        except openai.APIStatusError as exc:
            status = getattr(exc, "status_code", "unknown")
            raise RuntimeError(f"Ollama request failed (HTTP {status}): {exc}") from exc
        except Exception as exc:
            raise RuntimeError(f"Ollama request failed: {exc}") from exc
        return _extract_openai_text(response)

    if config.LLM_PROVIDER == "openai":
        if not config.OPENAI_API_KEY:
            raise RuntimeError("OPENAI_API_KEY is not set.")
        client = openai.AsyncOpenAI(
            api_key=config.OPENAI_API_KEY,
            base_url=config.OPENAI_BASE_URL,
        )
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            response = await client.chat.completions.create(
                model=config.OPENAI_MODEL,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except openai.APIConnectionError as exc:
            raise RuntimeError("Failed to connect to OpenAI API.") from exc
        except openai.APIStatusError as exc:
            status = getattr(exc, "status_code", "unknown")
            raise RuntimeError(f"OpenAI request failed (HTTP {status}): {exc}") from exc
        except Exception as exc:
            raise RuntimeError(f"OpenAI request failed: {exc}") from exc
        return _extract_openai_text(response)

    if config.LLM_PROVIDER == "lm_studio":
        # LM Studio is OpenAI-compatible local inference server
        client = openai.AsyncOpenAI(
            api_key=config.LM_STUDIO_API_KEY,
            base_url=config.LM_STUDIO_BASE_URL,
        )
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            # Use LM_STUDIO_MODEL if set, otherwise let server decide (may require a model name)
            model = config.LM_STUDIO_MODEL if config.LM_STUDIO_MODEL else "default"
            response = await client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
        except openai.APIConnectionError as exc:
            raise RuntimeError(
                f"Cannot connect to LM Studio at {config.LM_STUDIO_BASE_URL}. "
                "Start LM Studio with the server running."
            ) from exc
        except openai.NotFoundError as exc:
            raise RuntimeError(
                f"LM Studio model '{config.LM_STUDIO_MODEL}' not found. "
                "Load a model in LM Studio UI or set LM_STUDIO_MODEL."
            ) from exc
        except openai.APIStatusError as exc:
            status = getattr(exc, "status_code", "unknown")
            raise RuntimeError(f"LM Studio request failed (HTTP {status}): {exc}") from exc
        except Exception as exc:
            raise RuntimeError(f"LM Studio request failed: {exc}") from exc
        return _extract_openai_text(response)

    raise RuntimeError(f"Unsupported LLM_PROVIDER: {config.LLM_PROVIDER}")


# ---------------------------------------------------------------------------
# Singleton client
# ---------------------------------------------------------------------------

def is_supported_filename(filename: str) -> bool:
    """Return True if the file extension is supported for upload."""
    return Path(filename).suffix.lower() in config.SUPPORTED_EXTENSIONS


_pi_client: PageIndexClient | None = None


def get_client() -> PageIndexClient:
    global _pi_client
    if _pi_client is None:
        if not config.PAGEINDEX_API_KEY:
            raise RuntimeError(
                "PAGEINDEX_API_KEY is not set. "
                "Get one at https://dash.pageindex.ai/api-keys"
            )
        _pi_client = PageIndexClient(api_key=config.PAGEINDEX_API_KEY)
    return _pi_client


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Document lifecycle
# ---------------------------------------------------------------------------

async def upload_document(
    patient_id: str,
    file_path: Path,
    metadata: dict | None = None,
) -> str:
    """Upload a file to PageIndex and register it for the patient.

    ``metadata`` may contain any of: instrument_name, domain,
    administration_date.  These are stored locally in SQLite and used to
    pre-filter documents during retrieval.

    Non-PDF files (CSV, Markdown, QMD, TXT) are processed locally — a
    hierarchical tree is generated immediately without calling the PageIndex
    cloud API, which only supports PDF.

    Returns the doc_id.
    """
    with instrument_stage(
        "service.document_upload",
        {"patient_id": patient_id, "filename": file_path.name},
    ):
        file_hash = _sha256(file_path)

        # Check if already uploaded for this patient (same file content)
        existing = db.get_patient_documents(patient_id)
        for doc in existing:
            if doc["file_hash"] == file_hash:
                # Update metadata if caller supplied new values
                if metadata:
                    db.update_document_metadata(patient_id, doc["doc_id"], metadata)
                return doc["doc_id"]

        # --- Local processing ---
        if config.PHI_LOCAL_ONLY or is_local_file(file_path.name):
            doc_id = generate_local_doc_id(file_path)
            tree = parse_local_file(file_path)

            db.add_document(
                patient_id=patient_id,
                doc_id=doc_id,
                filename=file_path.name,
                file_hash=file_hash,
                metadata=metadata,
            )
            db.store_tree(patient_id, doc_id, tree)
            return doc_id

        # --- Cloud processing for non-PHI / reference workflows only ---
        client = get_client()
        result = await asyncio.to_thread(client.submit_document, str(file_path))
        doc_id = result["doc_id"]

        db.add_document(
            patient_id=patient_id,
            doc_id=doc_id,
            filename=file_path.name,
            file_hash=file_hash,
            metadata=metadata,
        )
        return doc_id


async def delete_document(patient_id: str, doc_id: str) -> dict[str, Any]:
    """Delete a document from PageIndex and remove all local patient references.

    To prevent stale context after deletion, this also clears chat history for
    the patient because prior answers may contain content from the removed doc.

    Locally-processed documents (doc_id starting with ``local-``) skip the
    remote deletion step since they were never uploaded to PageIndex.
    """
    doc = db.get_document(patient_id, doc_id)
    if not doc:
        raise ValueError(f"Document {doc_id} is not registered for patient {patient_id}")

    remote_deleted = False

    # Only attempt remote deletion for cloud-processed documents
    if not doc_id.startswith("local-"):
        client = get_client()
        try:
            await asyncio.to_thread(client.delete_document, doc_id)
            remote_deleted = True
        except Exception as exc:
            err = str(exc).lower()
            # Treat not-found as already deleted remotely; still clean local state.
            if "404" in err or "not found" in err:
                remote_deleted = False
            else:
                raise RuntimeError(f"Failed to delete remote document {doc_id}: {exc}") from exc

    db.delete_document(patient_id, doc_id)
    db.clear_chat_history(patient_id)
    return {
        "doc_id": doc_id,
        "remote_deleted": remote_deleted,
        "local_only": doc_id.startswith("local-"),
        "chat_history_cleared": True,
    }


async def poll_tree_ready(
    patient_id: str, doc_id: str, timeout: int = config.TREE_POLL_TIMEOUT
) -> bool:
    """Poll until the document tree is ready.  Returns True on success.

    For locally-processed documents (``local-*``), the tree is already stored
    in the database at upload time, so this returns True immediately.
    """
    with instrument_stage(
        "service.tree_poll",
        {"patient_id": patient_id, "doc_id": doc_id, "timeout": timeout},
    ):
        # Check if tree is already cached (always true for local docs)
        cached = db.get_tree(patient_id, doc_id)
        if cached is not None:
            return True
        if doc_id.startswith("local-"):
            return False

        # Cloud docs: poll the PageIndex API
        client = get_client()
        deadline = time.time() + timeout
        while time.time() < deadline:
            ready = await asyncio.to_thread(client.is_retrieval_ready, doc_id)
            if ready:
                return True
            await asyncio.sleep(config.TREE_POLL_INTERVAL)
        return False


async def fetch_tree(patient_id: str, doc_id: str) -> dict[str, Any]:
    """Retrieve the tree for a document and cache it in the patient DB."""
    with instrument_stage("service.tree_fetch", {"patient_id": patient_id, "doc_id": doc_id}):
        if doc_id.startswith("local-"):
            cached = db.get_tree(patient_id, doc_id)
            if cached is not None:
                return cached
            raise ValueError(f"Tree not found for local document {doc_id}")

        client = get_client()
        tree_response = await asyncio.to_thread(client.get_tree, doc_id, node_summary=True)

        # Handle different response formats from PageIndex API
        if isinstance(tree_response, dict):
            tree = tree_response.get("result", tree_response)
        elif isinstance(tree_response, list):
            # If it's a list, wrap it as a tree structure
            tree = {"nodes": tree_response} if tree_response else {}
        else:
            tree = tree_response

        db.store_tree(patient_id, doc_id, tree)
        return tree


async def get_or_fetch_tree(patient_id: str, doc_id: str) -> dict[str, Any] | None:
    """Return cached tree or fetch from API."""
    cached = db.get_tree(patient_id, doc_id)
    if cached is not None:
        return cached
    try:
        return await fetch_tree(patient_id, doc_id)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Chat (using PageIndex chat_completions endpoint)
# ---------------------------------------------------------------------------

async def chat(
    patient_id: str,
    user_message: str,
    system_prompt: str | None = None,
    instrument_name: str | None = None,
    domain: str | None = None,
    administration_date: str | None = None,
) -> str:
    """Send a message scoped to the patient's documents.

    When ``instrument_name``, ``domain``, or ``administration_date`` are
    supplied, only documents matching *all* provided filters are searched —
    the rest are skipped before PageIndex tree reasoning begins.

    Uses the PageIndex chat_completions beta endpoint for multi-document
    conversational Q&A with inline citations.
    """
    with instrument_stage("service.chat", {"patient_id": patient_id}):
        any_filter = instrument_name or domain or administration_date
        if any_filter:
            doc_ids = db.get_patient_doc_ids_filtered(
                patient_id,
                instrument_name=instrument_name,
                domain=domain,
                administration_date=administration_date,
            )
        else:
            doc_ids = db.get_patient_doc_ids(patient_id)
        if not doc_ids:
            return "No documents uploaded for this patient yet. Please upload files first."

        # Build messages list from history + new message
        history = db.get_chat_history(patient_id, limit=20)
        messages: list[dict[str, str]] = []

        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})

        for msg in history:
            messages.append({"role": msg["role"], "content": msg["content"]})
        messages.append({"role": "user", "content": user_message})

        # Save the user message
        db.save_message(patient_id, "user", user_message, metadata={"doc_ids": doc_ids})

        try:
            # Separate local and cloud doc_ids
            cloud_ids = [d for d in doc_ids if not d.startswith("local-")]
            local_ids = [d for d in doc_ids if d.startswith("local-")]

            if cloud_ids and not local_ids:
                # Pure cloud — use PageIndex chat endpoint
                client = get_client()
                response = await asyncio.to_thread(
                    client.chat_completions,
                    messages=messages,
                    doc_id=cloud_ids,
                    stream=False,
                    enable_citations=True,
                )
                if isinstance(response, dict):
                    answer = (
                        response.get("choices", [{}])[0]
                        .get("message", {})
                        .get("content", str(response))
                    )
                else:
                    answer = str(response)
            else:
                # Has local docs (or mixed) — use LLM fallback with tree context
                # This ensures locally-parsed CSV/MD content is included
                answer = await _fallback_chat(patient_id, doc_ids, messages, user_message)
        except Exception:
            # Fallback: use LLM directly with tree context (like the existing pipeline)
            answer = await _fallback_chat(patient_id, doc_ids, messages, user_message)

        db.save_message(patient_id, "assistant", answer, metadata={"doc_ids": doc_ids})
        return answer

def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-zA-Z0-9_]+", text.lower())


def _score_chunk(query: str, text: str) -> float:
    q = Counter(_tokenize(query))
    t = Counter(_tokenize(text))
    if not q or not t:
        return 0.0
    overlap = sum(min(q[k], t[k]) for k in q)
    return overlap / max(1, len(q))


def _extract_ranked_chunks_from_tree(
    tree: dict | list,
    query: str,
    source_name: str,
    max_chunks: int = 6,
    min_chars: int = 80,
) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []

    def walk(node):
        if isinstance(node, list):
            for item in node:
                walk(item)
            return
        if not isinstance(node, dict):
            return

        text = (node.get("text") or "").strip()
        if len(text) >= min_chars:
            title = node.get("title", "")
            page = node.get("page_index")
            score = _score_chunk(query, f"{title}\n{text}")
            chunks.append(
                {
                    "score": score,
                    "title": title,
                    "page": page,
                    "source": source_name,
                    "text": text,
                }
            )

        for key in ("nodes", "children"):
            children = node.get(key, [])
            if isinstance(children, list):
                for child in children:
                    walk(child)

    walk(tree)
    chunks.sort(key=lambda x: x["score"], reverse=True)
    return chunks[:max_chunks]


def _format_chunk_context(chunks: list[dict[str, Any]], max_chars: int = 12000) -> str:
    parts = []
    total = 0

    for ch in chunks:
        header = f"[Source: {ch['source']}"
        if ch["title"]:
            header += f" | Section: {ch['title']}"
        if ch["page"] is not None:
            header += f" | Page: {ch['page']}"
        header += "]\n"

        body = ch["text"].strip()
        piece = header + body + "\n"
        if total + len(piece) > max_chars:
            break
        parts.append(piece)
        total += len(piece)

    return "\n---\n".join(parts)


def _format_recent_history(
    messages: list[dict[str, str]],
    max_messages: int = 8,
    max_chars: int = 2500,
) -> str:
    """Format recent chat turns to preserve context in fallback mode."""
    if not messages:
        return ""

    prior_messages = messages[:-1] if len(messages) > 1 else []
    if not prior_messages:
        return ""

    lines: list[str] = []
    for msg in prior_messages[-max_messages:]:
        role_raw = (msg.get("role") or "").lower()
        if role_raw not in {"user", "assistant"}:
            continue
        role = role_raw.upper()
        content = (msg.get("content") or "").strip()
        if not content:
            continue
        lines.append(f"{role}: {content}")

    history = "\n".join(lines)
    if len(history) <= max_chars:
        return history
    return history[-max_chars:]


async def _fallback_chat(
    patient_id: str,
    doc_ids: list[str],
    messages: list[dict[str, str]],
    query: str,
) -> str:
    """Local retrieval-first chat path for PHI-safe workflows."""
    with instrument_stage(
        "service.fallback_chat",
        {"patient_id": patient_id, "doc_count": len(doc_ids)},
    ):
        doc_info = db.get_patient_documents(patient_id)
        doc_name_map = {d["doc_id"]: d["filename"] for d in doc_info}

        ranked_chunks: list[dict[str, Any]] = []

        start = time.perf_counter()

        for doc_id in doc_ids:
            tree = await get_or_fetch_tree(patient_id, doc_id)
            if not tree:
                continue

            fname = doc_name_map.get(doc_id, doc_id)
            ranked_chunks.extend(
                _extract_ranked_chunks_from_tree(
                    tree=tree,
                    query=query,
                    source_name=fname,
                    max_chunks=4,
                )
            )

        retrieval_done = time.perf_counter()

        ranked_chunks.sort(key=lambda x: x["score"], reverse=True)
        top_chunks = ranked_chunks[:8]

        if not top_chunks:
            logger.info(
                f"CHAT_TIMING patient={patient_id} "
                f"retrieval_ms={(retrieval_done - start) * 1000:.1f} "
                "llm_ms=0.0 "
                "chunks=0 "
                "context_chars=0"
            )
            return (
                "I couldn't find relevant content in the uploaded documents. "
                "Please check that the files were processed correctly."
            )

        context = _format_chunk_context(top_chunks, max_chars=10000)
        history_context = _format_recent_history(messages)
        fallback_system_prompt = next(
            (
                (msg.get("content") or "").strip()
                for msg in messages
                if msg.get("role") == "system" and (msg.get("content") or "").strip()
            ),
            None,
        )

        prompt = f"""You are answering questions about a patient's neuropsychological records.

Use only the retrieved context below.
Be concise, specific, and evidence-based.
When possible, cite the source filename and page/section inline.
Do not invent scores or findings.
If the answer is uncertain or incomplete, say so.

Conversation context:
{history_context or "[none]"}

Question:
{query}

Retrieved context:
{context}
"""

        answer = await call_llm(
            prompt=prompt,
            temperature=0,
            max_tokens=700,
            system_prompt=fallback_system_prompt,
        )

        llm_done = time.perf_counter()
        logger.info(
            f"CHAT_TIMING patient={patient_id} "
            f"retrieval_ms={(retrieval_done - start) * 1000:.1f} "
            f"llm_ms={(llm_done - retrieval_done) * 1000:.1f} "
            f"chunks={len(top_chunks)} "
            f"context_chars={len(context)}"
        )
        return answer


def _extract_texts_from_tree(node: dict | list) -> list[str]:
    """Recursively extract all text content from a tree node.

    Handles both PageIndex API format and local parser format.
    Works with ``nodes`` and ``children`` keys for child arrays.
    """
    texts: list[str] = []

    if isinstance(node, list):
        for item in node:
            texts.extend(_extract_texts_from_tree(item))
        return texts

    if not isinstance(node, dict):
        return texts

    text = node.get("text", "")
    if text and text.strip():
        title = node.get("title", "")
        if title:
            texts.append(f"### {title}\n{text}")
        else:
            texts.append(text)

    # Recurse into children (try both "nodes" and "children" keys)
    for key in ("nodes", "children"):
        children = node.get(key, [])
        if isinstance(children, list):
            for child in children:
                texts.extend(_extract_texts_from_tree(child))

    return texts


# ---------------------------------------------------------------------------
# Tree helpers
# ---------------------------------------------------------------------------

def tree_to_nicegui_format(tree: dict, doc_id: str = "") -> list[dict]:
    """Convert PageIndex tree JSON to the format NiceGUI's ui.tree expects.

    NiceGUI ui.tree wants: [{"id": ..., "label": ..., "children": [...]}]
    PageIndex returns:      {"title": ..., "node_id": ..., "nodes": [...]}
    """

    def convert(node) -> dict:
        # Handle both dict nodes and list nodes
        if isinstance(node, list):
            # If node is a list, convert each item
            return [convert(item) for item in node]

        if not isinstance(node, dict):
            # Skip non-dict, non-list items
            return {}

        children = [convert(c) for c in node.get("nodes", node.get("children", []))]
        # Flatten children if they're nested lists
        flat_children = []
        for c in children:
            if isinstance(c, list):
                flat_children.extend(c)
            elif c:  # Skip empty dicts
                flat_children.append(c)

        nid = node.get("node_id", "")
        return {
            "id": f"{doc_id}:{nid}" if doc_id else nid,
            "label": node.get("title", "Untitled"),
            "children": flat_children,
            # Stash extra data for the inspector panel
            "_text": node.get("text", ""),
            "_summary": node.get("summary", ""),
            "_page": node.get("page_index"),
            "_node_id": nid,
        }

    # Handle wrapped tree format {"nodes": [...]}
    if isinstance(tree, dict) and "nodes" in tree and isinstance(tree["nodes"], list):
        # Unwrap and convert each top-level node
        result = []
        for node in tree["nodes"]:
            converted = convert(node)
            if isinstance(converted, list):
                result.extend(converted)
            elif converted:
                result.append(converted)
        return result
    else:
        # Normal tree format
        converted = convert(tree)
        return [converted] if isinstance(converted, dict) else converted


# ---------------------------------------------------------------------------
# PDF page image rendering
# ---------------------------------------------------------------------------


def _scan_page_images(images_dir: Path) -> dict[int, Path]:
    """Scan a directory of cached page images and return {page_num: path}."""
    page_images: dict[int, Path] = {}
    for f in sorted(images_dir.glob("page_*.jpg")):
        try:
            num = int(f.stem.replace("page_", ""))
            page_images[num] = f
        except ValueError:
            continue
    return page_images


async def render_page_images(doc_id: str, pdf_path: Path) -> dict[int, Path]:
    """Render all pages of a PDF as JPEG images using PyMuPDF.

    Returns a dict mapping 1-based page number to the image file path.
    Images are cached on disk; subsequent calls return immediately.
    """
    import fitz  # PyMuPDF

    images_dir = config.PAGE_IMAGES_DIR / doc_id
    images_dir.mkdir(parents=True, exist_ok=True)

    # Return cache if already rendered
    if (images_dir / "page_1.jpg").exists():
        return _scan_page_images(images_dir)

    def _render() -> dict[int, Path]:
        page_images: dict[int, Path] = {}
        doc = fitz.open(str(pdf_path))
        mat = fitz.Matrix(config.PAGE_IMAGE_ZOOM, config.PAGE_IMAGE_ZOOM)
        for page_num in range(len(doc)):
            page = doc.load_page(page_num)
            pix = page.get_pixmap(matrix=mat)
            img_path = images_dir / f"page_{page_num + 1}.jpg"
            pix.save(str(img_path))
            page_images[page_num + 1] = img_path
        doc.close()
        return page_images

    return await asyncio.to_thread(_render)


async def get_page_images(patient_id: str, doc_id: str) -> dict[int, Path] | None:
    """Get or generate page images for a document.

    Returns dict mapping 1-based page number to JPEG path,
    or None if the source file is not a PDF or not found.
    """
    doc = db.get_document(patient_id, doc_id)
    if not doc:
        logger.warning(
            "PAGE_IMAGES: doc not found in DB for patient=%s, doc_id=%s",
            patient_id,
            doc_id,
        )
        return None

    filename = doc["filename"]
    if not filename.lower().endswith(".pdf"):
        logger.info("PAGE_IMAGES: not a PDF: %s", filename)
        return None

    pdf_path = config.DATA_DIR / filename
    if not pdf_path.exists():
        logger.warning("PAGE_IMAGES: PDF not found at %s", pdf_path)
        # Try alternate locations (file might be in project root or other data dirs)
        alt_paths = [
            config.BASE_DIR / filename,
            config.BASE_DIR / "data" / filename,
            Path(filename),
        ]
        found = False
        for alt in alt_paths:
            if alt.exists():
                logger.info("PAGE_IMAGES: found PDF at alternate path: %s", alt)
                pdf_path = alt
                found = True
                break
        if not found:
            logger.error("PAGE_IMAGES: PDF not found anywhere. DATA_DIR=%s", config.DATA_DIR)
            logger.error(
                "PAGE_IMAGES: files in DATA_DIR: %s",
                list(config.DATA_DIR.glob("*"))[:20],
            )
            return None

    try:
        return await render_page_images(doc_id, pdf_path)
    except ImportError as exc:
        logger.exception("PAGE_IMAGES: PyMuPDF (fitz) not installed: %s", exc)
        raise
    except Exception as exc:
        logger.exception("PAGE_IMAGES: render failed: %s", exc)
        raise


async def get_page_count(patient_id: str, doc_id: str) -> int:
    """Return the number of pages in a document's PDF."""
    images = await get_page_images(patient_id, doc_id)
    count = len(images) if images else 0
    logger.info("PAGE_COUNT: patient=%s, doc=%s, pages=%s", patient_id, doc_id, count)
    return count
