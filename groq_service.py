"""Groq API LLM integration for DealMind."""

import json
import re
import time
from typing import Any

from groq import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    Groq,
    RateLimitError,
)


PLACEHOLDER_KEYS = {"", "your_groq_api_key_here", "changeme", "none"}


class GroqService:
    """Wrapper around the official `groq` Python SDK with structured error handling."""

    def __init__(
        self,
        api_key: str,
        model: str = "llama-3.3-70b-versatile",
        timeout: int = 30,
        client_factory=None,
    ):
        self.api_key = (api_key or "").strip()
        self.model = (model or "llama-3.3-70b-versatile").strip()
        self.timeout = timeout
        self._client_factory = client_factory

    def is_configured(self) -> bool:
        """Return True if a non-placeholder GROQ_API_KEY is present."""
        return self.api_key.lower() not in PLACEHOLDER_KEYS

    def _get_client(self) -> Groq:
        if self._client_factory is not None:
            return self._client_factory(api_key=self.api_key, timeout=float(self.timeout))
        return Groq(api_key=self.api_key, timeout=float(self.timeout))

    def chat_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.25,
        max_tokens: int = 1200,
    ) -> dict[str, Any]:
        """Generate a text response using Groq chat completions."""
        if not self.is_configured():
            return {
                "success": False,
                "configured": False,
                "content": "",
                "error": "GROQ_API_KEY is not configured. Add your key from https://console.groq.com/ to .env.",
            }

        start = time.perf_counter()
        client = self._get_client()
        try:
            completion = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=temperature,
                max_tokens=max_tokens,
            )
            latency_ms = int((time.perf_counter() - start) * 1000)
            content = (completion.choices[0].message.content or "").strip()
            usage = getattr(completion, "usage", None)
            return {
                "success": True,
                "configured": True,
                "content": content,
                "model": self.model,
                "latency_ms": latency_ms,
                "usage": {
                    "prompt_tokens": getattr(usage, "prompt_tokens", 0) if usage else 0,
                    "completion_tokens": getattr(usage, "completion_tokens", 0) if usage else 0,
                },
            }
        except AuthenticationError:
            return {
                "success": False,
                "configured": True,
                "content": "",
                "error": "Groq authentication failed. Please verify GROQ_API_KEY in .env.",
            }
        except RateLimitError:
            return {
                "success": False,
                "configured": True,
                "content": "",
                "error": "Groq rate limit reached. Please wait a moment and retry.",
            }
        except APITimeoutError:
            return {
                "success": False,
                "configured": True,
                "content": "",
                "error": f"Groq API request timed out after {self.timeout}s.",
            }
        except APIConnectionError as exc:
            return {
                "success": False,
                "configured": True,
                "content": "",
                "error": f"Unable to connect to Groq API: {exc}",
            }
        except APIError as exc:
            return {
                "success": False,
                "configured": True,
                "content": "",
                "error": f"Groq API error: {exc}",
            }
        except Exception as exc:
            return {
                "success": False,
                "configured": True,
                "content": "",
                "error": f"Unexpected Groq error: {exc}",
            }

    def generate_json_completion(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_tokens: int = 1200,
    ) -> dict[str, Any]:
        """Generate and parse a structured JSON response from Groq."""
        res = self.chat_completion(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        if not res["success"]:
            return res

        raw = res["content"]
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE | re.DOTALL).strip()
        try:
            parsed = json.loads(cleaned)
        except json.JSONDecodeError:
            # Try locating the first JSON object block
            match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
            if not match:
                return {
                    "success": False,
                    "configured": True,
                    "error": "Groq returned non-JSON output.",
                    "raw_content": raw,
                }
            try:
                parsed = json.loads(match.group(0))
            except json.JSONDecodeError as exc:
                return {
                    "success": False,
                    "configured": True,
                    "error": f"Failed to parse Groq JSON output: {exc}",
                    "raw_content": raw,
                }

        res["data"] = parsed
        return res

    def test_connection(self) -> dict[str, Any]:
        """Verify live Groq API connectivity and model availability."""
        if not self.is_configured():
            return {
                "connected": False,
                "configured": False,
                "model": self.model,
                "error": "GROQ_API_KEY is not configured in .env.",
            }
        res = self.chat_completion(
            system_prompt="Reply with OK.",
            user_prompt="Health check.",
            temperature=0.0,
            max_tokens=10,
        )
        if res["success"]:
            return {
                "connected": True,
                "configured": True,
                "model": self.model,
                "latency_ms": res["latency_ms"],
            }
        return {
            "connected": False,
            "configured": True,
            "model": self.model,
            "error": res.get("error", "Connection test failed."),
        }
