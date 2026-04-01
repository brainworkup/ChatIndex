"""
Multi-provider LLM dispatcher for ChatIndex.
Supports: Anthropic, OpenAI, Ollama, LM Studio
"""

import asyncio
import logging
from typing import Optional
from app.config import (
    LLM_PROVIDER, ANTHROPIC_API_KEY, ANTHROPIC_MODEL,
    OPENAI_API_KEY, OPENAI_MODEL, OPENAI_BASE_URL,
    OLLAMA_BASE_URL, OLLAMA_MODEL, OLLAMA_NUM_CTX, OLLAMA_NUM_PREDICT, OLLAMA_TEMPERATURE,
    LM_STUDIO_BASE_URL, LM_STUDIO_MODEL, LM_STUDIO_API_KEY
)

logger = logging.getLogger(__name__)


async def call_llm(
    prompt: str,
    temperature: float = 0.7,
    max_tokens: Optional[int] = None,
    system_prompt: Optional[str] = None
) -> str:
    """
    Call LLM asynchronously with multi-provider support.

    Args:
        prompt: The user prompt
        temperature: Temperature for generation (0-1)
        max_tokens: Maximum tokens to generate
        system_prompt: Optional system message

    Returns:
        Generated text response

    Raises:
        ValueError: If provider is not configured or unavailable
    """
    provider = LLM_PROVIDER.lower()

    if provider == "anthropic":
        return await _call_anthropic(prompt, temperature, max_tokens, system_prompt)
    elif provider == "openai":
        return await _call_openai(prompt, temperature, max_tokens, system_prompt)
    elif provider == "ollama":
        return await _call_ollama(prompt, temperature, max_tokens, system_prompt)
    elif provider == "lm_studio":
        return await _call_lm_studio(prompt, temperature, max_tokens, system_prompt)
    else:
        raise ValueError(f"Unsupported LLM provider: {provider}")


async def _call_anthropic(
    prompt: str,
    temperature: float,
    max_tokens: Optional[int],
    system_prompt: Optional[str]
) -> str:
    """Call Anthropic API."""
    if not ANTHROPIC_API_KEY:
        raise ValueError("ANTHROPIC_API_KEY not configured")

    try:
        from anthropic import Anthropic
    except ImportError:
        raise ImportError("anthropic package not installed. Install with: pip install anthropic")

    try:
        client = Anthropic(api_key=ANTHROPIC_API_KEY)
        
        messages = [{"role": "user", "content": prompt}]
        kwargs = {
            "model": ANTHROPIC_MODEL,
            "max_tokens": max_tokens or 2048,
            "temperature": temperature,
            "messages": messages
        }
        
        if system_prompt:
            kwargs["system"] = system_prompt

        response = client.messages.create(**kwargs)
        return response.content[0].text

    except Exception as e:
        if "401" in str(e) or "Unauthorized" in str(e):
            raise ValueError(f"Anthropic authentication failed. Check ANTHROPIC_API_KEY")
        elif "Model" in str(e):
            raise ValueError(f"Anthropic model not found: {ANTHROPIC_MODEL}")
        else:
            raise ValueError(f"Anthropic API error: {str(e)}")


async def _call_openai(
    prompt: str,
    temperature: float,
    max_tokens: Optional[int],
    system_prompt: Optional[str]
) -> str:
    """Call OpenAI API."""
    if not OPENAI_API_KEY:
        raise ValueError("OPENAI_API_KEY not configured")

    try:
        from openai import AsyncOpenAI
    except ImportError:
        raise ImportError("openai package not installed. Install with: pip install openai")

    try:
        client = AsyncOpenAI(
            api_key=OPENAI_API_KEY,
            base_url=OPENAI_BASE_URL
        )

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = await client.chat.completions.create(
            model=OPENAI_MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens or 2048
        )

        return response.choices[0].message.content

    except Exception as e:
        if "401" in str(e) or "Unauthorized" in str(e):
            raise ValueError(f"OpenAI authentication failed. Check OPENAI_API_KEY")
        elif "Model" in str(e):
            raise ValueError(f"OpenAI model not found: {OPENAI_MODEL}")
        else:
            raise ValueError(f"OpenAI API error: {str(e)}")


async def _call_ollama(
    prompt: str,
    temperature: float,
    max_tokens: Optional[int],
    system_prompt: Optional[str]
) -> str:
    """Call Ollama local API."""
    try:
        from openai import AsyncOpenAI
    except ImportError:
        raise ImportError("openai package not installed. Install with: pip install openai")

    try:
        client = AsyncOpenAI(
            api_key="ollama",
            base_url=OLLAMA_BASE_URL
        )

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = await client.chat.completions.create(
            model=OLLAMA_MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens or OLLAMA_NUM_PREDICT
        )

        return response.choices[0].message.content

    except Exception as e:
        if "Connection" in str(e) or "refused" in str(e).lower():
            raise ValueError(
                f"Cannot connect to Ollama at {OLLAMA_BASE_URL}. "
                "Make sure Ollama is running (ollama serve)"
            )
        elif "Model" in str(e) or "not found" in str(e).lower():
            raise ValueError(
                f"Model not found: {OLLAMA_MODEL}. "
                f"Pull with: ollama pull {OLLAMA_MODEL}"
            )
        else:
            raise ValueError(f"Ollama API error: {str(e)}")


async def _call_lm_studio(
    prompt: str,
    temperature: float,
    max_tokens: Optional[int],
    system_prompt: Optional[str]
) -> str:
    """Call LM Studio local API."""
    try:
        from openai import AsyncOpenAI
    except ImportError:
        raise ImportError("openai package not installed. Install with: pip install openai")

    try:
        client = AsyncOpenAI(
            api_key=LM_STUDIO_API_KEY,
            base_url=LM_STUDIO_BASE_URL
        )

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = await client.chat.completions.create(
            model=LM_STUDIO_MODEL,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens or 2048
        )

        return response.choices[0].message.content

    except Exception as e:
        if "Connection" in str(e) or "refused" in str(e).lower():
            raise ValueError(
                f"Cannot connect to LM Studio at {LM_STUDIO_BASE_URL}. "
                "Make sure LM Studio is running"
            )
        elif "Model" in str(e) or "not found" in str(e).lower():
            raise ValueError(f"Model not found: {LM_STUDIO_MODEL}")
        else:
            raise ValueError(f"LM Studio API error: {str(e)}")


def call_llm_sync(
    prompt: str,
    temperature: float = 0.7,
    max_tokens: Optional[int] = None,
    system_prompt: Optional[str] = None
) -> str:
    """
    Synchronous wrapper for call_llm using asyncio.run().
    Required for CTree integration which uses synchronous calls.

    Args:
        prompt: The user prompt
        temperature: Temperature for generation (0-1)
        max_tokens: Maximum tokens to generate
        system_prompt: Optional system message

    Returns:
        Generated text response
    """
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(
            call_llm(prompt, temperature, max_tokens, system_prompt)
        )
    finally:
        loop.close()
