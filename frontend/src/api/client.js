// API Client for ChatIndex
const API_BASE = '/api';

export const apiClient = {
  // Documents API
  async fetchDocuments() {
    const response = await fetch(`${API_BASE}/documents`);
    if (!response.ok) throw new Error('Failed to fetch documents');
    const payload = await response.json();
    return payload.documents || [];
  },

  async uploadDocuments(files) {
    const formData = new FormData();
    files.forEach((file) => {
      formData.append('files', file);
    });

    const response = await fetch(`${API_BASE}/documents/upload`, {
      method: 'POST',
      body: formData,
    });
    if (!response.ok) throw new Error('Failed to upload documents');
    return response.json();
  },

  async deleteDocument(docId) {
    const response = await fetch(`${API_BASE}/documents/${docId}`, {
      method: 'DELETE',
    });
    if (!response.ok) throw new Error('Failed to delete document');
    return response.json();
  },

  async getDocumentTree(docId) {
    const response = await fetch(`${API_BASE}/documents/${docId}/tree`);
    if (!response.ok) throw new Error('Failed to fetch document tree');
    return response.json();
  },

  // Chat API
  async sendMessage(docIds, message, conversationId = null) {
    const response = await fetch(`${API_BASE}/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        doc_ids: docIds,
        message,
        conversation_id: conversationId,
      }),
    });
    if (!response.ok) {
      const err = await response.json().catch(() => ({}));
      throw new Error(err.detail || 'Failed to send message');
    }
    const payload = await response.json();
    return {
      ...payload,
      message: payload.message || payload.response || '',
      citations: payload.citations || (payload.sources || []).map((source) => ({ source })),
    };
  },

  async getChatHistory(conversationId = null, docIds = null) {
    const search = new URLSearchParams();
    if (conversationId) {
      search.set('conversation_id', conversationId);
    }
    if (docIds?.length) {
      search.set('doc_ids', docIds.join(','));
    }
    const params = search.toString() ? `?${search.toString()}` : '';
    const response = await fetch(`${API_BASE}/chat/history${params}`);
    if (!response.ok) throw new Error('Failed to fetch chat history');
    return response.json();
  },

  // Settings API
  async getSettings() {
    const response = await fetch(`${API_BASE}/settings`);
    if (!response.ok) throw new Error('Failed to fetch settings');
    const payload = await response.json();
    return payload.config || payload;
  },

  async updateSettings(settings) {
    const response = await fetch(`${API_BASE}/settings`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(settings),
    });
    if (!response.ok) throw new Error('Failed to update settings');
    return response.json();
  },

  // Export API
  async exportReport(docIds, format = 'markdown') {
    const response = await fetch(`${API_BASE}/export`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        doc_ids: docIds,
        format,
      }),
    });
    if (!response.ok) throw new Error('Failed to export report');
    return response.blob();
  },
};

export default apiClient;
