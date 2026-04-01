"""Reusable styled UI components for the PageIndex frontend.

Each function returns a NiceGUI element (or context manager) styled with the
design tokens from ``app.theme``.  Import these in ``explorer.py`` instead of
building inline-styled elements.
"""

from __future__ import annotations

import json
from typing import Any, Callable

from nicegui import ui

# ---------------------------------------------------------------------------
# Layout components
# ---------------------------------------------------------------------------


def page_header(
    title: str,
    *,
    back_link: str | None = None,
    back_label: str = "Back",
    subtitle: str | None = None,
    right_content: Callable | None = None,
) -> None:
    """Render a fixed page header bar with optional back navigation.

    Parameters
    ----------
    right_content
        An optional callable that creates NiceGUI elements for the right side.
    """
    with ui.row().classes(
        "w-full items-center justify-between px-6 py-3"
    ).style(
        "background: white; "
        "border-bottom: 1px solid var(--pi-slate-200); "
        "min-height: 56px;"
    ):
        with ui.row().classes("items-center gap-3"):
            if back_link:
                ui.button(
                    icon="arrow_back",
                    on_click=lambda: ui.navigate.to(back_link),
                ).props("flat round dense").style(
                    "color: var(--pi-slate-500);"
                ).classes("pi-transition")
            with ui.column().classes("gap-0"):
                ui.label(title).classes("text-xl font-bold pi-serif").style(
                    "color: var(--pi-navy-800); line-height: 1.3;"
                )
                if subtitle:
                    ui.label(subtitle).classes("text-xs").style(
                        "color: var(--pi-slate-500);"
                    )
        if right_content:
            with ui.row().classes("items-center gap-2"):
                right_content()


def section_card(
    title: str | None = None,
    *,
    icon: str | None = None,
    subtitle: str | None = None,
) -> ui.card:
    """Return a styled ``ui.card`` context manager with an optional header.

    Usage::

        with section_card("Upload Documents", icon="cloud_upload"):
            ui.label("content here")
    """
    card = ui.card().classes("w-full p-5").style(
        "background: white; "
        "border: 1px solid var(--pi-slate-200); "
        "border-radius: var(--pi-radius-md);"
    )
    if title:
        with card:
            with ui.row().classes("items-center gap-2 mb-3"):
                if icon:
                    ui.icon(icon).style(
                        "color: var(--pi-navy-600); font-size: 20px;"
                    )
                ui.label(title).classes("text-base font-semibold").style(
                    "color: var(--pi-slate-900);"
                )
            if subtitle:
                ui.label(subtitle).classes("text-sm -mt-2 mb-2").style(
                    "color: var(--pi-slate-500);"
                )
    return card


def info_callout(
    text: str,
    *,
    variant: str = "info",
    icon: str | None = None,
) -> None:
    """Render a styled callout/alert box.

    Variants: ``"info"`` (navy), ``"warning"`` (amber), ``"success"`` (green),
    ``"danger"`` (red).
    """
    colors = {
        "info": ("var(--pi-navy-50)", "var(--pi-navy-800)", "var(--pi-navy-600)", "info"),
        "warning": ("var(--pi-amber-50)", "var(--pi-amber-600)", "var(--pi-amber-600)", "warning"),
        "success": ("var(--pi-success-50)", "var(--pi-success-700)", "var(--pi-success-600)", "check_circle"),
        "danger": ("var(--pi-danger-50)", "var(--pi-danger-600)", "var(--pi-danger-600)", "error"),
    }
    bg, text_color, icon_color, default_icon = colors.get(variant, colors["info"])
    icon = icon or default_icon
    with ui.row().classes("w-full items-start gap-2 p-3 rounded-md").style(
        f"background: {bg}; border-left: 3px solid {icon_color};"
    ):
        ui.icon(icon).style(f"color: {icon_color}; font-size: 18px; margin-top: 1px;")
        ui.label(text).classes("text-xs leading-relaxed").style(
            f"color: {text_color};"
        )


