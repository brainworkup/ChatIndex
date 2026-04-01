import { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { Upload, FileText, Trash2, MessageSquare, Search } from 'lucide-react'
import apiClient from '../api/client'
import '../styles/DocumentsView.css'

function DocumentsView() {
  const navigate = useNavigate()
  const [documents, setDocuments] = useState([])
  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [uploadProgress, setUploadProgress] = useState(0)
  const [searchQuery, setSearchQuery] = useState('')
  const [deleteConfirm, setDeleteConfirm] = useState(null)
  const fileInputRef = useRef(null)

  useEffect(() => {
    loadDocuments()
  }, [])

  const loadDocuments = async () => {
    try {
      const data = await apiClient.fetchDocuments()
      setDocuments(data)
      setLoading(false)
    } catch (err) {
      console.error('Failed to load documents:', err)
      setLoading(false)
    }
  }

  const handleUploadClick = () => {
    fileInputRef.current?.click()
  }

  const handleFileSelect = async (e) => {
    const files = Array.from(e.target.files || [])
    if (files.length === 0) return

    setUploading(true)
    setUploadProgress(0)

    try {
      await apiClient.uploadDocuments(files)
      setUploadProgress(100)
      setTimeout(() => {
        setUploading(false)
        setUploadProgress(0)
        loadDocuments()
      }, 500)
    } catch (err) {
      console.error('Upload failed:', err)
      setUploading(false)
      setUploadProgress(0)
    } finally {
      if (fileInputRef.current) {
        fileInputRef.current.value = ''
      }
    }
  }

  const handleDeleteClick = (docId) => {
    setDeleteConfirm(docId)
  }

  const handleDeleteConfirm = async () => {
    if (!deleteConfirm) return

    try {
      await apiClient.deleteDocument(deleteConfirm)
      setDocuments((prev) => prev.filter((doc) => doc.id !== deleteConfirm))
      setDeleteConfirm(null)
    } catch (err) {
      console.error('Failed to delete document:', err)
    }
  }

  const handleChatClick = (docId) => {
    navigate(`/chat?docs=${docId}`)
  }

  const formatDate = (dateString) => {
    const date = new Date(dateString)
    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      year: 'numeric',
    })
  }

  const filteredDocuments = documents.filter(
    (doc) =>
      doc.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      (doc.description &&
        doc.description.toLowerCase().includes(searchQuery.toLowerCase())),
  )

  return (
    <div className="documents-view">
      <div className="documents-header">
        <h1>My Documents</h1>
      </div>

      <div className="documents-toolbar">
        <button
          className="upload-btn"
          onClick={handleUploadClick}
          disabled={uploading}
        >
          <Upload size={18} />
          Upload Documents
        </button>

        <div className="search-box">
          <Search size={18} />
          <input
            type="text"
            placeholder="Search documents..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>

        <input
          ref={fileInputRef}
          type="file"
          multiple
          onChange={handleFileSelect}
          style={{ display: 'none' }}
          accept=".pdf,.doc,.docx,.txt"
        />
      </div>

      {uploading && (
        <div className="upload-progress">
          <div className="progress-bar">
            <div
              className="progress-fill"
              style={{ width: `${uploadProgress}%` }}
            />
          </div>
          <p>Uploading documents...</p>
        </div>
      )}

      <div className="documents-content">
        {loading ? (
          <div className="loading-state">
            <div className="spinner" />
            <p>Loading documents...</p>
          </div>
        ) : filteredDocuments.length === 0 && documents.length === 0 ? (
          <div className="empty-state">
            <Upload size={48} />
            <h2>No documents yet</h2>
            <p>Upload your first document to get started</p>
            <button className="empty-upload-btn" onClick={handleUploadClick}>
              <Upload size={18} />
              Upload a Document
            </button>
          </div>
        ) : filteredDocuments.length === 0 ? (
          <div className="empty-search">
            <FileText size={32} />
            <p>No documents match your search</p>
          </div>
        ) : (
          <div className="documents-list">
            <div className="list-header">
              <span className="col-name">Document</span>
              <span className="col-info">Info</span>
              <span className="col-actions">Actions</span>
            </div>
            {filteredDocuments.map((doc) => (
              <div key={doc.id} className="document-row">
                <div className="col-name">
                  <div className="doc-info">
                    <FileText size={20} />
                    <div>
                      <h3 className="doc-name">{doc.name}</h3>
                      {doc.description && (
                        <p className="doc-description">{doc.description}</p>
                      )}
                    </div>
                  </div>
                </div>

                <div className="col-info">
                  <div className="info-items">
                    <span className="info-badge">
                      {doc.pages || '?'} Pages
                    </span>
                    {doc.uploadedAt && (
                      <span className="info-date">
                        {formatDate(doc.uploadedAt)}
                      </span>
                    )}
                  </div>
                </div>

                <div className="col-actions">
                  <button
                    className="action-btn chat-btn"
                    onClick={() => handleChatClick(doc.id)}
                    title="Start a chat with this document"
                  >
                    <MessageSquare size={16} />
                    Chat
                  </button>
                  <button
                    className="action-btn delete-btn"
                    onClick={() => handleDeleteClick(doc.id)}
                    title="Delete this document"
                  >
                    <Trash2 size={16} />
                  </button>
                </div>

                {deleteConfirm === doc.id && (
                  <div className="delete-confirm">
                    <p>Delete this document?</p>
                    <div className="confirm-actions">
                      <button
                        className="btn btn-danger"
                        onClick={handleDeleteConfirm}
                      >
                        Delete
                      </button>
                      <button
                        className="btn btn-secondary"
                        onClick={() => setDeleteConfirm(null)}
                      >
                        Cancel
                      </button>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}

export default DocumentsView
