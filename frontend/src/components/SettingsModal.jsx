import { useState, useEffect } from 'react'
import { X } from 'lucide-react'
import apiClient from '../api/client'
import '../styles/SettingsModal.css'

function SettingsModal({ onClose }) {
  const [settings, setSettings] = useState({
    provider: 'ollama',
    baseUrl: 'http://localhost:11434',
    modelName: 'llama2',
    apiKey: '',
  })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    loadSettings()
  }, [])

  const loadSettings = async () => {
    try {
      const data = await apiClient.getSettings()
      setSettings(data)
      setLoading(false)
    } catch (err) {
      console.error('Failed to load settings:', err)
      setLoading(false)
    }
  }

  const handleChange = (field, value) => {
    setSettings((prev) => ({ ...prev, [field]: value }))
    setSaved(false)
  }

  const handleSave = async () => {
    try {
      setError(null)
      await apiClient.updateSettings(settings)
      setSaved(true)
      setTimeout(() => setSaved(false), 2000)
    } catch (err) {
      setError(err.message)
    }
  }

  const handleBackdropClick = (e) => {
    if (e.target === e.currentTarget) {
      onClose()
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Escape') {
      onClose()
    }
  }

  useEffect(() => {
    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [])

  return (
    <div className="settings-overlay" onClick={handleBackdropClick}>
      <div className="settings-modal">
        <div className="modal-header">
          <h2>LLM Settings</h2>
          <button
            className="modal-close"
            onClick={onClose}
            title="Close settings"
          >
            <X size={20} />
          </button>
        </div>

        {loading ? (
          <div className="modal-loading">Loading settings...</div>
        ) : (
          <form className="modal-form">
            <div className="form-group">
              <label>Provider</label>
              <select
                value={settings.provider}
                onChange={(e) => handleChange('provider', e.target.value)}
              >
                <option value="ollama">Ollama</option>
                <option value="lm-studio">LM Studio</option>
                <option value="openai">OpenAI</option>
                <option value="anthropic">Anthropic</option>
              </select>
            </div>

            {settings.provider !== 'anthropic' && (
              <div className="form-group">
                <label>Base URL</label>
                <input
                  type="text"
                  value={settings.baseUrl}
                  onChange={(e) => handleChange('baseUrl', e.target.value)}
                  placeholder="http://localhost:11434"
                />
              </div>
            )}

            {(settings.provider === 'openai' ||
              settings.provider === 'anthropic') && (
              <div className="form-group">
                <label>API Key</label>
                <input
                  type="password"
                  value={settings.apiKey}
                  onChange={(e) => handleChange('apiKey', e.target.value)}
                  placeholder="Enter your API key"
                />
              </div>
            )}

            <div className="form-group">
              <label>Model Name</label>
              <input
                type="text"
                value={settings.modelName}
                onChange={(e) => handleChange('modelName', e.target.value)}
                placeholder="llama2"
              />
            </div>

            {error && <div className="form-error">{error}</div>}
            {saved && <div className="form-success">Settings saved</div>}
          </form>
        )}

        <div className="modal-footer">
          <button
            className="btn btn-secondary"
            onClick={onClose}
          >
            Cancel
          </button>
          <button
            className="btn btn-primary"
            onClick={handleSave}
            disabled={loading}
          >
            Save Changes
          </button>
        </div>
      </div>
    </div>
  )
}

export default SettingsModal