def empty_state(
    icon: str,
    title: str,
    description: str,
) -> None:
    """Centered placeholder for empty lists or unselected states."""
    with ui.column().classes("w-full items-center justify-center py-12 gap-3"):
        ui.icon(icon).style(
            "color: var(--pi-slate-300); font-size: 48px;"
        )
        ui.label(title).classes("text-base font-medium").style(
            "color: var(--pi-slate-500);"
        )
        ui.label(description).classes("text-sm text-center max-w-xs").style(
            "color: var(--pi-slate-400);"
        )


# ---------------------------------------------------------------------------
# Button components
# ---------------------------------------------------------------------------


def primary_button(
    label: str,
    *,
    on_click: Callable | None = None,
    icon: str | None = None,
) -> ui.button:
    """Navy primary action button."""
    btn = ui.button(label, on_click=on_click).classes(
        "pi-transition px-4 py-1"
    ).style(
        "background-color: var(--pi-navy-800) !important; "
        "color: white !important; "
        "border-radius: var(--pi-radius-sm); "
        "font-weight: 500; "
        "font-size: 13px;"
    ).props("no-caps unelevated")
    if icon:
        btn.props(f"icon={icon}")
    return btn


def danger_button(
    label: str,
    *,
    on_click: Callable | None = None,
    icon: str | None = None,
) -> ui.button:
    """Red destructive action button."""
    btn = ui.button(label, on_click=on_click).classes(
        "pi-transition px-4 py-1"
    ).style(
        "background-color: var(--pi-danger-50) !important; "
        "color: var(--pi-danger-600) !important; "
        "border-radius: var(--pi-radius-sm); "
        "font-weight: 500; "
        "font-size: 13px;"
    ).props("no-caps unelevated")
    if icon:
        btn.props(f"icon={icon}")
    return btn


def ghost_button(
    label: str = "",
    *,
    on_click: Callable | None = None,
    icon: str | None = None,
    tooltip: str | None = None,
) -> ui.button:
    """Transparent ghost/text button."""
    btn = ui.button(label, on_click=on_click).classes(
        "pi-transition"
    ).style(
        "color: var(--pi-slate-500) !important; "
        "font-weight: 500; "
        "font-size: 13px;"
    ).props("flat dense no-caps")
    if icon:
        btn.props(f"icon={icon}")
    if tooltip:
        btn.tooltip(tooltip)
    return btn


# ---------------------------------------------------------------------------
# Status indicators
# ---------------------------------------------------------------------------


def status_badge(
    label: str,
    variant: str = "info",
) -> ui.label:
    """Small colored badge/chip for inline status.

    Variants: ``"info"``, ``"success"``, ``"warning"``, ``"danger"``,
    ``"processing"``, ``"muted"``.
    """
    styles = {
        "info": (
            "var(--pi-navy-50)", "var(--pi-navy-800)",
            "1px solid var(--pi-navy-100)", "",
        ),
        "success": (
            "var(--pi-success-50)", "var(--pi-success-700)",
            "1px solid var(--pi-success-100)", "",
        ),
        "warning": (
            "var(--pi-amber-50)", "var(--pi-amber-600)",
            "1px solid var(--pi-amber-100)", "",
        ),
        "danger": (
            "var(--pi-danger-50)", "var(--pi-danger-700)",
            "1px solid var(--pi-danger-100)", "",
        ),
        "processing": (
            "var(--pi-amber-50)", "var(--pi-amber-600)",
            "1px solid var(--pi-amber-100)", "pi-pulse",
        ),
        "muted": (
            "var(--pi-slate-100)", "var(--pi-slate-600)",
            "1px solid var(--pi-slate-200)", "",
        ),
    }
    bg, fg, border, extra_cls = styles.get(variant, styles["info"])
    lbl = ui.label(label).classes(
        f"text-xs font-medium px-2 py-0.5 rounded-full {extra_cls}"
    ).style(
        f"background: {bg}; color: {fg}; border: {border}; "
        "display: inline-block; white-space: nowrap; line-height: 1.6;"
    )
    return lbl


