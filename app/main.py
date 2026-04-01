"""
FastAPI application for ChatIndex backend.
Provides REST API for document management, chat, and tree-based retrieval.
"""

import logging
from typing import List, Optional, Dict, Any
from uuid import uuid4
from fastapi import FastAPI, UploadFile, File, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import tempfile
import os

from app.config import APP_HOST, APP_PORT, get_llm_config, ensure_directories
from app.database import (
    init_db, add_document, list_documents, get_document, delete_document,
    store_tree, get_tree, save_message, get_chat_history, clear_chat_history
)
from app.local_parser import parse_document
from app.llm_provider import call_llm
from app.export import export_data

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="ChatIndex API",
    description="REST API for document management and tree-based chat retrieval",
    version="1.0.0"
)

# Add CORS middleware (allow all origins for development)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database on startup
@app.on_event("startup")
async def startup():
    """Initialize application on startup."""
    logger.info("Starting ChatIndex API...")
    ensure_directories()
    init_db()
    logger.info("ChatIndex API started successfully")


# Request/Response models
class ChatRequest(BaseModel):
    doc_ids: List[str]
    message: str
    conversation_id: Optional[str] = None


class SettingsUpdate(BaseModel):
    provider: str
    model: Optional[str] = None
    api_key: Optional[str] = None


class ExportRequest(BaseModel):
    doc_ids: List[str]
    format: str = "markdown"  # "markdown", "html", "docx"


class DocumentResponse(BaseModel):
    doc_id: str
    filename: str
    uploaded_at: str
    tree_ready: bool


class ChatMessage(BaseModel):
    role: str
    content: str
    timestamp: str


# Health endpoint
@app.get("/api/health")
async def health_check():
    """Check API health status."""
    return {
        "status": "healthy",
        "service": "ChatIndex API",
        "version": "1.0.0"
    }


# Document endpoints
@app.post("/api/documents/upload")
async def upload_documents(files: List[UploadFile] = File(...)):
    """
    Upload and process multiple documents.

    Args:
        files: List of files to upload

    Returns:
        List of processing results for each file
    """
    results = []

    for file in files:
        try:
            # Save uploaded file to temp location
            with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp:
                content = await file.read()
                tmp.write(content)
                tmp_path = tmp.name

            try:
                # Parse document
                tree = parse_document(tmp_path)
                doc_id = tree["node_id"]

                # Add to database
                from app.local_parser import calculate_file_hash
                file_hash = calculate_file_hash(tmp_path)

                add_document(
                    doc_id=doc_id,
                    filename=file.filename,
                    file_hash=file_hash,
                    metadata=tree.get("metadata", {})
                )

                # Store tree
                store_tree(doc_id, tree)

                results.append({
                    "filename": file.filename,
                    "doc_id": doc_id,
                    "status": "success",
                    "message": "Document uploaded and processed"
                })

                logger.info(f"Successfully processed: {file.filename}")

            finally:
                # Clean up temp file
                if os.path.exists(tmp_path):
                    os.unlink(tmp_path)

        except Exception as e:
            logger.error(f"Failed to process {file.filename}: {e}")
            results.append({
                "filename": file.filename,
                "status": "error",
                "message": str(e)
            })

    return {
        "uploaded": len([r for r in results if r["status"] == "success"]),
        "failed": len([r for r in results if r["status"] == "error"]),
        "results": results
    }


@app.get("/api/documents")
async def list_all_documents():
    """Get list of all uploaded documents."""
    documents = list_documents()
    return {
        "count": len(documents),
        "documents": documents
    }


