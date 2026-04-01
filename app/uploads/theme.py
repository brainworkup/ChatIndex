"""Design token system — fonts, colors, animations, and global CSS.

Injects Google Fonts (Source Serif 4, Inter, JetBrains Mono) and CSS custom
properties into every page via NiceGUI's ``head_html`` parameter.  The color
palette extends the Typst report brand colors (#1a365d navy, #2d3748, #4a5568,
#edf2f7) so the web UI and exported PDFs share a consistent visual identity.
"""

from __future__ import annotations

from nicegui import ui

# ---------------------------------------------------------------------------
# Google Fonts + CSS custom properties injected into <head>
# ---------------------------------------------------------------------------

HEAD_HTML = """\
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;0,8..60,700;1,8..60,400&display=swap" rel="stylesheet">
<link href="https://fonts.googleapis.com/icon?family=Material+Icons" rel="stylesheet">
<style>
/* ── Design tokens ─────────────────────────────────────────────────── */
:root {
  /* Primary — Clinical Navy (from Typst brand-navy #1a365d) */
  --pi-navy-900: #0f2440;
  --pi-navy-800: #1a365d;
  --pi-navy-700: #234876;
  --pi-navy-600: #2c5a8f;
  --pi-navy-500: #3672ab;
  --pi-navy-100: #dbeafe;
  --pi-navy-50:  #eff6ff;

  /* Neutral — Slate */
  --pi-slate-900: #0f172a;
  --pi-slate-800: #1e293b;
  --pi-slate-700: #334155;
  --pi-slate-600: #475569;
  --pi-slate-500: #64748b;
  --pi-slate-400: #94a3b8;
  --pi-slate-300: #cbd5e1;
  --pi-slate-200: #e2e8f0;
  --pi-slate-100: #f1f5f9;
  --pi-slate-50:  #f8fafc;

  /* Accent — Warm Amber */
  --pi-amber-600: #d97706;
  --pi-amber-500: #f59e0b;
  --pi-amber-100: #fef3c7;
  --pi-amber-50:  #fffbeb;

  /* Semantic */
  --pi-success-700: #047857;
  --pi-success-600: #059669;
  --pi-success-100: #d1fae5;
  --pi-success-50:  #ecfdf5;
  --pi-danger-700:  #b91c1c;
  --pi-danger-600:  #dc2626;
  --pi-danger-100:  #fee2e2;
  --pi-danger-50:   #fef2f2;
  --pi-info-600:    #2563eb;
  --pi-info-100:    #dbeafe;

  /* Typography */
  --pi-font-serif: 'Source Serif 4', Georgia, 'Times New Roman', serif;
  --pi-font-sans:  'Inter', system-ui, -apple-system, sans-serif;
  --pi-font-mono:  'JetBrains Mono', 'Fira Code', 'Cascadia Code', monospace;

  /* Shadows */
  --pi-shadow-xs:  0 1px 2px 0 rgb(0 0 0 / 0.04);
  --pi-shadow-sm:  0 1px 3px 0 rgb(0 0 0 / 0.06), 0 1px 2px -1px rgb(0 0 0 / 0.06);
  --pi-shadow-md:  0 4px 6px -1px rgb(0 0 0 / 0.07), 0 2px 4px -2px rgb(0 0 0 / 0.05);
  --pi-shadow-lg:  0 10px 15px -3px rgb(0 0 0 / 0.08), 0 4px 6px -4px rgb(0 0 0 / 0.04);

  /* Radii */
  --pi-radius-sm: 6px;
  --pi-radius-md: 8px;
  --pi-radius-lg: 12px;
  --pi-radius-xl: 16px;
}

/* ── Base styles ───────────────────────────────────────────────────── */
body {
  font-family: var(--pi-font-sans) !important;
  background-color: var(--pi-slate-50) !important;
  color: var(--pi-slate-900);
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  line-height: 1.6;
}

/* ── Utility classes ───────────────────────────────────────────────── */
.pi-serif { font-family: var(--pi-font-serif) !important; }
.pi-mono  { font-family: var(--pi-font-mono) !important; }

.pi-transition {
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
}

/* ── Animations ────────────────────────────────────────────────────── */
@keyframes pi-fade-in {
  from { opacity: 0; transform: translateY(8px); }
  to   { opacity: 1; transform: translateY(0); }
}
.pi-fade-in { animation: pi-fade-in 0.3s ease-out both; }

@keyframes pi-fade-in-slow {
  from { opacity: 0; transform: translateY(12px); }
  to   { opacity: 1; transform: translateY(0); }
}
.pi-fade-in-slow { animation: pi-fade-in-slow 0.5s ease-out both; }

@keyframes pi-pulse {
  0%, 100% { opacity: 1; }
  50%      { opacity: 0.4; }
}
.pi-pulse { animation: pi-pulse 2s ease-in-out infinite; }

@keyframes pi-spin {
  to { transform: rotate(360deg); }
}
.pi-spin { animation: pi-spin 1s linear infinite; }

/* Stagger delays for card lists */
.pi-stagger-1 { animation-delay: 0.05s; }
.pi-stagger-2 { animation-delay: 0.10s; }
.pi-stagger-3 { animation-delay: 0.15s; }
.pi-stagger-4 { animation-delay: 0.20s; }
.pi-stagger-5 { animation-delay: 0.25s; }

/* ── Custom scrollbar ──────────────────────────────────────────────── */
.pi-scroll::-webkit-scrollbar { width: 6px; height: 6px; }
.pi-scroll::-webkit-scrollbar-track { background: transparent; }
.pi-scroll::-webkit-scrollbar-thumb {
  background: var(--pi-slate-300);
  border-radius: 3px;
}
.pi-scroll::-webkit-scrollbar-thumb:hover {
  background: var(--pi-slate-400);
}

/* ── Quasar / NiceGUI component overrides ──────────────────────────── */

/* Tree nodes */
.q-tree__node-header {
  font-family: var(--pi-font-sans) !important;
  font-size: 13px !important;
  padding: 6px 10px !important;
  border-radius: var(--pi-radius-sm) !important;
  transition: background-color 0.15s ease;
}
.q-tree__node-header:hover {
  background-color: var(--pi-navy-50) !important;
}
.q-tree__node-header--active {
  background-color: var(--pi-navy-100) !important;
  color: var(--pi-navy-800) !important;
  font-weight: 500 !important;
}

/* Tab bar */
.q-tab--active {
  color: var(--pi-navy-800) !important;
}
.q-tab__indicator {
  background: var(--pi-navy-800) !important;
  height: 3px !important;
}
.q-tab {
  font-family: var(--pi-font-sans) !important;
  text-transform: none !important;
  font-weight: 500 !important;
  letter-spacing: 0 !important;
}
/* Hide meaningless tab arrows when tabs are already non-scrollable. */
.q-tabs--not-scrollable .q-tabs__arrow {
  display: none !important;
}

/* Inputs */
.q-field--outlined .q-field__control {
  border-radius: var(--pi-radius-sm) !important;
}
.q-field--focused .q-field__control {
  border-color: var(--pi-navy-600) !important;
}
.q-field--focused .q-field__control::before {
  border-color: var(--pi-navy-600) !important;
}

/* Dialogs */
.q-dialog__inner > .q-card {
  border-radius: var(--pi-radius-lg) !important;
  box-shadow: var(--pi-shadow-lg) !important;
}

/* Upload area */
.q-uploader {
  border-radius: var(--pi-radius-md) !important;
  border: 2px dashed var(--pi-slate-300) !important;
  background-color: var(--pi-slate-50) !important;
  transition: border-color 0.2s ease, background-color 0.2s ease;
}
.q-uploader:hover {
  border-color: var(--pi-navy-500) !important;
  background-color: var(--pi-navy-50) !important;
}
.q-uploader__header {
  background-color: transparent !important;
  color: var(--pi-slate-700) !important;
}

/* Linear progress */
.q-linear-progress__track {
  background-color: var(--pi-slate-200) !important;
}

/* Buttons — remove uppercase */
.q-btn {
  text-transform: none !important;
  letter-spacing: 0 !important;
  font-weight: 500 !important;
}

/* Card default shadow */
.q-card {
  box-shadow: var(--pi-shadow-sm) !important;
  border-radius: var(--pi-radius-md) !important;
}

/* Tooltip styling */
.q-tooltip {
  font-family: var(--pi-font-sans) !important;
  font-size: 12px !important;
  background: var(--pi-slate-800) !important;
  border-radius: var(--pi-radius-sm) !important;
}

/* Splitter handle */
.q-splitter__separator {
  background: var(--pi-slate-200) !important;
}
.q-splitter__separator:hover {
  background: var(--pi-slate-300) !important;
}

/* ── Markdown rendering in inspector/chat ──────────────────────────── */
.nicegui-markdown {
  font-family: var(--pi-font-sans) !important;
  line-height: 1.7;
}
.nicegui-markdown h1,
.nicegui-markdown h2,
.nicegui-markdown h3 {
  font-family: var(--pi-font-serif) !important;
  color: var(--pi-navy-800);
  margin-top: 1em;
  margin-bottom: 0.5em;
}
.nicegui-markdown code {
  font-family: var(--pi-font-mono) !important;
  font-size: 0.9em;
  background: var(--pi-slate-100);
  padding: 2px 6px;
  border-radius: 4px;
  color: var(--pi-navy-800);
}
.nicegui-markdown pre {
  background: var(--pi-slate-100) !important;
  border: 1px solid var(--pi-slate-200);
  border-radius: var(--pi-radius-sm);
  padding: 12px 16px;
  overflow-x: auto;
}
.nicegui-markdown pre code {
  background: transparent;
  padding: 0;
}
.nicegui-markdown table {
  border-collapse: collapse;
  width: 100%;
  margin: 0.5em 0;
}
.nicegui-markdown th {
  background: var(--pi-navy-50);
  color: var(--pi-navy-800);
  font-weight: 600;
  text-align: left;
  padding: 8px 12px;
  border-bottom: 2px solid var(--pi-slate-200);
}
.nicegui-markdown td {
  padding: 6px 12px;
  border-bottom: 1px solid var(--pi-slate-200);
}
.nicegui-markdown blockquote {
  border-left: 3px solid var(--pi-navy-200, #93c5fd);
  padding-left: 16px;
  color: var(--pi-slate-600);
  margin: 0.5em 0;
}
</style>
"""


# ---------------------------------------------------------------------------
# Page setup helper
# ---------------------------------------------------------------------------

def setup_page() -> None:
    """Apply global page styling.  Call at the top of every ``@ui.page``."""
    ui.query("body").style(
        "background-color: var(--pi-slate-50); "
        "font-family: var(--pi-font-sans);"
    )
