import { useState, useEffect, useRef } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { Send, Download, ChevronDown } from 'lucide-react'
import ChatBubble from '../components/ChatBubble'
import apiClient from '../api/client'
import '../styles/ChatView.css'

function ChatView() {
  const { chatId } = useParams()
  const [searchParams] = useSearchParams()
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(true)
  const [waiting, setWaiting] = useState(false)
  const [documents, setDocuments] = useState([])
  const [exportOpen, setExportOpen] = useState(false)
  const messagesEndRef = useRef(null)
  const textareaRef = useRef(null)

  const docIds = searchParams.get('docs')?.split(',') || []

  useEffect(() => {
    loadChatHistory()
    loadDocuments()
  }, [docIds])

  useEffect(() => {
    scrollToBottom()
  }, [messages])

  const loadChatHistory = async () => {
    try {
      const data = await apiClient.getChatHistory(docIds)
      setMessages(data.messages || [])
      setLoading(false)
    } catch (err) {
      console.error('Failed to load chat history:', err)
      setLoading(false)
    }
  }

  const loadDocuments = async () => {
    try {
      const data = await apiClient.fetchDocuments()
      const filtered = data.filter((doc) => docIds.includes(doc.id))
      setDocuments(filtered)
    } catch (err) {
      console.error('Failed to load documents:', err)
    }
  }

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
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

  const handleSendMessage = async () => {
    if (!input.trim() || waiting) return

    const userMessage = input.trim()
    setInput('')
    setWaiting(true)

    // Add user message immediately
    setMessages((prev) => [
      ...prev,
      { role: 'user', content: userMessage, timestamp: new Date().toLocaleTimeString() },
    ])

    try {
      const response = await apiClient.sendMessage(docIds, userMessage)
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: response.response,
          sources: response.sources,
          timestamp: new Date().toLocaleTimeString(),
        },
      ])
    } catch (err) {
      console.error('Failed to send message:', err)
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: `Error: ${err.message}`,
          timestamp: new Date().toLocaleTimeString(),
        },
      ])
    } finally {
      setWaiting(false)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && e.ctrlKey) {
      handleSendMessage()
    }
  }

  const handleExport = async (format) => {
    try {
      const blob = await apiClient.exportReport(docIds, format)
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `chat-export.${format === 'markdown' ? 'md' : format}`
      document.body.appendChild(a)
      a.click()
      window.URL.revokeObjectURL(url)
      document.body.removeChild(a)
      setExportOpen(false)
    } catch (err) {
      console.error('Export failed:', err)
    }
  }

  return (
    <div className="chat-view">
      <div className="chat-top-bar">
        <div className="top-bar-left">
          <h2>Chat</h2>
          <div className="doc-badges">
            {documents.map((doc) => (
              <span key={doc.id} className="doc-badge">
                {doc.name}
              </span>
            ))}
          </div>
        </div>

        <div className="top-bar-right">
          <div className="export-dropdown">
            <button
              className="export-button"
              onClick={() => setExportOpen(!exportOpen)}
            >
              <Download size={18} />
              Export
              <ChevronDown size={16} />
            </button>
            {exportOpen && (
              <div className="export-menu">
                <button onClick={() => handleExport('markdown')}>
                  Markdown
                </button>
                <button onClick={() => handleExport('html')}>
                  HTML
                </button>
                <button onClick={() => handleExport('docx')}>
                  Word (DOCX)
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="messages-container">
        {loading ? (
          <div className="loading-state">
            <div className="spinner" />
            <p>Loading conversation...</p>
          </div>
        ) : messages.length === 0 ? (
          <div className="empty-chat">
            <h3>Start a conversation</h3>
            <p>Ask questions about the selected documents</p>
          </div>
        ) : (
          <div className="messages-list">
            {messages.map((msg, idx) => (
              <ChatBubble
                key={idx}
                role={msg.role}
                content={msg.content}
                timestamp={msg.timestamp}
                sources={msg.sources}
              />
            ))}
            {waiting && (
              <div className="thinking-indicator">
                <div className="dot" />
                <div className="dot" />
                <div className="dot" />
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      <div className="chat-input-area">
        <div className="input-container">
          <textarea
            ref={textareaRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            onInput={handleTextareaInput}
            placeholder="Ask a question..."
            className="input-textarea"
            rows={1}
            disabled={waiting}
          />
          <button
            className="send-button"
            onClick={handleSendMessage}
            disabled={!input.trim() || waiting}
            title="Send (Ctrl+Enter)"
          >
            <Send size={18} />
          </button>
        </div>
      </div>
    </div>
  )
}

export default ChatView