def status_indicator(
    label: str,
    state: str = "idle",
) -> ui.row:
    """Inline status with colored dot + text.

    States: ``"idle"``, ``"processing"``, ``"success"``, ``"error"``.
    """
    dot_colors = {
        "idle": "var(--pi-slate-400)",
        "processing": "var(--pi-amber-500)",
        "success": "var(--pi-success-600)",
        "error": "var(--pi-danger-600)",
    }
    dot_cls = "pi-pulse" if state == "processing" else ""
    color = dot_colors.get(state, dot_colors["idle"])
    with ui.row().classes("items-center gap-2") as row:
        ui.html(
            f'<span class="{dot_cls}" style="'
            f"width: 8px; height: 8px; border-radius: 50%; "
            f"background: {color}; display: inline-block;"
            '"></span>'
        )
        ui.label(label).classes("text-sm").style(
            "color: var(--pi-slate-700);"
        )
    return row


# ---------------------------------------------------------------------------
# Patient list components
# ---------------------------------------------------------------------------


def patient_card(
    patient: dict[str, Any],
    *,
    doc_count: int = 0,
    on_delete: Callable | None = None,
) -> None:
    """Clickable patient card for the landing page list."""
    pid = patient["patient_id"]
    name = patient["display_name"]
    initials = "".join(w[0].upper() for w in name.split()[:2]) or "?"
    created = patient.get("created_at", "")[:10]

    with ui.card().classes(
        "w-full cursor-pointer pi-transition pi-fade-in"
    ).style(
        "background: white; "
        "border: 1px solid var(--pi-slate-200); "
        "border-radius: var(--pi-radius-md); "
        "padding: 14px 18px;"
    ).on("click", lambda: ui.navigate.to(f"/app/patient/{pid}")):
        with ui.row().classes("w-full items-center gap-4"):
            # Avatar
            ui.html(
                f'<div style="'
                f"width: 40px; height: 40px; border-radius: 50%; "
                f"background: var(--pi-navy-100); "
                f"color: var(--pi-navy-800); "
                f"display: flex; align-items: center; justify-content: center; "
                f"font-weight: 600; font-size: 14px; flex-shrink: 0; "
                f"font-family: var(--pi-font-sans);"
                f'">{initials}</div>'
            )
            # Info
            with ui.column().classes("gap-0 flex-grow"):
                ui.label(name).classes("text-sm font-semibold").style(
                    "color: var(--pi-slate-900);"
                )
                ui.label(f"Created {created}").classes("text-xs").style(
                    "color: var(--pi-slate-400);"
                )
            # Meta
            with ui.row().classes("items-center gap-2"):
                if doc_count > 0:
                    status_badge(
                        f"{doc_count} doc{'s' if doc_count != 1 else ''}",
                        "muted",
                    )
                # Delete button (only show if callback provided)
                if on_delete:
                    delete_btn = (
                        ui.button(icon="delete_outline")
                        .props("flat dense round")
                        .classes("pi-transition")
                        .style("color: var(--pi-slate-400); ")
                    )
                    # Stop bubbling so card-level navigation doesn't hijack delete.
                    delete_btn.on("click.stop", on_delete)
                    delete_btn.tooltip("Delete patient")
                ui.icon("chevron_right").style(
                    "color: var(--pi-slate-400); font-size: 20px;"
                )


# ---------------------------------------------------------------------------
# Document row
# ---------------------------------------------------------------------------


