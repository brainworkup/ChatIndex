import { Routes, Route, Navigate } from 'react-router-dom'
import Sidebar from './components/Sidebar'
import NewChatView from './pages/NewChatView'
import ChatView from './pages/ChatView'
import DocumentsView from './pages/DocumentsView'
import './styles/App.css'
import './styles/globals.css'

function App() {
  return (
    <div className="app-container">
      <Sidebar />
      <main className="app-main">
        <Routes>
          <Route path="/" element={<Navigate to="/chat" replace />} />
          <Route path="/chat" element={<NewChatView />} />
          <Route path="/chat/:chatId" element={<ChatView />} />
          <Route path="/documents" element={<DocumentsView />} />
        </Routes>
      </main>
    </div>
  )
}

export default App
