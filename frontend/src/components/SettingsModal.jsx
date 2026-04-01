import React, { useState, useEffect } from 'react';
import { X, Check } from 'lucide-react';
import apiClient from '../api/client';
import '../styles/SettingsModal.css';

const SettingsModal = ({ isOpen, onClose }) => {
  const [settings, setSettings] = useState({
    provider: 'ollama',
    model: '',
    api_key: '',
    base_url: 'http://localhost:11434',
  });
  const [status, setStatus] = useState('idle');
  const [message, setMessage] = useState('');

  useEffect(() => {
    if (isOpen) {
      loadSettings();
    }
  }, [isOpen]);

  const loadSettings = async () => {
    try {
      const data = await apiClient.getSettings();
      setSettings({
        provider: data.provider || 'ollama',
        model: data.openai?.model || data.anthropic?.model || data.ollama?.model || data.lm_studio?.model || '',
        api_key: '',
        base_url: data.ollama?.base_url || data.lm_studio?.base_url || 'http://localhost:11434',
      });
    } catch (err) {
      setMessage('Failed to load settings');
    }
  };

  const handleChange = (field, value) => {
    setSettings((prev) => ({ ...prev, [field]: value }));
  };

  const handleSave = async () => {
    setStatus('saving');
    try {
      await apiClient.updateSettings(settings);
      setStatus('success');
      setMessage('Settings saved');
      setTimeout(() => {
        setStatus('idle');
        onClose();
      }, 1500);
    } catch (err) {
      setStatus('error');
      setMessage('Failed to save settings');
    }
  };

  if (!isOpen) return null;

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h2>LLM Settings</h2>
          <button className="modal-close" onClick={onClose}>
            <X size={20} />
          </button>
        </div>

        <div className="modal-body">
          <div className="form-group">
            <label>Provider</label>
            <select
              value={settings.provider}
              onChange={(e) => handleChange('provider', e.target.value)}
              className="form-input"
            >
              <option value="ollama">Ollama</option>
              <option value="lm-studio">LM Studio</option>
              <option value="openai">OpenAI</option>
              <option value="anthropic">Anthropic</option>
            </select>
          </div>

          <div className="form-group">
            <label>Model</label>
            <input
              type="text"
              value={settings.model}
              onChange={(e) => handleChange('model', e.target.value)}
              placeholder="e.g., mistral, gpt-4"
              className="form-input"
            />
          </div>

          {settings.provider !== 'openai' && settings.provider !== 'anthropic' && (
            <div className="form-group">
              <label>Base URL</label>
              <input
                type="text"
                value={settings.base_url}
                onChange={(e) => handleChange('base_url', e.target.value)}
                placeholder="http://localhost:11434"
                className="form-input"
              />
            </div>
          )}

          {(settings.provider === 'openai' || settings.provider === 'anthropic') && (
            <div className="form-group">
              <label>API Key</label>
              <input
                type="password"
                value={settings.api_key}
                onChange={(e) => handleChange('api_key', e.target.value)}
                placeholder="Your API key"
                className="form-input"
              />
            </div>
          )}

          {message && (
            <div className={`status-message ${status}`}>
              {status === 'success' && <Check size={16} />}
              {message}
            </div>
          )}
        </div>

        <div className="modal-footer">
          <button className="btn-secondary" onClick={onClose}>
            Cancel
          </button>
          <button
            className="btn-primary"
            onClick={handleSave}
            disabled={status === 'saving'}
          >
            {status === 'saving' ? 'Saving...' : 'Save Settings'}
          </button>
        </div>
      </div>
    </div>
  );
};

export default SettingsModal;
