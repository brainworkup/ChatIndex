import React, { useState, useEffect, useRef } from 'react';
import { useParams } from 'react-router-dom';
import { Send, Loader, Plus } from 'lucide-react';
import ChatBubble from '../components/ChatBubble';
import apiClient from '../api/client';
import '../styles/ChatView.css';

const ChatView = () => {
  const { chatId } = useParams();
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [selectedDocs, setSelectedDocs] = useState([]);
  const messagesEndRef = useRef(null);

  useEffect(() => {
    if (chatId) {
      loadChat();
    }
  }, [chatId]);

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  const loadChat = async () => {
    try {
      const history = await apiClient.getChatHistory(chatId);
      setMessages(history.messages || []);
      setSelectedDocs(history.doc_ids || []);
    } catch (err) {
      console.error('Failed to load chat:', err);
    }
  };

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!input.trim()) return;

    const userMessage = { role: 'user', content: input };
    setMessages((prev) => [...prev, userMessage]);
    setInput('');
    setIsLoading(true);

    try {
      const response = await apiClient.sendMessage(selectedDocs, input, chatId);
      const assistantMessage = {
        role: 'assistant',
        content: response.message,
        citations: response.citations || [],
        thinking_time: response.thinking_time,
      };
      setMessages((prev) => [...prev, assistantMessage]);
    } catch (err) {
      const errorMessage = {
        role: 'assistant',
        content: 'Sorry, there was an error processing your message.',
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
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
    <div className="chat-view">
      {/* Top Bar */}
      <div className="chat-topbar">
        <div className="topbar-content">
          <h2>Chat</h2>
          {selectedDocs.length > 0 && (
            <div className="selected-docs">
              <span className="docs-label">Documents:</span>
              {selectedDocs.map((doc) => (
                <span key={doc} className="doc-badge">
                  {doc}
                </span>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Messages Area */}
      <div className="messages-container">
        {messages.length === 0 ? (
          <div className="empty-state">
            <h3>Start a conversation</h3>
            <p>Select documents and ask a question to begin</p>
          </div>
        ) : (
          <div className="messages-list">
            {messages.map((msg, idx) => (
              <ChatBubble
                key={idx}
                message={msg.content}
                isUser={msg.role === 'user'}
                citations={msg.citations}
              />
            ))}
            {isLoading && (
              <div className="loading-indicator">
                <Loader size={20} className="spinner" />
              <span>Thinking...</span>
            </div>
          )}
            <div ref={messagesEndRef} />
          </div>
        )}
      </div>

      {/* Chat Input Area */}
      <div className="chat-input-area">
        <form onSubmit={handleSendMessage} className="input-form">
          <textarea
            value={input}
            onChange={handleInputChange}
            placeholder="Ask a question about your documents..."
            className="chat-textarea"
            disabled={isLoading}
          />
          <div className="input-footer">
            <button
              type="button"
              className="btn-add-docs"
              title="Add more documents"
            >
              <Plus size={16} />
              Add Documents
            </button>
            <button
              type="submit"
              className="btn-send"
              disabled={isLoading || !input.trim()}
            >
              <Send size={18} />
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

export default ChatView;
