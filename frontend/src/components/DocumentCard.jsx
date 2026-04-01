import { FileText } from 'lucide-react'
import '../styles/DocumentCard.css'

function DocumentCard({ doc, selected, onToggle }) {
  return (
    <div
      className={`document-card ${selected ? 'selected' : ''}`}
      onClick={() => onToggle(doc.id)}
    >
      <div className="card-checkbox">
        <input
          type="checkbox"
          checked={selected}
          onChange={() => onToggle(doc.id)}
          onClick={(e) => e.stopPropagation()}
        />
      </div>

      <div className="card-icon-area">
        <FileText size={32} />
      </div>

      <div className="card-content">
        <h3 className="card-filename">{doc.name}</h3>
        {doc.description && (
          <p className="card-description">{doc.description}</p>
        )}
        <div className="card-meta">
          <span className="card-badge">
            {doc.type?.toUpperCase() || 'PDF'} / {doc.pages || '?'} Pages
          </span>
        </div>
      </div>
    </div>
  )
}

export default DocumentCard
