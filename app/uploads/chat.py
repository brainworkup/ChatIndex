"""Chainlit chat interface for patient-scoped conversations.

Mounted at ``/chat`` by the main FastAPI app. Provides a ChatGPT-style
streaming interface that queries the patient's PageIndex documents.

Usage: Navigate to ``/chat?patient_id=<id>`` after selecting a patient
in the NiceGUI explorer.
"""

from __future__ import annotations

import chainlit as cl

from app import patients as db
from app import service as pi
from app.prompts import CLINICAL_CHAT_SYSTEM_PROMPT

SYSTEM_PROMPT = CLINICAL_CHAT_SYSTEM_PROMPT


@cl.on_chat_start
async def on_start():
    """Initialize the chat session."""
    # Get patient_id from query params or session
    patient_id = cl.user_session.get("patient_id")

    if not patient_id:
        # Try to get from URL query params (set by the NiceGUI link)
        env = cl.user_session.get("env", {})
        patient_id = env.get("patient_id")

    if not patient_id:
        await cl.Message(
            content=(
                "⚠️ No patient selected. Please go back to the "
                "[Document Explorer](/app) and select a patient first."
            )
        ).send()
        return

    patient = db.get_patient(patient_id)
    if not patient:
        await cl.Message(content="❌ Patient not found.").send()
        return

    cl.user_session.set("patient_id", patient_id)

    doc_ids = db.get_patient_doc_ids(patient_id)
    docs = db.get_patient_documents(patient_id)
    doc_names = [d["filename"] for d in docs]

    await cl.Message(
        content=(
            f"## {patient['display_name']}\n\n"
            f"**{len(doc_ids)} document(s) loaded:**\n"
            + "\n".join(f"- {name}" for name in doc_names)
            + "\n\nAsk me anything about this patient's neuropsychological data."
        )
    ).send()


@cl.on_message
async def on_message(message: cl.Message):
    """Handle an incoming chat message."""
    patient_id = cl.user_session.get("patient_id")
    if not patient_id:
        await cl.Message(
            content="No patient selected. Please start from the [Document Explorer](/app)."
        ).send()
        return

    # Show thinking step
    async with cl.Step(name="Searching documents..."):
        answer = await pi.chat(
            patient_id=patient_id,
            user_message=message.content,
            system_prompt=SYSTEM_PROMPT,
        )

    await cl.Message(content=answer).send()


@cl.on_chat_end
async def on_end():
    """Clean up when the chat ends."""
    pass
