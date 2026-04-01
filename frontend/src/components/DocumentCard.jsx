import React from 'react';
import { FileText, Trash2 } from 'lucide-react';
import '../styles/DocumentCard.css';

const DocumentCard = ({ 
  document, 
  isSelected, 
  onSelect, 
  onDelete,
  showCheckbox = true,
  showActions = false 
}) => {
  return (
    <div className={`document-card ${isSelected ? 'selected' : ''}`}>
      <div className="card-thumbnail">
        <FileText size={48} className="pdf-icon" />
      </div>
      
      {showCheckbox && (
        <input
          type="checkbox"
          className="card-checkbox"
          checked={isSelected}
          onChange={onSelect}
        />
      )}

      <div className="card-content">
        <div className="card-header">
          <h3 className="card-title">{document.filename}</h3>
          <span className="card-badge">
            {document.metadata?.file_type || 'Document'} · {document.metadata?.page_count || 0} pages
          </span>
        </div>
        
        {document.description && (
          <p className="card-description">{document.description}</p>
        )}
        
        <div className="card-meta">
          <span className="meta-item">
            Uploaded {document.uploaded_at ? new Date(document.uploaded_at).toLocaleDateString() : 'recently'}
          </span>
        </div>
      </div>

      {showActions && (
        <div className="card-actions">
          <button
            onClick={onDelete}
            className="action-delete"
            title="Delete document"
          >
            <Trash2 size={16} />
          </button>
        </div>
      )}
    </div>
  );
};

export default DocumentCard;
