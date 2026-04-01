import React, { useState } from 'react';
import { BrowserRouter, Routes, Route, Navigate, useNavigate } from 'react-router-dom';
import Sidebar from './components/Sidebar';
import SettingsModal from './components/SettingsModal';
import ChatView from './pages/ChatView';
import NewChatView from './pages/NewChatView';
import DocumentsView from './pages/DocumentsView';
import './styles/globals.css';
import './styles/App.css';

function AppContent() {
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [recentChats] = useState([]);
  const navigate = useNavigate();

  const handleNewChat = () => {
    navigate('/chat');
  };

  return (
    <div className="app-layout">
      <Sidebar
        recentChats={recentChats}
        onNewChat={handleNewChat}
        onOpenSettings={() => setSettingsOpen(true)}
      />
      <div className="app-main">
        <Routes>
          <Route path="/" element={<Navigate to="/chat" replace />} />
          <Route path="/chat" element={<NewChatView />} />
          <Route path="/chat/:chatId" element={<ChatView />} />
          <Route path="/documents" element={<DocumentsView />} />
          <Route path="/settings" element={<Navigate to="/documents" replace />} />
        </Routes>
      </div>
      <SettingsModal isOpen={settingsOpen} onClose={() => setSettingsOpen(false)} />
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <AppContent />
    </BrowserRouter>
  );
}

export default App;
