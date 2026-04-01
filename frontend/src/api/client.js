const API_BASE = '/api';

export const apiClient = {
  async fetchDocuments() {
    const res = await fetch(`${API_BASE}/documents`);
    if (!res.ok) throw new Error('Failed to fetch documents');
    return res.json();
  },

  async uploadDocuments(files) {
    const formData = new FormData();
    files.forEach(f => formData.append('files', f));
    const res = await fetch(`${API_BASE}/documents/upload`, { method: 'POST', body: formData });
    if (!res.ok) throw new Error('Failed to upload documents');
    return res.json();
  },

  async deleteDocument(docId) {
    const res = await fetch(`${API_BASE}/documents/${docId}`, { method: 'DELETE' });
    if (!res.ok) throw new Error('Failed to delete document');
    return res.json();
  },

  async getDocumentTree(docId) {
    const res = await fetch(`${API_BASE}/documents/${docId}/tree`);
    if (!res.ok) throw new Error('Failed to fetch tree');
    return res.json();
  },

  async sendMessage(docIds, message) {
    const res = await fetch(`${API_BASE}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ doc_ids: docIds, message }),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Chat failed');
    }
    return res.json();
  },

  async getChatHistory(docIds = null) {
    const params = docIds ? `?doc_ids=${docIds.join(',')}` : '';
    const res = await fetch(`${API_BASE}/chat/history${params}`);
    if (!res.ok) throw new Error('Failed to fetch history');
    return res.json();
  },

  async clearChatHistory() {
    const res = await fetch(`${API_BASE}/chat/history`, { method: 'DELETE' });
    if (!res.ok) throw new Error('Failed to clear history');
    return res.json();
  },

  async getSettings() {
    const res = await fetch(`${API_BASE}/settings`);
    if (!res.ok) throw new Error('Failed to fetch settings');
    return res.json();
  },

  async updateSettings(settings) {
    const res = await fetch(`${API_BASE}/settings`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(settings),
    });
    if (!res.ok) throw new Error('Failed to update settings');
    return res.json();
  },

  async exportReport(docIds, format = 'markdown') {
    const res = await fetch(`${API_BASE}/export`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ doc_ids: docIds, format }),
    });
    if (!res.ok) throw new Error('Export failed');
    return res.blob();
  },
};

export default apiClient;
