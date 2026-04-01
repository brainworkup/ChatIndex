import React, { useState, useEffect, useRef } from 'react';
import { Upload, Trash2, MessageSquare, Search, FileText, Loader } from 'lucide-react';
import DocumentCard from '../components/DocumentCard';
import apiClient from '../api/client';
import '../styles/DocumentsView.css';

const DocumentsView = () => {
  const [documents, setDocuments] = useState([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [uploadProgress, setUploadProgress] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  const fileInputRef = useRef(null);
  const dragOverRef = useRef(false);

  useEffect(() => {
    loadDocuments();
  }, []);

  const loadDocuments = async () => {
    setIsLoading(true);
    try {
      const docs = await apiClient.fetchDocuments();
      setDocuments(docs);
    } catch (err) {
      console.error('Failed to load documents:', err);
    } finally {
      setIsLoading(false);
    }
  };

  const handleUpload = async (files) => {
    if (!files.length) return;

    setUploadProgress(50);
    try {
      await apiClient.uploadDocuments(Array.from(files));
      await loadDocuments();
      setUploadProgress(100);
      setTimeout(() => setUploadProgress(0), 1000);
    } catch (err) {
      console.error('Upload failed:', err);
      setUploadProgress(0);
    }
  };

  const handleFilesSelected = (e) => {
    handleUpload(e.target.files);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    dragOverRef.current = true;
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    dragOverRef.current = false;
  };

  const handleDrop = (e) => {
    e.preventDefault();
    dragOverRef.current = false;
    handleUpload(e.dataTransfer.files);
  };

  const handleDelete = async (docId) => {
    if (!window.confirm('Are you sure you want to delete this document?')) {
      return;
    }
    try {
      await apiClient.deleteDocument(docId);
      setDocuments((prev) => prev.filter((doc) => doc.doc_id !== docId));
    } catch (err) {
      console.error('Failed to delete document:', err);
    }
  };

  const filteredDocs = documents.filter((doc) =>
    doc.filename?.toLowerCase().includes(searchQuery.toLowerCase())
  );

  return (
    <div className="documents-view">
      {/* Header */}
      <div className="documents-header">
        <h1>My Documents</h1>
        <p className="header-subtitle">Manage and organize your uploaded documents</p>
      </div>

      {/* Action Bar */}
      <div className="action-bar">
        <div className="search-box">
          <Search size={18} className="search-icon" />
          <input
            type="text"
            placeholder="Search documents..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="search-input"
          />
        </div>
        <button
          className="upload-button"
          onClick={() => fileInputRef.current?.click()}
        >
          <Upload size={16} />
          Upload Documents
        </button>
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.docx,.txt"
          onChange={handleFilesSelected}
          className="hidden-input"
        />
      </div>

      {/* Upload Progress */}
      {uploadProgress > 0 && uploadProgress < 100 && (
        <div className="upload-progress-bar">
          <div
            className="progress-fill"
            style={{ width: `${uploadProgress}%` }}
          ></div>
        </div>
      )}

      {/* Documents List */}
      <div className="documents-content">
        {isLoading ? (
          <div className="loading-state">
            <Loader size={32} className="spinner" />
            <p>Loading documents...</p>
          </div>
        ) : filteredDocs.length === 0 ? (
          <div className="empty-state">
            <FileText size={48} className="empty-icon" />
            <h2>No documents yet</h2>
            <p>Upload your first document to get started</p>
            <button
              className="empty-upload-btn"
              onClick={() => fileInputRef.current?.click()}
            >
              <Upload size={16} />
              Upload Document
            </button>
          </div>
        ) : (
          <div className="documents-list">
            {filteredDocs.map((doc) => (
              <div key={doc.doc_id} className="document-row">
                <div className="row-info">
                  <FileText size={20} className="row-icon" />
                  <div className="row-details">
                    <p className="row-filename">{doc.filename}</p>
                    {doc.description && (
                      <p className="row-description">{doc.description}</p>
                    )}
                  </div>
                </div>

                <div className="row-meta">
                  <span className="meta-item">
                    {doc.metadata?.page_count || 0} pages
                  </span>
                  <span className="meta-item">
                    {doc.uploaded_at
                      ? new Date(doc.uploaded_at).toLocaleDateString()
                      : 'Recently'}
                  </span>
                </div>

                <div className="row-actions">
                  <button
                    className="action-btn chat-btn"
                    title="Start chat with this document"
                    onClick={() => {
                      window.location.href = `/chat?docs=${doc.doc_id}`;
                    }}
                  >
                    <MessageSquare size={16} />
                  </button>
                  <button
                    className="action-btn delete-btn"
                    title="Delete document"
                    onClick={() => handleDelete(doc.doc_id)}
                  >
                    <Trash2 size={16} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Drop Zone Overlay */}
      <div
        className={`drop-zone-overlay ${dragOverRef.current ? 'active' : ''}`}
        onDragOver={handleDragOver}
        onDragLeave={handleDragLeave}
        onDrop={handleDrop}
      >
        <div className="drop-zone-content">
          <Upload size={48} />
          <p>Drop documents here to upload</p>
        </div>
      </div>
    </div>
  );
};

export default DocumentsView;
