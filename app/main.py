"""FastAPI application for ChatIndex."""
from __future__ import annotations
import logging
from typing import Optional
from pathlib import Path
import hashlib

from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import (
    APP_HOST,
    APP_PORT,
    UPLOAD_DIR,
    SUPPORTED_EXTENSIONS,
    get_llm_config,
)
from app.database import (
    init_db,
    add_document,
    list_documents,
    get_document,
    delete_document,
    store_tree,
    get_tree,
    save_message,
    get_chat_history,
    clear_chat_history,
)
from app.local_parser import parse_document, generate_local_doc_id
from app.llm_provider import call_llm
from app.export import export_data


# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create FastAPI app
app = FastAPI(title="ChatIndex API", version="1.0.0")

# CORS middleware for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Pydantic models
class DocumentResponse(BaseModel):
    doc_id: str
    filename: str
    uploaded_at: str
    tree_ready: int
    description: str


class ChatRequest(BaseModel):
    doc_ids: list[str]
    message: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[str]


class SettingsRequest(BaseModel):
    provider: Optional[str] = None
    model: Optional[str] = None
    api_key: Optional[str] = None
    base_url: Optional[str] = None


class ExportRequest(BaseModel):
    doc_ids: list[str]
    format: str  # markdown, html, docx


# Helper functions
def _extract_relevant_chunks(query: str, trees: list[dict], top_k: int = 6) -> list[dict]:
    """
    Extract relevant chunks from trees using keyword-based scoring.
    Returns list of dicts with 'text', 'doc_id', and 'score'.
    """
    query_words = set(query.lower().split())
    chunks = []
    
    def extract_from_tree(tree: dict, doc_id: str) -> None:
        """Recursively extract chunks from tree."""
        if tree.get("text"):
            # Score based on keyword overlap
            text_words = set(tree["text"].lower().split())
            overlap = len(query_words & text_words)
            
            if overlap > 0:
                chunks.append({
                    "text": tree["text"],
                    "doc_id": doc_id,
                    "score": overlap,
                    "title": tree.get("title", ""),
                })
        
        if tree.get("nodes"):
            for node in tree["nodes"]:
                extract_from_tree(node, doc_id)
    
    for tree_dict in trees:
        if tree_dict.get("tree"):
            extract_from_tree(tree_dict["tree"], tree_dict.get("doc_id", ""))
    
    # Sort by score and return top_k
    chunks.sort(key=lambda x: x["score"], reverse=True)
    return chunks[:top_k]


def _build_context(chunks: list[dict]) -> str:
    """Build context string from chunks with citations."""
    if not chunks:
        return ""
    
    lines = ["Context from documents:\n"]
    for chunk in chunks:
        lines.append(f"From {chunk['doc_id']} ({chunk['title']}):")
        lines.append(chunk["text"][:500] + ("..." if len(chunk["text"]) > 500 else ""))
        lines.append("")
    
    return "\n".join(lines)


# Startup event
@app.on_event("startup")
async def startup():
    """Initialize database on startup."""
    init_db()
    config = get_llm_config()
    logger.info(f"ChatIndex API started. LLM Provider: {config['provider']}")


# Routes
@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok"}


@app.post("/api/documents/upload")
async def upload_documents(files: list[UploadFile] = File(...)):
    """Upload one or more documents."""
    results = []
    
    for file in files:
        # Validate file type
        suffix = Path(file.filename).suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            results.append({
                "filename": file.filename,
                "status": "error",
                "message": f"Unsupported file type: {suffix}",
            })
            continue
        
        try:
            # Save file
            file_path = UPLOAD_DIR / file.filename
            content = await file.read()
            
            with open(file_path, "wb") as f:
                f.write(content)
            
            # Generate doc_id and hash
            file_hash = hashlib.sha256(content).hexdigest()[:12]
            doc_id = generate_local_doc_id(file_path)
            
            # Parse document
            tree = parse_document(file_path)
            
            # Store in database
            add_document(doc_id, file.filename, file_hash)
            store_tree(doc_id, tree)
            
            results.append({
                "filename": file.filename,
                "doc_id": doc_id,
                "status": "success",
            })
        except Exception as e:
            logger.error(f"Error uploading {file.filename}: {e}")
            results.append({
                "filename": file.filename,
                "status": "error",
                "message": str(e),
            })
    
    return {"uploads": results}


@app.get("/api/documents")
async def list_all_documents():
    """List all documents."""
    docs = list_documents()
    return {
        "documents": [
            {
                "doc_id": d["doc_id"],
                "filename": d["filename"],
                "uploaded_at": d["uploaded_at"],
                "tree_ready": d["tree_ready"],
                "description": d.get("description", ""),
            }
            for d in docs
        ]
    }


