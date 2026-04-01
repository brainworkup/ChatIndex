import { useState } from 'react'
import { Copy, Check, Brain } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import '../styles/ChatBubble.css'

function ChatBubble({ role, content, timestamp, sources }) {
  const [copied, setCopied] = useState(false)

  const handleCopy = () => {
    navigator.clipboard.writeText(content)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  if (role === 'user') {
    return (
      <div className="chat-bubble-wrapper user">
        <div className="chat-bubble user-bubble">
          <div className="bubble-content">{content}</div>
          {timestamp && <div className="bubble-timestamp">{timestamp}</div>}
        </div>
      </div>
    )
  }

  return (
    <div className="chat-bubble-wrapper assistant">
      <div className="assistant-avatar">
        <Brain size={20} />
      </div>
      <div className="chat-bubble assistant-bubble">
        <div className="bubble-content markdown-content">
          <ReactMarkdown remarkPlugins={[remarkGfm]}>{content}</ReactMarkdown>
        </div>
        {timestamp && <div className="bubble-timestamp">{timestamp}</div>}
        {sources && sources.length > 0 && (
          <div className="bubble-sources">
            {sources.map((source, idx) => (
              <span key={idx} className="source-badge">
                {source}
              </span>
            ))}
          </div>
        )}
      </div>
      <button
        className="copy-button"
        onClick={handleCopy}
        title="Copy message"
      >
        {copied ? <Check size={16} /> : <Copy size={16} />}
      </button>
    </div>
  )
}

export default ChatBubble