@app.get("/api/documents/{doc_id}")
async def get_single_document(doc_id: str):
    """Get details of a single document."""
    doc = get_document(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")
    return doc


@app.delete("/api/documents/{doc_id}")
async def delete_single_document(doc_id: str):
    """Delete a document."""
    success = delete_document(doc_id)
    if not success:
        raise HTTPException(status_code=404, detail=f"Document {doc_id} not found")
    return {"status": "deleted", "doc_id": doc_id}


@app.get("/api/documents/{doc_id}/tree")
async def get_document_tree(doc_id: str):
    """Get the conversation tree for a document."""
    tree = get_tree(doc_id)
    if tree is None:
        raise HTTPException(status_code=404, detail=f"Tree for document {doc_id} not found")
    return tree


# Chat endpoints
@app.post("/api/chat")
async def chat(request: ChatRequest):
    """
    Query documents and get AI response using tree-based retrieval.

    Args:
        doc_ids: List of document IDs to query
        message: User's question

    Returns:
        AI response with source citations
    """
    if not request.doc_ids:
        raise HTTPException(status_code=400, detail="No documents specified")

    if not request.message:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    try:
        conversation_id = request.conversation_id or str(uuid4())

        # Gather trees for selected documents
        trees = []
        for doc_id in request.doc_ids:
            tree = get_tree(doc_id)
            if tree:
                trees.append(tree)

        if not trees:
            raise HTTPException(status_code=404, detail="No trees found for specified documents")

        # Extract and rank relevant chunks
        context_chunks = _extract_relevant_chunks(request.message, trees)

        # Build system prompt with context
        system_prompt = """You are a helpful assistant answering questions based on provided documents.
Use the document content provided to answer the user's question.
If you reference information from the documents, mention which document it came from."""

        if context_chunks:
            context = "\n\n".join([
                f"Document: {chunk['source']}\n{chunk['text']}"
                for chunk in context_chunks
            ])
            full_prompt = f"Context:\n{context}\n\nQuestion: {request.message}"
        else:
            full_prompt = request.message

        # Get LLM response
        response_text = await call_llm(
            prompt=full_prompt,
            system_prompt=system_prompt,
            temperature=0.7,
            max_tokens=1024
        )

        # Save to chat history
        save_message("user", request.message, conversation_id=conversation_id, doc_ids=request.doc_ids)
        save_message("assistant", response_text, conversation_id=conversation_id, doc_ids=request.doc_ids)

        return {
            "conversation_id": conversation_id,
            "message": response_text,
            "doc_ids": request.doc_ids,
            "citations": [{"source": chunk["source"]} for chunk in context_chunks],
            "context_chunks": len(context_chunks),
            "sources": [chunk["source"] for chunk in context_chunks]
        }

    except Exception as e:
        logger.error(f"Chat error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/chat/history")
async def get_history(
    doc_ids: Optional[str] = Query(None),
    conversation_id: Optional[str] = Query(None)
):
    """
    Get chat history, optionally filtered by document IDs.

    Args:
        doc_ids: Comma-separated list of document IDs to filter by

    Returns:
        Chat history messages
    """
    doc_id_list = None
    if doc_ids:
        doc_id_list = [d.strip() for d in doc_ids.split(",")]

    history = get_chat_history(doc_id_list, conversation_id=conversation_id)
    history_doc_ids = sorted(
        {
            doc_id
            for message in history
            for doc_id in message.get("doc_ids", [])
        }
    )
    return {
        "count": len(history),
        "conversation_id": conversation_id,
        "doc_ids": history_doc_ids,
        "messages": history
    }


@app.delete("/api/chat/history")
async def clear_history():
    """Clear all chat history."""
    clear_chat_history()
    return {"status": "cleared"}


# Settings endpoints
@app.get("/api/settings")
async def get_settings():
    """Get current LLM provider configuration."""
    return {"config": get_llm_config()}


@app.put("/api/settings")
async def update_settings(settings: SettingsUpdate):
    """
    Update LLM provider settings at runtime.
    Note: This would require updating environment variables or config.
    """
    # In a real implementation, this would update config dynamically
    logger.info(f"Settings update requested: {settings.provider}")
    return {
        "status": "acknowledged",
        "message": "Settings updates require application restart to take effect"
    }


# Export endpoints
@app.post("/api/export")
async def export_documents(request: ExportRequest):
    """
    Export documents and chat data.

    Args:
        doc_ids: List of document IDs to export
        format: Export format ("markdown", "html", "docx")

    Returns:
        File path of exported data
    """
    if not request.doc_ids:
        raise HTTPException(status_code=400, detail="No documents specified")

    try:
        # Gather documents and trees
        documents = []
        trees = []

        for doc_id in request.doc_ids:
            doc = get_document(doc_id)
            if doc:
                documents.append(doc)
                tree = get_tree(doc_id)
                if tree:
                    trees.append(tree)

        if not documents:
            raise HTTPException(status_code=404, detail="No documents found")

        # Get chat history for these documents
        chat_history = get_chat_history(request.doc_ids)

        # Export data
        export_path = export_data(
            documents=documents,
            trees=trees,
            chat_history=chat_history,
            format_type=request.format
        )

        return {
            "status": "exported",
            "format": request.format,
            "file_path": export_path,
            "documents_count": len(documents)
        }

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Export error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Helper functions
def _extract_relevant_chunks(query: str, trees: List[Dict[str, Any]], top_k: int = 3) -> List[Dict[str, str]]:
    """
    Extract relevant chunks from document trees using keyword overlap scoring.

    Args:
        query: User's question
        trees: List of document trees
        top_k: Number of top chunks to return

    Returns:
        List of relevant chunks with source information
    """
    chunks = []
    query_words = set(query.lower().split())

    # Flatten tree structure and extract text chunks
    def extract_chunks_from_tree(tree: Dict, source: str):
        """Recursively extract text chunks from tree."""
        if "text" in tree:
            # Calculate relevance score based on keyword overlap
            tree_words = set(tree.get("text", "").lower().split())
            overlap = len(query_words & tree_words)
            if overlap > 0:
                chunks.append({
                    "text": tree.get("text", "")[:500],  # Limit to 500 chars
                    "source": source,
                    "score": overlap
                })

        # Process child nodes
        for node in tree.get("nodes", []):
            extract_chunks_from_tree(node, source)

    # Extract chunks from all trees
    for i, tree in enumerate(trees):
        source_name = tree.get("title", f"Document {i+1}")
        extract_chunks_from_tree(tree, source_name)

    # Sort by score and return top k
    chunks.sort(key=lambda x: x["score"], reverse=True)
    return chunks[:top_k]


# Run application
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=APP_HOST,
        port=APP_PORT,
        reload=False
    )
