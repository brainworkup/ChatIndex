import { useState } from 'react'
import { NavLink } from 'react-router-dom'
import { Plus, FileText, MessageSquare, Settings, ChevronDown, BrainCircuit } from 'lucide-react'
import SettingsModal from './SettingsModal'
import '../styles/Sidebar.css'

function Sidebar() {
  const [showSettings, setShowSettings] = useState(false)
  const [showChatsMenu, setShowChatsMenu] = useState(true)
  const [recentChats] = useState([
    { id: '1', title: 'React Hooks Best Practices' },
    { id: '2', title: 'API Design Patterns' },
    { id: '3', title: 'Testing Strategies for React' },
  ])

  return (
    <>
      <aside className="sidebar">
        {/* Logo */}
        <div className="sidebar-header">
          <div className="sidebar-logo">
            <BrainCircuit size={24} />
            <span>ChatIndex</span>
          </div>
        </div>

        {/* New Chat Button */}
        <NavLink to="/chat" className="sidebar-new-chat">
          <Plus size={18} />
          New Chat
        </NavLink>

        {/* Navigation */}
        <nav className="sidebar-nav">
          <NavLink
            to="/documents"
            className={({ isActive }) =>
              `sidebar-nav-item ${isActive ? 'active' : ''}`
            }
          >
            <FileText size={18} />
            Documents
          </NavLink>
        </nav>

        <div className="sidebar-divider" />

        {/* Chats Section */}
        <div className="sidebar-section">
          <button
            className="sidebar-section-header"
            onClick={() => setShowChatsMenu(!showChatsMenu)}
          >
            <span>Chats</span>
            <ChevronDown
              size={16}
              className={`chevron ${showChatsMenu ? 'open' : ''}`}
            />
          </button>

          {showChatsMenu && (
            <div className="sidebar-chat-list">
              {recentChats.map((chat) => (
                <NavLink
                  key={chat.id}
                  to={`/chat/${chat.id}`}
                  className={({ isActive }) =>
                    `sidebar-chat-item ${isActive ? 'active' : ''}`
                  }
                  title={chat.title}
                >
                  <MessageSquare size={16} />
                  <span>{chat.title}</span>
                </NavLink>
              ))}
            </div>
          )}
        </div>

        {/* Settings Button */}
        <button
          className="sidebar-settings"
          onClick={() => setShowSettings(true)}
          title="Settings"
        >
          <Settings size={18} />
        </button>
      </aside>

      {showSettings && (
        <SettingsModal onClose={() => setShowSettings(false)} />
      )}
    </>
  )
}

export default Sidebar