def document_row(
    doc: dict[str, Any],
    *,
    on_remove: Callable | None = None,
) -> None:
    """Row for a previously uploaded document in the upload/tree panels."""
    ready = doc.get("tree_ready", False)
    with ui.row().classes(
        "w-full items-center justify-between gap-3 py-2 px-3 rounded-md pi-transition"
    ).style(
        "border: 1px solid var(--pi-slate-100);"
    ):
        with ui.row().classes("items-center gap-3 flex-grow min-w-0"):
            ui.icon("description").style(
                "color: var(--pi-slate-400); font-size: 20px;"
            )
            with ui.column().classes("gap-0 min-w-0"):
                ui.label(doc["filename"]).classes(
                    "text-sm font-medium truncate"
                ).style("color: var(--pi-slate-800);")
                ui.label(doc["doc_id"]).classes(
                    "text-xs pi-mono truncate"
                ).style("color: var(--pi-slate-400);")
            status_badge(
                "Ready" if ready else "Processing",
                "success" if ready else "processing",
            )
        if on_remove:
            ghost_button(
                icon="delete_outline",
                on_click=on_remove,
                tooltip="Remove document",
            ).style("color: var(--pi-danger-600) !important;")


# ---------------------------------------------------------------------------
# Chat components
# ---------------------------------------------------------------------------


def chat_bubble(
    role: str,
    content: str,
    *,
    timestamp: str | None = None,
    on_copy: Callable | None = None,
    on_copy_qmd: Callable | None = None,
) -> None:
    """Styled chat message bubble with role-based alignment."""
    is_user = role == "user"

    with ui.row().classes(
        f"w-full {'justify-end' if is_user else 'justify-start'} pi-fade-in"
    ):
        if not is_user:
            # Assistant avatar
            ui.html(
                '<div style="'
                "width: 32px; height: 32px; border-radius: 50%; flex-shrink: 0; "
                "background: var(--pi-navy-800); "
                "display: flex; align-items: center; justify-content: center; "
                "margin-top: 4px; "
                "font-size: 18px;"
                '">'
                "🧠"
                "</div>"
            )
        with ui.column().classes("gap-1 max-w-[75%]"):
            # Role label
            ui.label(
                "You" if is_user else "Assistant"
            ).classes("text-xs font-medium").style(
                f"color: var(--pi-slate-400); "
                f"{'text-align: right;' if is_user else ''}"
            )
            # Bubble
            with ui.card().classes("p-3").style(
                f"background: {'var(--pi-navy-50)' if is_user else 'white'}; "
                f"border: 1px solid {'var(--pi-navy-100)' if is_user else 'var(--pi-slate-200)'}; "
                f"border-radius: {'12px 12px 4px 12px' if is_user else '12px 12px 12px 4px'}; "
                "box-shadow: none;"
            ):
                ui.markdown(content).classes("text-sm").style(
                    "color: var(--pi-slate-800);"
                )
                # Assistant copy buttons
                if not is_user and (on_copy or on_copy_qmd):
                    with ui.row().classes("w-full justify-end gap-1 mt-1 -mb-1"):
                        if on_copy:
                            ghost_button(
                                icon="content_copy",
                                on_click=on_copy,
                                tooltip="Copy text",
                            )
                        if on_copy_qmd:
                            ghost_button(
                                icon="code",
                                on_click=on_copy_qmd,
                                tooltip="Copy for .qmd",
                            )
            # Timestamp
            if timestamp:
                ui.label(timestamp).classes("text-xs").style(
                    f"color: var(--pi-slate-400); "
                    f"{'text-align: right;' if is_user else ''}"
                )


def thinking_indicator() -> ui.row:
    """Animated thinking/loading indicator for chat."""
    with ui.row().classes("items-start gap-3 pi-fade-in") as row:
        # Avatar
        ui.html(
            '<div style="'
            "width: 32px; height: 32px; border-radius: 50%; flex-shrink: 0; "
            "background: var(--pi-navy-800); "
            "display: flex; align-items: center; justify-content: center; "
            "font-size: 18px;"
            '">'
            "🧠"
            "</div>"
        )
        with ui.card().classes("p-3").style(
            "background: white; "
            "border: 1px solid var(--pi-slate-200); "
            "border-radius: 12px 12px 12px 4px; "
            "box-shadow: none;"
        ):
            ui.spinner("dots", size="sm").style(
                "color: var(--pi-navy-600);"
            )
    return row


# ---------------------------------------------------------------------------
# Export format card
# ---------------------------------------------------------------------------


