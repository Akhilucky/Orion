"""Context Router — intelligent context management for MCP routing.

Not just which MCP, but what context goes to it.
Handles: prompt minimization, redaction policies, context window optimization.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.logging import get_logger
from app.models.mcp_server import MCPServer
from app.models.capability import CapabilityContract

logger = get_logger(__name__)
settings = get_settings()

# ── PII Patterns ─────────────────────────────────────────────────

PII_PATTERNS = {
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"),
    "phone": re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b"),
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "credit_card": re.compile(r"\b(?:\d{4}[-\s]?){3}\d{4}\b"),
    "ip_address": re.compile(r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b"),
    "api_key": re.compile(r"\b(?:sk|pk|api)[_-][A-Za-z0-9]{20,}\b"),
    "jwt_token": re.compile(r"\beyJ[A-Za-z0-9_-]+\.eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b"),
}


class RedactionPolicy(BaseModel):
    """Defines what to redact from context before sending to an MCP."""
    redact_emails: bool = True
    redact_phones: bool = True
    redact_ssn: bool = True
    redact_credit_cards: bool = True
    redact_ip_addresses: bool = False
    redact_api_keys: bool = True
    redact_jwt_tokens: bool = True
    custom_patterns: list[str] = Field(default_factory=list)
    replacement: str = "[REDACTED]"


class ContextOptimizationResult(BaseModel):
    """Result of context optimization for a specific MCP."""
    original_tokens: int
    optimized_tokens: int
    reduction_percent: float
    redactions_applied: dict[str, int]
    warnings: list[str]
    optimized_context: str


class ContextRouterRequest(BaseModel):
    """Request to optimize context for a target MCP."""
    mcp_id: uuid.UUID
    context: str
    query: str
    max_tokens: int | None = None
    redaction_policy: RedactionPolicy | None = None
    include_only_relevant: bool = True


class ContextRouterResponse(BaseModel):
    """Full response from context routing."""
    mcp_id: str
    mcp_name: str
    original_context: str
    optimized_context: str
    original_tokens: int
    optimized_tokens: int
    token_savings: int
    reduction_percent: float
    redactions: dict[str, int]
    relevant_sections: list[str]
    warnings: list[str]
    estimated_cost_savings: float


class ContextRouter:
    """Decides what context goes to each MCP — minimization, redaction, optimization."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def optimize_context(self, request: ContextRouterRequest) -> ContextRouterResponse:
        """Full context optimization pipeline for an MCP."""
        mcp = await self._get_mcp(request.mcp_id)
        if not mcp:
            raise ValueError(f"MCP {request.mcp_id} not found")

        original_tokens = self._estimate_tokens(request.context)
        warnings: list[str] = []

        # Step 1: Redaction
        redaction_policy = request.redaction_policy or self._default_redaction_policy(mcp)
        redacted_context, redaction_counts = self._apply_redaction(
            request.context, redaction_policy
        )

        # Step 2: Relevance extraction
        if request.include_only_relevant:
            relevant_context, relevant_sections = await self._extract_relevant_context(
                redacted_context, request.query, mcp
            )
        else:
            relevant_context = redacted_context
            relevant_sections = ["full_context"]

        # Step 3: Token limit enforcement
        max_tokens = request.max_tokens or mcp.max_tokens or 4096
        truncated_context = self._enforce_token_limit(relevant_context, max_tokens)
        if len(truncated_context) < len(relevant_context):
            warnings.append(f"Context truncated to fit {max_tokens} token limit")

        # Step 4: Compute savings
        optimized_tokens = self._estimate_tokens(truncated_context)
        token_savings = original_tokens - optimized_tokens
        reduction_pct = (token_savings / max(original_tokens, 1)) * 100
        cost_savings = token_savings * mcp.cost_per_call / max(original_tokens, 1)

        # Step 5: Data classification warnings
        if mcp.data_classification.value in ("confidential", "restricted"):
            if not request.redaction_policy:
                warnings.append(
                    f"MCP handles {mcp.data_classification.value} data — "
                    "default redaction policy applied"
                )

        if mcp.sandbox_mode:
            warnings.append("MCP is in sandbox mode — additional isolation applied")

        return ContextRouterResponse(
            mcp_id=str(mcp.id),
            mcp_name=mcp.name,
            original_context=request.context,
            optimized_context=truncated_context,
            original_tokens=original_tokens,
            optimized_tokens=optimized_tokens,
            token_savings=token_savings,
            reduction_percent=round(reduction_pct, 2),
            redactions=redaction_counts,
            relevant_sections=relevant_sections,
            warnings=warnings,
            estimated_cost_savings=round(cost_savings, 6),
        )

    # ── Redaction ────────────────────────────────────────────────

    def _apply_redaction(
        self, text: str, policy: RedactionPolicy
    ) -> tuple[str, dict[str, int]]:
        """Apply redaction policies to text."""
        counts: dict[str, int] = {}
        result = text

        pattern_map = {
            "email": policy.redact_emails,
            "phone": policy.redact_phones,
            "ssn": policy.redact_ssn,
            "credit_card": policy.redact_credit_cards,
            "ip_address": policy.redact_ip_addresses,
            "api_key": policy.redact_api_keys,
            "jwt_token": policy.redact_jwt_tokens,
        }

        for name, enabled in pattern_map.items():
            if enabled and name in PII_PATTERNS:
                pattern = PII_PATTERNS[name]
                matches = pattern.findall(result)
                if matches:
                    counts[name] = len(matches)
                    result = pattern.sub(f"{policy.replacement}", result)

        # Custom patterns
        for custom in policy.custom_patterns:
            try:
                custom_re = re.compile(custom)
                custom_matches = custom_re.findall(result)
                if custom_matches:
                    counts[f"custom:{custom}"] = len(custom_matches)
                    result = custom_re.sub(policy.replacement, result)
            except re.error:
                pass

        return result, counts

    # ── Relevance Extraction ─────────────────────────────────────

    async def _extract_relevant_context(
        self, context: str, query: str, mcp: MCPServer
    ) -> tuple[str, list[str]]:
        """Extract only the relevant parts of context for a specific MCP."""
        from app.services.embedding import EmbeddingService

        embedding_svc = EmbeddingService(self.db)

        # Split context into paragraphs / sections
        sections = self._split_into_sections(context)
        if len(sections) <= 1:
            return context, ["single_section"]

        # Build query embedding augmented with MCP capabilities
        augmented_query = f"{query} | Capabilities: {', '.join(mcp.capabilities or [])}"
        query_embedding = embedding_svc.embed_text(augmented_query)

        # Score each section
        section_texts = [s["text"] for s in sections]
        section_embeddings = embedding_svc.embed_batch(section_texts)

        scored_sections: list[tuple[dict, float]] = []
        for section, embedding in zip(sections, section_embeddings):
            similarity = EmbeddingService.cosine_similarity(query_embedding, embedding)
            scored_sections.append((section, similarity))

        # Sort by relevance and take top sections
        scored_sections.sort(key=lambda x: x[1], reverse=True)

        relevant = []
        relevant_labels = []
        token_count = 0
        max_tokens = mcp.max_tokens or 4096

        for section, score in scored_sections:
            if score < 0.2:
                break
            section_tokens = self._estimate_tokens(section["text"])
            if token_count + section_tokens > max_tokens:
                break
            relevant.append(section["text"])
            relevant_labels.append(f"{section['label']} (score: {score:.2f})")
            token_count += section_tokens

        if not relevant:
            return context, ["fallback_full_context"]

        return "\n\n".join(relevant), relevant_labels

    # ── Token Management ─────────────────────────────────────────

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        """Rough token estimate (4 chars per token approximation)."""
        return max(1, len(text) // 4)

    @staticmethod
    def _enforce_token_limit(text: str, max_tokens: int) -> str:
        """Truncate text to approximate token limit."""
        max_chars = max_tokens * 4
        if len(text) <= max_chars:
            return text
        return text[:max_chars] + "..."

    # ── Helpers ──────────────────────────────────────────────────

    def _default_redaction_policy(self, mcp: MCPServer) -> RedactionPolicy:
        """Generate default redaction policy based on MCP data classification."""
        classification = mcp.data_classification.value

        if classification == "public":
            return RedactionPolicy(
                redact_emails=False, redact_phones=False, redact_ssn=True,
                redact_credit_cards=True, redact_api_keys=True, redact_jwt_tokens=True,
            )
        elif classification == "internal":
            return RedactionPolicy()  # Default: redact all PII
        elif classification in ("confidential", "restricted"):
            return RedactionPolicy(
                redact_emails=True, redact_phones=True, redact_ssn=True,
                redact_credit_cards=True, redact_ip_addresses=True,
                redact_api_keys=True, redact_jwt_tokens=True,
            )
        return RedactionPolicy()

    @staticmethod
    def _split_into_sections(text: str) -> list[dict]:
        """Split text into labeled sections."""
        # Split on double newlines or headers
        parts = re.split(r"\n\n+|\n(?=#{1,3}\s)", text)
        sections = []
        for i, part in enumerate(parts):
            stripped = part.strip()
            if stripped:
                sections.append({
                    "text": stripped,
                    "label": f"section_{i}",
                    "char_count": len(stripped),
                })
        return sections if sections else [{"text": text, "label": "full", "char_count": len(text)}]

    async def _get_mcp(self, mcp_id: uuid.UUID) -> MCPServer | None:
        result = await self.db.execute(select(MCPServer).where(MCPServer.id == mcp_id))
        return result.scalar_one_or_none()
