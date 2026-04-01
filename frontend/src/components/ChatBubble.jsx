import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import RemarkGfm from 'remark-gfm';
import { Copy, Check, FileText } from 'lucide-react';
import '../styles/ChatBubble.css';

const ChatBubble = ({ message, isUser, citations = [] }) => {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(message);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  if (isUser) {
    return (
      <div className="chat-bubble user-bubble">
        <div className="bubble-content">
          {message}
        </div>
      </div>
    );
  }

  return (
    <div className="chat-bubble assistant-bubble">
      <div className="bubble-avatar">A</div>
      <div className="bubble-main">
        <div className="bubble-content">
          <ReactMarkdown 
            remarkPlugins={[RemarkGfm]}
            components={{
              code: ({ node, inline, className, children, ...props }) => {
                const match = /language-(\w+)/.exec(className || '');
                return !inline && match ? (
                  <pre className="code-block">
                    <code className={className} {...props}>
                      {children}
                    </code>
                  </pre>
                ) : (
                  <code className="inline-code" {...props}>
                    {children}
                  </code>
                );
              },
              table: ({ children }) => (
                <table className="markdown-table">{children}</table>
              ),
            }}
          >
            {message}
          </ReactMarkdown>
        </div>
        
        {citations.length > 0 && (
          <div className="bubble-citations">
            {citations.map((citation, idx) => (
              <span key={idx} className="citation-badge">
                <FileText size={12} />
                {citation}
              </span>
            ))}
          </div>
        )}
        
        <div className="bubble-actions">
          <button 
            onClick={handleCopy}
            className="action-button"
            title="Copy message"
          >
            {copied ? (
              <Check size={16} />
            ) : (
              <Copy size={16} />
            )}
          </button>
        </div>
      </div>
    </div>
  );
};

export default ChatBubble;