@app.get("/api/documents/{doc_id}")
async def get_single_document(doc_id: str):
    """Get a single document."""
    doc = get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    return {
        "doc_id": doc["doc_id"],
        "filename": doc["filename"],
        "uploaded_at": doc["uploaded_at"],
        "tree_ready": doc["tree_ready"],
        "description": doc.get("description", ""),
        "metadata": doc.get("doc_metadata", {}),
    }


@app.delete("/api/documents/{doc_id}")
async def delete_single_document(doc_id: str):
    """Delete a document."""
    success = delete_document(doc_id)
    if not success:
        raise HTTPException(status_code=404, detail="Document not found")
    
    return {"status": "deleted"}


@app.get("/api/documents/{doc_id}/tree")
async def get_document_tree(doc_id: str):
    """Get the parsed tree for a document."""
    doc = get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    tree = get_tree(doc_id)
    if not tree:
        raise HTTPException(status_code=404, detail="Tree not ready")
    
    return {"tree": tree}


@app.post("/api/chat")
async def chat(request: ChatRequest):
    """
    Chat with documents.
    1. Get trees for selected docs
    2. Extract relevant chunks
    3. Build context
    4. Call LLM
    5. Save messages
    6. Return answer with sources
    """
    if not request.doc_ids:
        raise HTTPException(status_code=400, detail="No documents selected")
    
    # Fetch documents and trees
    trees_data = []
    for doc_id in request.doc_ids:
        doc = get_document(doc_id)
        if doc:
            tree = get_tree(doc_id)
            if tree:
                trees_data.append({"tree": tree, "doc_id": doc_id})
    
    if not trees_data:
        raise HTTPException(status_code=400, detail="No valid documents found")
    
    # Extract relevant chunks
    chunks = _extract_relevant_chunks(request.message, trees_data, top_k=6)
    context = _build_context(chunks)
    
    # Build system prompt
    system_prompt = """You are a helpful assistant analyzing documents. 
Answer questions based on the provided context from the documents.
If information is not in the context, say so clearly."""
    
    # Build full prompt
    full_prompt = f"{context}\n\nUser question: {request.message}"
    
    # Call LLM
    try:
        answer = await call_llm(
            prompt=full_prompt,
            temperature=0,
            max_tokens=1024,
            system_prompt=system_prompt,
        )
    except Exception as e:
        logger.error(f"LLM error: {e}")
        raise HTTPException(status_code=500, detail=f"LLM error: {str(e)}")
    
    # Save messages
    save_message("user", request.message, doc_ids=request.doc_ids)
    save_message("assistant", answer, doc_ids=request.doc_ids)
    
    # Prepare response
    sources = [c["doc_id"] for c in chunks]
    
    return ChatResponse(answer=answer, sources=sources)


@app.get("/api/chat/history")
async def get_history(doc_ids: Optional[str] = Query(None)):
    """Get chat history, optionally filtered by doc_ids."""
    if doc_ids:
        doc_id_list = doc_ids.split(",")
        history = get_chat_history(doc_ids=doc_id_list)
    else:
        history = get_chat_history()
    
    return {"history": history}


@app.delete("/api/chat/history")
async def delete_history():
    """Clear all chat history."""
    clear_chat_history()
    return {"status": "cleared"}


@app.get("/api/settings")
async def get_settings():
    """Get current settings (no secrets)."""
    return {"config": get_llm_config()}


@app.put("/api/settings")
async def update_settings(request: SettingsRequest):
    """Update settings (placeholder — real implementation would update .env)."""
    # In production, this would update environment or config file
    logger.info(f"Settings update requested: {request}")
    return {"status": "acknowledged", "note": "Settings update not yet implemented"}


@app.post("/api/export")
async def export_documents(request: ExportRequest):
    """Export documents in specified format."""
    if not request.doc_ids:
        raise HTTPException(status_code=400, detail="No documents selected")
    
    valid_formats = ["markdown", "html", "docx"]
    if request.format.lower() not in valid_formats:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid format. Must be one of: {', '.join(valid_formats)}"
        )
    
    try:
        output_path = export_data(request.doc_ids, request.format)
        return {
            "status": "success",
            "filename": output_path.name,
            "path": str(output_path),
        }
    except Exception as e:
        logger.error(f"Export error: {e}")
        raise HTTPException(status_code=500, detail=f"Export error: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=APP_HOST, port=APP_PORT)
