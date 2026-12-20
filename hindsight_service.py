"""Genuine Hindsight by Vectorize SDK integration for DealMind."""

import json
import time
from typing import Any
from urllib.parse import urlparse

from hindsight_client import Hindsight

from backend.db import get_connection, utc_now_iso


PLACEHOLDER_KEYS = {"", "your_hindsight_api_key_here", "changeme", "none"}


class HindsightService:
    """Wrapper around the official `hindsight-client` SDK with per-customer bank isolation."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        timeout: int = 30,
        db_path: str | None = None,
        client_factory=None,
    ):
        self.base_url = (base_url or "").strip().rstrip("/")
        self.api_key = (api_key or "").strip()
        self.timeout = timeout
        self.db_path = db_path
        self._client_factory = client_factory
        self._ensured_banks: set[str] = set()

    def is_local_server(self) -> bool:
        """Return True when base_url points to a local self-hosted Hindsight server."""
        if not self.base_url:
            return False
        parsed = urlparse(self.base_url)
        return parsed.hostname in {"localhost", "127.0.0.1", "0.0.0.0", "hindsight"}

    def is_configured(self) -> bool:
        """Return True if Hindsight credentials or a local Hindsight URL are configured."""
        if not self.base_url:
            return False
        if self.is_local_server():
            return True
        return self.api_key.lower() not in PLACEHOLDER_KEYS

    def _get_client(self) -> Hindsight:
        """Instantiate an official Hindsight SDK client."""
        if self._client_factory is not None:
            return self._client_factory(
                base_url=self.base_url,
                api_key=self.api_key or None,
                timeout=float(self.timeout),
            )
        return Hindsight(
            base_url=self.base_url,
            api_key=self.api_key if self.api_key else None,
            timeout=float(self.timeout),
        )

    def _log_activity(
        self,
        user_id: int | None,
        customer_id: int | None,
        bank_id: str,
        operation: str,
        input_summary: str,
        result_count: int,
        results_preview: list[dict[str, Any]],
        success: bool,
        error_message: str,
        latency_ms: int,
    ) -> None:
        """Record real Hindsight SDK call metadata to memory_activity_log."""
        if not user_id or not self.db_path:
            return
        try:
            conn = get_connection(self.db_path)
            try:
                conn.execute(
                    """
                    INSERT INTO memory_activity_log (
                        user_id, customer_id, bank_id, operation, input_summary,
                        result_count, results_preview_json, success, error_message,
                        latency_ms, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user_id,
                        customer_id,
                        bank_id,
                        operation,
                        input_summary[:500],
                        result_count,
                        json.dumps(results_preview[:10]),
                        1 if success else 0,
                        error_message[:500],
                        latency_ms,
                        utc_now_iso(),
                    ),
                )
                conn.commit()
            finally:
                conn.close()
        except Exception:
            # Activity logging must never crash the primary operation.
            pass

    def ensure_customer_bank(
        self,
        user_id: int | None,
        customer_id: int | None,
        bank_id: str,
        customer_name: str,
        company: str = "",
    ) -> dict[str, Any]:
        """Ensure an isolated Hindsight memory bank exists for the customer."""
        if not self.is_configured():
            return {
                "success": False,
                "error": "Hindsight API credentials are not configured.",
            }
        if bank_id in self._ensured_banks:
            return {"success": True, "bank_id": bank_id, "cached": True}

        start = time.perf_counter()
        client = self._get_client()
        label = f"{customer_name} ({company})" if company else customer_name
        mission = (
            f"Track B2B sales interactions, budgets, product requirements, pricing objections, "
            f"buying signals, and follow-up commitments strictly for customer {label}."
        )
        try:
            client.create_bank(
                bank_id=bank_id,
                name=f"DealMind: {label}",
                mission=mission,
                enable_observations=True,
                retain_mission="Extract customer budget, plan interest, pain points, pricing objections, competitor mentions, and next-meeting commitments.",
            )
            latency_ms = int((time.perf_counter() - start) * 1000)
            self._ensured_banks.add(bank_id)
            self._log_activity(
                user_id=user_id,
                customer_id=customer_id,
                bank_id=bank_id,
                operation="create_bank",
                input_summary=f"Provisioned isolated bank for {label}",
                result_count=1,
                results_preview=[{"bank_id": bank_id, "name": label}],
                success=True,
                error_message="",
                latency_ms=latency_ms,
            )
            return {"success": True, "bank_id": bank_id, "latency_ms": latency_ms}
        except Exception as exc:
            latency_ms = int((time.perf_counter() - start) * 1000)
            err = str(exc)
            # If the bank already exists on the server, treat as usable.
            if "already exists" in err.lower() or "409" in err:
                self._ensured_banks.add(bank_id)
                return {"success": True, "bank_id": bank_id, "already_exists": True}
            self._log_activity(
                user_id=user_id,
                customer_id=customer_id,
                bank_id=bank_id,
                operation="create_bank",
                input_summary=f"Provision bank for {label}",
                result_count=0,
                results_preview=[],
                success=False,
                error_message=err,
                latency_ms=latency_ms,
            )
            return {"success": False, "error": err, "latency_ms": latency_ms}

    def retain_interaction(
        self,
        user_id: int | None,
        customer_id: int | None,
        bank_id: str,
        customer_name: str,
        company: str,
        content: str,
        context: str = "sales_interaction",
        timestamp: str | None = None,
        tags: list[str] | None = None,
    ) -> dict[str, Any]:
        """Store a customer interaction into their isolated Hindsight bank via `retain`."""
        if not self.is_configured():
            return {
                "success": False,
                "configured": False,
                "error": "Hindsight is not configured. Set HINDSIGHT_API_KEY and HINDSIGHT_BASE_URL in .env.",
            }

        bank_res = self.ensure_customer_bank(
            user_id=user_id,
            customer_id=customer_id,
            bank_id=bank_id,
            customer_name=customer_name,
            company=company,
        )
        if not bank_res.get("success"):
            return {
                "success": False,
                "configured": True,
                "error": f"Failed to initialize customer bank '{bank_id}': {bank_res.get('error')}",
            }

        start = time.perf_counter()
        client = self._get_client()
        ts = timestamp or utc_now_iso()
        metadata = {
            "customer_id": str(customer_id or ""),
            "customer_name": customer_name,
            "company": company or "",
            "source": "dealmind",
        }
        enriched_content = f"Customer: {customer_name}"
        if company:
            enriched_content += f" ({company})"
        enriched_content += f". {content.strip()}"

        try:
            res = client.retain(
                bank_id=bank_id,
                content=enriched_content,
                timestamp=ts,
                context=context,
                metadata=metadata,
                tags=tags or [f"customer:{customer_id}", "dealmind"],
            )
            latency_ms = int((time.perf_counter() - start) * 1000)
            items_count = getattr(res, "items_count", 1)
            self._log_activity(
                user_id=user_id,
                customer_id=customer_id,
                bank_id=bank_id,
                operation="retain",
                input_summary=content.strip(),
                result_count=items_count,
                results_preview=[{"text": enriched_content, "context": context, "timestamp": ts}],
                success=True,
                error_message="",
                latency_ms=latency_ms,
            )
            return {
                "success": True,
                "configured": True,
                "bank_id": bank_id,
                "items_count": items_count,
                "operation_id": getattr(res, "operation_id", None),
                "latency_ms": latency_ms,
            }
        except Exception as exc:
            latency_ms = int((time.perf_counter() - start) * 1000)
            err = str(exc)
            self._log_activity(
                user_id=user_id,
                customer_id=customer_id,
                bank_id=bank_id,
                operation="retain",
                input_summary=content.strip(),
                result_count=0,
                results_preview=[],
                success=False,
                error_message=err,
                latency_ms=latency_ms,
            )
            return {
                "success": False,
                "configured": True,
                "bank_id": bank_id,
                "error": err,
                "latency_ms": latency_ms,
            }

    def recall_memories(
        self,
        user_id: int | None,
        customer_id: int | None,
        bank_id: str,
        query: str,
        budget: str = "mid",
        max_tokens: int = 4096,
        types: list[str] | None = None,
    ) -> dict[str, Any]:
        """Recall relevant memories from a single customer's isolated Hindsight bank."""
        if not self.is_configured():
            return {
                "success": False,
                "configured": False,
                "bank_id": bank_id,
                "memories": [],
                "error": "Hindsight is not configured. Set HINDSIGHT_API_KEY and HINDSIGHT_BASE_URL in .env.",
            }

        start = time.perf_counter()
        client = self._get_client()
        try:
            kwargs: dict[str, Any] = {
                "bank_id": bank_id,
                "query": query,
                "budget": budget,
                "max_tokens": max_tokens,
            }
            if types:
                kwargs["types"] = types
            res = client.recall(**kwargs)
            latency_ms = int((time.perf_counter() - start) * 1000)
            raw_results = getattr(res, "results", None) or []
            memories = []
            for item in raw_results:
                memories.append(
                    {
                        "id": getattr(item, "id", ""),
                        "text": getattr(item, "text", ""),
                        "type": getattr(item, "type", "world") or "world",
                        "context": getattr(item, "context", "") or "",
                        "timestamp": getattr(item, "occurred_start", None)
                        or getattr(item, "mentioned_at", None)
                        or "",
                        "entities": getattr(item, "entities", None) or [],
                        "tags": getattr(item, "tags", None) or [],
                        "metadata": getattr(item, "metadata", None) or {},
                        "bank_id": bank_id,
                    }
                )

            self._log_activity(
                user_id=user_id,
                customer_id=customer_id,
                bank_id=bank_id,
                operation="recall",
                input_summary=query,
                result_count=len(memories),
                results_preview=[
                    {"text": m["text"], "type": m["type"], "timestamp": m["timestamp"]}
                    for m in memories[:5]
                ],
                success=True,
                error_message="",
                latency_ms=latency_ms,
            )
            return {
                "success": True,
                "configured": True,
                "bank_id": bank_id,
                "memories": memories,
                "latency_ms": latency_ms,
            }
        except Exception as exc:
            latency_ms = int((time.perf_counter() - start) * 1000)
            err = str(exc)
            # Treat 404 bank-not-found gracefully as 0 memories rather than fatal crash,
            # while still surfacing the real state honestly.
            if "404" in err or "not found" in err.lower():
                self._log_activity(
                    user_id=user_id,
                    customer_id=customer_id,
                    bank_id=bank_id,
                    operation="recall",
                    input_summary=query,
                    result_count=0,
                    results_preview=[],
                    success=True,
                    error_message="Bank has no retained memories yet.",
                    latency_ms=latency_ms,
                )
                return {
                    "success": True,
                    "configured": True,
                    "bank_id": bank_id,
                    "memories": [],
                    "note": "No Hindsight bank memories found for this customer yet.",
                    "latency_ms": latency_ms,
                }

            self._log_activity(
                user_id=user_id,
                customer_id=customer_id,
                bank_id=bank_id,
                operation="recall",
                input_summary=query,
                result_count=0,
                results_preview=[],
                success=False,
                error_message=err,
                latency_ms=latency_ms,
            )
            return {
                "success": False,
                "configured": True,
                "bank_id": bank_id,
                "memories": [],
                "error": err,
                "latency_ms": latency_ms,
            }

    def reflect_memories(
        self,
        user_id: int | None,
        customer_id: int | None,
        bank_id: str,
        query: str,
        budget: str = "low",
    ) -> dict[str, Any]:
        """Use Hindsight `reflect` to synthesize higher-order insights from a customer bank."""
        if not self.is_configured():
            return {
                "success": False,
                "configured": False,
                "text": "",
                "error": "Hindsight is not configured.",
            }

        start = time.perf_counter()
        client = self._get_client()
        try:
            res = client.reflect(bank_id=bank_id, query=query, budget=budget)
            latency_ms = int((time.perf_counter() - start) * 1000)
            text = getattr(res, "text", "") or ""
            self._log_activity(
                user_id=user_id,
                customer_id=customer_id,
                bank_id=bank_id,
                operation="reflect",
                input_summary=query,
                result_count=1 if text else 0,
                results_preview=[{"text": text[:300]}] if text else [],
                success=True,
                error_message="",
                latency_ms=latency_ms,
            )
            return {
                "success": True,
                "configured": True,
                "bank_id": bank_id,
                "text": text,
                "latency_ms": latency_ms,
            }
        except Exception as exc:
            latency_ms = int((time.perf_counter() - start) * 1000)
            err = str(exc)
            self._log_activity(
                user_id=user_id,
                customer_id=customer_id,
                bank_id=bank_id,
                operation="reflect",
                input_summary=query,
                result_count=0,
                results_preview=[],
                success=False,
                error_message=err,
                latency_ms=latency_ms,
            )
            return {
                "success": False,
                "configured": True,
                "bank_id": bank_id,
                "text": "",
                "error": err,
                "latency_ms": latency_ms,
            }

    def list_bank_memories(
        self,
        user_id: int | None,
        customer_id: int | None,
        bank_id: str,
        limit: int = 50,
    ) -> dict[str, Any]:
        """List stored memory units directly from a customer's Hindsight bank."""
        if not self.is_configured():
            return {
                "success": False,
                "configured": False,
                "bank_id": bank_id,
                "items": [],
                "total": 0,
                "error": "Hindsight is not configured.",
            }

        start = time.perf_counter()
        client = self._get_client()
        try:
            res = client.list_memories(bank_id=bank_id, limit=limit)
            latency_ms = int((time.perf_counter() - start) * 1000)
            raw_items = getattr(res, "items", None) or []
            items = []
            for item in raw_items:
                items.append(
                    {
                        "id": getattr(item, "id", ""),
                        "text": getattr(item, "text", ""),
                        "type": getattr(item, "fact_type", "world") or "world",
                        "context": getattr(item, "context", "") or "",
                        "timestamp": getattr(item, "occurred_start", None)
                        or getattr(item, "mentioned_at", None)
                        or getattr(item, "updated_at", None)
                        or "",
                        "entities": getattr(item, "entities", None) or [],
                        "tags": getattr(item, "tags", None) or [],
                    }
                )
            total = getattr(res, "total", len(items))
            self._log_activity(
                user_id=user_id,
                customer_id=customer_id,
                bank_id=bank_id,
                operation="list_memories",
                input_summary=f"Listed up to {limit} memories",
                result_count=len(items),
                results_preview=[{"text": i["text"], "type": i["type"]} for i in items[:5]],
                success=True,
                error_message="",
                latency_ms=latency_ms,
            )
            return {
                "success": True,
                "configured": True,
                "bank_id": bank_id,
                "items": items,
                "total": total,
                "latency_ms": latency_ms,
            }
        except Exception as exc:
            latency_ms = int((time.perf_counter() - start) * 1000)
            err = str(exc)
            if "404" in err or "not found" in err.lower():
                return {
                    "success": True,
                    "configured": True,
                    "bank_id": bank_id,
                    "items": [],
                    "total": 0,
                    "note": "Memory bank has not been populated yet.",
                    "latency_ms": latency_ms,
                }
            return {
                "success": False,
                "configured": True,
                "bank_id": bank_id,
                "items": [],
                "total": 0,
                "error": err,
                "latency_ms": latency_ms,
            }

    def delete_customer_bank(self, bank_id: str) -> dict[str, Any]:
        """Delete a customer's Hindsight bank when the customer is deleted."""
        self._ensured_banks.discard(bank_id)
        if not self.is_configured():
            return {"success": False, "configured": False}
        try:
            client = self._get_client()
            client.delete_bank(bank_id=bank_id)
            return {"success": True, "configured": True, "bank_id": bank_id}
        except Exception as exc:
            return {"success": False, "configured": True, "error": str(exc)}

    def test_connection(self) -> dict[str, Any]:
        """Check live connectivity to the configured Hindsight server."""
        if not self.is_configured():
            return {
                "connected": False,
                "configured": False,
                "base_url": self.base_url,
                "error": "HINDSIGHT_API_KEY is missing in .env (unless pointing to a local Hindsight instance).",
            }
        start = time.perf_counter()
        client = self._get_client()
        try:
            version_info = client.get_version()
            latency_ms = int((time.perf_counter() - start) * 1000)
            return {
                "connected": True,
                "configured": True,
                "base_url": self.base_url,
                "version": str(version_info),
                "latency_ms": latency_ms,
            }
        except Exception as exc:
            latency_ms = int((time.perf_counter() - start) * 1000)
            return {
                "connected": False,
                "configured": True,
                "base_url": self.base_url,
                "error": str(exc),
                "latency_ms": latency_ms,
            }
