# ChatIndex Frontend

A modern, dark-themed React frontend for ChatIndex - a document intelligence chat application inspired by PageIndex.

## Features

- **Document Management**: Upload, organize, and manage multiple documents
- **Smart Chat Interface**: Ask questions about your documents and get intelligent responses
- **Source Citations**: Inline citations showing which documents were referenced
- **Markdown Support**: Full markdown rendering in chat responses
- **Dark Theme**: Beautiful dark aesthetic matching PageIndex
- **Responsive Design**: Optimized for desktop with smooth interactions
- **Real-time Updates**: Live message streaming and instant feedback

## Project Structure

```
src/
├── components/          # Reusable UI components
│   ├── ChatBubble.jsx
│   ├── DocumentCard.jsx
│   ├── Sidebar.jsx
│   └── SettingsModal.jsx
├── pages/              # Full page views
│   ├── ChatView.jsx
│   ├── NewChatView.jsx
│   └── DocumentsView.jsx
├── api/
│   └── client.js       # API client with fetch functions
├── styles/
│   ├── globals.css     # Global theme and utilities
│   ├── App.css
│   └── [Component].css # Component-specific styles
├── App.jsx             # Main app with routing
└── main.jsx            # React entry point
```

## Setup

### Prerequisites
- Node.js 16+
- npm or yarn

### Installation

```bash
cd frontend
npm install
```

### Development

```bash
npm run dev
```

The app will start on `http://localhost:5173` and proxy API requests to `http://localhost:8080`.

### Build

```bash
npm run build
```

Output goes to `dist/` directory.

## Architecture

### Components

**Sidebar.jsx**
- Navigation sidebar with logo, new chat button, documents link
- Recent chats list with collapsible sections
- Settings access

**ChatView.jsx**
- Main chat interface for active conversations
- Message display with markdown rendering
- Document selector at top
- Chat input with auto-growing textarea
- Loading indicators and citations

**NewChatView.jsx**
- Initial screen for starting new conversations
- Document selection grid
- Drag-and-drop upload zone
- Chat input to begin conversation

**DocumentsView.jsx**
- Document management dashboard
- Search and filter documents
- Upload with progress tracking
- Delete and chat actions per document

**ChatBubble.jsx**
- Individual message rendering
- User vs assistant message styling
- Markdown support for assistant messages
- Copy button and citation badges

**SettingsModal.jsx**
- LLM provider configuration
- Model selection
- API key and base URL inputs

### Styling

- **Color Scheme**: Dark theme with indigo accent (#6366f1)
- **Font**: Inter from Google Fonts
- **Spacing**: 8px base unit for consistency
- **Transitions**: Smooth 150-300ms easing
- **Shadows**: Subtle elevation shadows

### API Integration

All API calls go through `/api/client.js`:

```javascript
// Documents
apiClient.fetchDocuments()
apiClient.uploadDocuments(files)
apiClient.deleteDocument(docId)

// Chat
apiClient.sendMessage(docIds, message, conversationId)
apiClient.getChatHistory(conversationId)

// Settings
apiClient.getSettings()
apiClient.updateSettings(settings)

// Export
apiClient.exportReport(docIds, format)
```

## Routing

- `/` → Redirects to `/chat`
- `/chat` → New chat view with document selection
- `/chat/:chatId` → Active chat conversation
- `/documents` → Document management
- `/settings` → Settings (currently navigates to documents)

## Performance Optimizations

- Lazy component rendering
- Memoized callbacks
- Virtualized scrolling in message lists
- Optimized CSS animations
- Efficient re-renders with React.memo

## Browser Support

- Chrome/Edge 90+
- Firefox 88+
- Safari 14+

## Known Limitations

- Document tree view not yet implemented
- Export functionality is basic (markdown only)
- Real-time streaming uses polling (not WebSocket)

## Future Enhancements

- Document preview in sidebar
- Conversation search
- Advanced export options (PDF, Word, HTML)
- Theme customization
- Mobile app version
- Voice input
- Collaboration features

## License

Private - ChatIndex