def export_format_card(
    label: str,
    description: str,
    icon: str,
    *,
    selected: bool = False,
    on_click: Callable | None = None,
) -> ui.card:
    """Selectable format card for the export panel."""
    border = "var(--pi-navy-600)" if selected else "var(--pi-slate-200)"
    bg = "var(--pi-navy-50)" if selected else "white"
    icon_color = "var(--pi-navy-700)" if selected else "var(--pi-slate-400)"
    card = ui.card().classes(
        "cursor-pointer pi-transition p-4"
    ).style(
        f"background: {bg}; "
        f"border: 2px solid {border}; "
        f"border-radius: var(--pi-radius-md); "
        "min-width: 140px; "
        "box-shadow: none;"
    )
    if on_click:
        card.on("click", on_click)
    with card:
        with ui.column().classes("items-center gap-2"):
            ui.icon(icon).style(
                f"color: {icon_color}; font-size: 28px;"
            )
            ui.label(label).classes("text-sm font-semibold").style(
                f"color: {'var(--pi-navy-800)' if selected else 'var(--pi-slate-700)'};"
            )
            ui.label(description).classes("text-xs text-center").style(
                "color: var(--pi-slate-500);"
            )
    return card


# ---------------------------------------------------------------------------
# Confirmation dialog
# ---------------------------------------------------------------------------


async def confirm_dialog(
    title: str,
    message: str,
    *,
    warning: str | None = None,
    confirm_label: str = "Delete",
    danger: bool = True,
) -> bool:
    """Show a styled confirmation dialog and return True if confirmed."""
    with ui.dialog() as dialog, ui.card().classes("w-96 p-6").style(
        "border-radius: var(--pi-radius-lg);"
    ):
        ui.label(title).classes("text-lg font-semibold pi-serif").style(
            "color: var(--pi-slate-900);"
        )
        ui.label(message).classes("text-sm mt-2").style(
            "color: var(--pi-slate-700);"
        )
        if warning:
            with ui.row().classes(
                "mt-3 p-3 rounded-md items-start gap-2"
            ).style("background: var(--pi-amber-50); border-left: 3px solid var(--pi-amber-600);"):
                ui.icon("warning").style(
                    "color: var(--pi-amber-600); font-size: 18px; margin-top: 1px;"
                )
                ui.label(warning).classes("text-xs").style(
                    "color: var(--pi-amber-600);"
                )
        with ui.row().classes("justify-end w-full gap-2 mt-4"):
            ghost_button("Cancel", on_click=lambda: dialog.submit(False))
            if danger:
                danger_button(
                    confirm_label,
                    on_click=lambda: dialog.submit(True),
                    icon="delete_outline",
                )
            else:
                primary_button(
                    confirm_label,
                    on_click=lambda: dialog.submit(True),
                )
    dialog.open()
    return await dialog


# ---------------------------------------------------------------------------
# Clipboard helper (preserved from explorer.py)
# ---------------------------------------------------------------------------


def copy_text_with_fallback(text: str) -> None:
    """Copy text via Clipboard API with fallback for non-secure contexts."""
    js = f"""\
    (async () => {{
      const text = {json.dumps(text)};
      try {{
        if (navigator.clipboard && window.isSecureContext) {{
          await navigator.clipboard.writeText(text);
          return;
        }}
      }} catch (err) {{
        console.warn('navigator.clipboard failed, falling back:', err);
      }}
      try {{
        const textarea = document.createElement('textarea');
        textarea.value = text;
        textarea.setAttribute('readonly', '');
        textarea.style.position = 'fixed';
        textarea.style.top = '-1000px';
        textarea.style.left = '-1000px';
        document.body.appendChild(textarea);
        textarea.focus();
        textarea.select();
        textarea.setSelectionRange(0, textarea.value.length);
        const copied = document.execCommand('copy');
        document.body.removeChild(textarea);
        if (!copied) {{
          throw new Error("document.execCommand('copy') returned false");
        }}
      }} catch (err) {{
        console.error('Clipboard copy failed:', err);
      }}
    }})();
    """
    ui.run_javascript(js)
