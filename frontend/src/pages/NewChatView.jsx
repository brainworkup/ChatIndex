import React, { useState, useEffect, useRef } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Send, Upload, FileText } from 'lucide-react';
import DocumentCard from '../components/DocumentCard';
import apiClient from '../api/client';
import '../styles/NewChatView.css';

const NewChatView = () => {
  const [searchParams] = useSearchParams();
  const [documents, setDocuments] = useState([]);
  const [selectedDocs, setSelectedDocs] = useState(new Set());
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const fileInputRef = useRef(null);
  const dragOverRef = useRef(false);

  useEffect(() => {
    loadDocuments();
  }, []);

  const loadDocuments = async () => {
    try {
      const docs = await apiClient.fetchDocuments();
      setDocuments(docs);
      const initialDocs = searchParams.get('docs');
      if (initialDocs) {
        setSelectedDocs(new Set(initialDocs.split(',').filter(Boolean)));
      }
    } catch (err) {
      console.error('Failed to load documents:', err);
    }
  };

  const toggleDocumentSelection = (docId) => {
    setSelectedDocs((prev) => {
      const newSet = new Set(prev);
      if (newSet.has(docId)) {
        newSet.delete(docId);
      } else {
        newSet.add(docId);
      }
      return newSet;
    });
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

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!input.trim() || selectedDocs.size === 0 || isLoading) return;

    setIsLoading(true);
    try {
      const response = await apiClient.sendMessage(
        Array.from(selectedDocs),
        input
      );
      window.location.href = `/chat/${response.conversation_id}`;
    } catch (err) {
      console.error('Failed to send message:', err);
      setIsLoading(false);
    }
  };

  const handleInputChange = (e) => {
    const textarea = e.target;
    setInput(textarea.value);
    textarea.style.height = 'auto';
    textarea.style.height = Math.min(textarea.scrollHeight, 200) + 'px';
  };

  return (
    <div className="new-chat-view">
      <div className="new-chat-container">
        {/* Header */}
        <div className="new-chat-header">
          <div className="header-icon">
            <FileText size={28} />
          </div>
          <h1>Select documents to start</h1>
          <p className="header-subtitle">
            Choose one or more documents to ask questions about
          </p>
        </div>

        {/* Documents Grid */}
        {documents.length > 0 && (
          <div className="documents-section">
            <h2 className="section-title">Your Documents</h2>
            <div className="documents-grid">
              {documents.map((doc) => (
                <DocumentCard
                  key={doc.doc_id}
                  document={doc}
                  isSelected={selectedDocs.has(doc.doc_id)}
                  onSelect={() => toggleDocumentSelection(doc.doc_id)}
                  showCheckbox={true}
                />
              ))}
            </div>
          </div>
        )}

        {/* Upload Area */}
        <div className="upload-section">
          <h2 className="section-title">
            {documents.length > 0 ? 'Add more documents' : 'No documents yet'}
          </h2>
          <div
            className={`upload-dropzone ${dragOverRef.current ? 'dragging' : ''}`}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
          >
            <Upload size={32} className="upload-icon" />
            <p className="upload-text">
              Drag and drop documents here, or
              <button
                type="button"
                className="upload-link"
                onClick={() => fileInputRef.current?.click()}
              >
                click to select
              </button>
            </p>
            <p className="upload-hint">
              Supported: PDF, DOCX, TXT (Max 100MB per file)
            </p>
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".pdf,.docx,.txt"
              onChange={handleFilesSelected}
              className="hidden-input"
            />
          </div>

          {uploadProgress > 0 && uploadProgress < 100 && (
            <div className="upload-progress">
              <div
                className="progress-bar"
                style={{ width: `${uploadProgress}%` }}
              ></div>
            </div>
          )}
        </div>

        {/* Spacer */}
        <div className="spacer"></div>

        {/* Chat Input */}
        <div className="chat-input-section">
          <form onSubmit={handleSendMessage} className="input-form">
            <textarea
              value={input}
              onChange={handleInputChange}
              placeholder="Ask a question about your documents..."
              className="chat-input"
              disabled={isLoading || selectedDocs.size === 0}
            />
            <div className="input-footer">
              <span className="selection-info">
                {selectedDocs.size > 0
                  ? `${selectedDocs.size} document${selectedDocs.size !== 1 ? 's' : ''} selected`
                  : 'Select documents to begin'}
              </span>
              <button
                type="submit"
                className="send-button"
                disabled={isLoading || !input.trim() || selectedDocs.size === 0}
              >
                <Send size={18} />
              </button>
            </div>
          </form>
        </div>
      </div>
    </div>
  );
};

export default NewChatView;
