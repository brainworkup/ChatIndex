import { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { Send, Upload, FileText } from 'lucide-react'
import DocumentCard from '../components/DocumentCard'
import apiClient from '../api/client'
import '../styles/NewChatView.css'

function NewChatView() {
  const navigate = useNavigate()
  const [documents, setDocuments] = useState([])
  const [selectedDocs, setSelectedDocs] = useState(new Set())
  const [message, setMessage] = useState('')
  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(false)
  const fileInputRef = useRef(null)
  const textareaRef = useRef(null)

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

  const toggleDocument = (docId) => {
    setSelectedDocs((prev) => {
      const newSet = new Set(prev)
      if (newSet.has(docId)) {
        newSet.delete(docId)
      } else {
        newSet.add(docId)
      }
      return newSet
    })
  }

  const handleSendMessage = async () => {
    if (!message.trim() || selectedDocs.size === 0) return

    const docIds = Array.from(selectedDocs)
    try {
      await apiClient.sendMessage(docIds, message)
      navigate(`/chat/new?docs=${docIds.join(',')}`, {
        state: { initialMessage: message },
      })
    } catch (err) {
      console.error('Failed to send message:', err)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && e.ctrlKey) {
      handleSendMessage()
    }
  }

  const handleUploadClick = () => {
    fileInputRef.current?.click()
  }

  const handleFileSelect = async (e) => {
    const files = Array.from(e.target.files || [])
    if (files.length === 0) return

    setUploading(true)
    try {
      await apiClient.uploadDocuments(files)
      await loadDocuments()
    } catch (err) {
      console.error('Upload failed:', err)
    } finally {
      setUploading(false)
      if (fileInputRef.current) {
        fileInputRef.current.value = ''
      }
    }
  }

  const handleDragOver = (e) => {
    e.preventDefault()
    e.stopPropagation()
  }

  const handleDropZoneDrop = (e) => {
    e.preventDefault()
    e.stopPropagation()
    const files = Array.from(e.dataTransfer?.files || [])
    if (fileInputRef.current) {
      const dataTransfer = new DataTransfer()
      files.forEach((file) => dataTransfer.items.add(file))
      fileInputRef.current.files = dataTransfer.files
      handleFileSelect({ target: { files: dataTransfer.files } })
    }
  }

  const handleTextareaInput = () => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto'
      textareaRef.current.style.height = `${Math.min(
        textareaRef.current.scrollHeight,
        120,
      )}px`
    }
  }

  return (
    <div className="new-chat-view">
      <div className="chat-content">
        {loading ? (
          <div className="loading-state">
            <div className="spinner" />
            <p>Loading documents...</p>
          </div>
        ) : (
          <>
            <div className="chat-header">
              <FileText size={24} />
              <h1>Select documents to start</h1>
            </div>

            {documents.length > 0 ? (
              <div className="documents-grid">
                {documents.map((doc) => (
                  <DocumentCard
                    key={doc.id}
                    doc={doc}
                    selected={selectedDocs.has(doc.id)}
                    onToggle={toggleDocument}
                  />
                ))}
              </div>
            ) : (
              <div className="empty-state">
                <Upload size={48} />
                <h2>No documents yet</h2>
                <p>Upload your first document to get started</p>
              </div>
            )}

            <div
              className="upload-zone"
              onClick={handleUploadClick}
              onDragOver={handleDragOver}
              onDrop={handleDropZoneDrop}
            >
              <Upload size={24} />
              <p>
                <strong>Upload Documents</strong>
              </p>
              <p className="upload-hint">
                Drag and drop files here, or click to browse
              </p>
              <input
                ref={fileInputRef}
                type="file"
                multiple
                onChange={handleFileSelect}
                style={{ display: 'none' }}
                accept=".pdf,.doc,.docx,.txt"
              />
            </div>
          </>
        )}
      </div>

      <div className="chat-input-area">
        <div className="input-container">
          <textarea
            ref={textareaRef}
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            onKeyDown={handleKeyDown}
            onInput={handleTextareaInput}
            placeholder="Ask a question..."
            className="input-textarea"
            rows={1}
          />
          <button
            className="send-button"
            onClick={handleSendMessage}
            disabled={
              !message.trim() || selectedDocs.size === 0 || uploading
            }
            title={
              selectedDocs.size === 0
                ? 'Select documents first'
                : 'Send (Ctrl+Enter)'
            }
          >
            <Send size={18} />
          </button>
        </div>
        {selectedDocs.size > 0 && (
          <div className="selected-count">
            {selectedDocs.size} document{selectedDocs.size !== 1 ? 's' : ''}{' '}
            selected
          </div>
        )}
      </div>
    </div>
  )
}

export default NewChatView
