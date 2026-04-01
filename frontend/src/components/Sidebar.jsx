import React, { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import {
  Plus,
  FileText,
  MessageSquare,
  Settings,
  ChevronDown,
  Zap,
} from 'lucide-react';
import '../styles/Sidebar.css';

const Sidebar = ({ recentChats = [], onNewChat, onOpenSettings }) => {
  const location = useLocation();
  const [expandedChats, setExpandedChats] = useState(true);

  const isActive = (path) => location.pathname === path;

  return (
    <div className="sidebar">
      {/* Logo */}
      <div className="sidebar-logo">
        <Zap size={24} className="logo-icon" />
        <span className="logo-text">ChatIndex</span>
      </div>

      {/* New Chat Button */}
      <button className="new-chat-btn" onClick={onNewChat}>
        <Plus size={18} />
        New Chat
      </button>

      {/* Navigation */}
      <nav className="sidebar-nav">
        <Link
          to="/documents"
          className={`nav-item ${isActive('/documents') ? 'active' : ''}`}
        >
          <FileText size={18} />
          <span>Documents</span>
        </Link>
      </nav>

      {/* Divider */}
      <div className="sidebar-divider"></div>

      {/* Chats Section */}
      <div className="sidebar-section">
        <button
          className="section-header"
          onClick={() => setExpandedChats(!expandedChats)}
        >
          <MessageSquare size={16} />
          <span>Chats</span>
          <ChevronDown
            size={16}
            className={`chevron ${expandedChats ? 'expanded' : ''}`}
          />
        </button>

        {expandedChats && (
          <div className="chat-list">
            {recentChats.length === 0 ? (
              <p className="empty-state">No chats yet</p>
            ) : (
              recentChats.map((chat) => (
                <Link
                  key={chat.id}
                  to={`/chat/${chat.id}`}
                  className={`chat-item ${isActive(`/chat/${chat.id}`) ? 'active' : ''}`}
                  title={chat.title}
                >
                  <span className="chat-title">{chat.title}</span>
                </Link>
              ))
            )}
          </div>
        )}
      </div>

      {/* Spacer */}
      <div className="sidebar-spacer"></div>

      {/* Settings */}
      <button
        type="button"
        className={`sidebar-footer-item ${isActive('/settings') ? 'active' : ''}`}
        onClick={onOpenSettings}
      >
        <Settings size={18} />
        <span>Settings</span>
      </button>
    </div>
  );
};

export default Sidebar;
