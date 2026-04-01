"""Multi-provider LLM dispatcher: anthropic, openai, ollama, lm_studio."""
from __future__ import annotations
import asyncio
from typing import Optional
import os

from app.config import (
    LLM_PROVIDER,
    ANTHROPIC_API_KEY,
    ANTHROPIC_MODEL,
    OPENAI_API_KEY,
    OPENAI_MODEL,
    OPENAI_BASE_URL,
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
    OLLAMA_NUM_CTX,
    OLLAMA_NUM_PREDICT,
    OLLAMA_TEMPERATURE,
    LM_STUDIO_BASE_URL,
    LM_STUDIO_MODEL,
    LM_STUDIO_API_KEY,
)


def _extract_anthropic_text(response) -> str:
    """Extract text from Anthropic response."""
    if hasattr(response, "content") and response.content:
        return response.content[0].text
    return ""


def _extract_openai_text(response) -> str:
    """Extract text from OpenAI-compatible response."""
    if hasattr(response, "choices") and response.choices:
        return response.choices[0].message.content or ""
    return ""


async def call_llm(
    prompt: str,
    temperature: float = 0,
    max_tokens: Optional[int] = None,
    system_prompt: Optional[str] = None,
) -> str:
    """
    Call the configured LLM provider asynchronously.
    
    Args:
        prompt: The user prompt
        temperature: Sampling temperature (0-1)
        max_tokens: Maximum tokens in response
        system_prompt: Optional system prompt
        
    Returns:
        The assistant's text response
    """
    if LLM_PROVIDER == "anthropic":
        return await _call_anthropic(prompt, temperature, max_tokens, system_prompt)
    elif LLM_PROVIDER == "openai":
        return await _call_openai(prompt, temperature, max_tokens, system_prompt)
    elif LLM_PROVIDER == "ollama":
        return await _call_ollama(prompt, temperature, max_tokens, system_prompt)
    elif LLM_PROVIDER == "lm_studio":
        return await _call_lm_studio(prompt, temperature, max_tokens, system_prompt)
    else:
        raise ValueError(f"Unknown LLM provider: {LLM_PROVIDER}")


async def _call_anthropic(
    prompt: str,
    temperature: float,
    max_tokens: Optional[int],
    system_prompt: Optional[str],
) -> str:
    """Call Anthropic Claude API."""
    try:
        import anthropic
    except ImportError:
        raise ImportError("anthropic package not installed. Install with: pip install anthropic")
    
    if not ANTHROPIC_API_KEY:
        raise ValueError("ANTHROPIC_API_KEY not set in environment or .env file")
    
    client = anthropic.AsyncAnthropic(api_key=ANTHROPIC_API_KEY)
    
    try:
        message = await client.messages.create(
            model=ANTHROPIC_MODEL,
            max_tokens=max_tokens or 1024,
            temperature=temperature,
            system=system_prompt or "You are a helpful assistant.",
            messages=[{"role": "user", "content": prompt}],
        )
        return _extract_anthropic_text(message)
    except anthropic.APIError as e:
        raise RuntimeError(f"Anthropic API error: {e}")


async def _call_openai(
    prompt: str,
    temperature: float,
    max_tokens: Optional[int],
    system_prompt: Optional[str],
) -> str:
    """Call OpenAI API (or compatible endpoint)."""
    try:
        import openai
    except ImportError:
        raise ImportError("openai package not installed. Install with: pip install openai")
    
    if not OPENAI_API_KEY:
        raise ValueError("OPENAI_API_KEY not set in environment or .env file")
    
    kwargs = {"api_key": OPENAI_API_KEY}
    if OPENAI_BASE_URL:
        kwargs["base_url"] = OPENAI_BASE_URL
    
    client = openai.AsyncOpenAI(**kwargs)
    
    try:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = await client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens or 1024,
        )
        return _extract_openai_text(response)
    except openai.APIError as e:
        raise RuntimeError(f"OpenAI API error: {e}")


async def _call_ollama(
    prompt: str,
    temperature: float,
    max_tokens: Optional[int],
    system_prompt: Optional[str],
) -> str:
    """Call Ollama local LLM."""
    try:
        import openai
    except ImportError:
        raise ImportError("openai package not installed. Install with: pip install openai")
    
    client = openai.AsyncOpenAI(
        base_url=OLLAMA_BASE_URL,
        api_key="ollama",
    )
    
    try:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = await client.chat.completions.create(
            model=OLLAMA_MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens or OLLAMA_NUM_PREDICT,
            extra_body={
                "num_ctx": OLLAMA_NUM_CTX,
                "num_predict": OLLAMA_NUM_PREDICT,
            },
        )
        return _extract_openai_text(response)
    except Exception as e:
        raise RuntimeError(
            f"Cannot connect to Ollama at {OLLAMA_BASE_URL}. "
            f"Start Ollama with 'ollama serve' and ensure model '{OLLAMA_MODEL}' is available. Error: {e}"
        )


async def _call_lm_studio(
    prompt: str,
    temperature: float,
    max_tokens: Optional[int],
    system_prompt: Optional[str],
) -> str:
    """Call LM Studio local LLM."""
    try:
        import openai
    except ImportError:
        raise ImportError("openai package not installed. Install with: pip install openai")
    
    if not LM_STUDIO_MODEL:
        raise ValueError("LM_STUDIO_MODEL not set in environment or .env file")
    
    client = openai.AsyncOpenAI(
        base_url=LM_STUDIO_BASE_URL,
        api_key=LM_STUDIO_API_KEY,
    )
    
    try:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = await client.chat.completions.create(
            model=LM_STUDIO_MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens or 1024,
        )
        return _extract_openai_text(response)
    except Exception as e:
        raise RuntimeError(
            f"Cannot connect to LM Studio at {LM_STUDIO_BASE_URL}. "
            f"Start LM Studio and load model '{LM_STUDIO_MODEL}'. Error: {e}"
        )


def call_llm_sync(
    prompt: str,
    temperature: float = 0,
    max_tokens: Optional[int] = None,
    system_prompt: Optional[str] = None,
) -> str:
    """
    Synchronous wrapper around call_llm for non-async contexts.
    
    Args:
        prompt: The user prompt
        temperature: Sampling temperature (0-1)
        max_tokens: Maximum tokens in response
        system_prompt: Optional system prompt
        
    Returns:
        The assistant's text response
    """
    try:
        # Try to get the running event loop
        loop = asyncio.get_running_loop()
        raise RuntimeError(
            "call_llm_sync cannot be called from within an async context. "
            "Use await call_llm() instead."
        )
    except RuntimeError as e:
        if "no running event loop" not in str(e).lower():
            raise
    
    # No running loop, create a new one
    return asyncio.run(
        call_llm(prompt, temperature=temperature, max_tokens=max_tokens, system_prompt=system_prompt)
    )
