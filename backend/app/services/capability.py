"""Capability intelligence service — contract management, versioning, NL translation."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.models.capability import CapabilityContract, CapabilityVersion
from app.models.mcp_server import MCPServer
from app.schemas.capability import (
    CapabilityContractCreate,
    CapabilityContractUpdate,
    NLCapabilityMatch,
    NLCapabilityResponse,
)
from app.services.embedding import EmbeddingService

logger = get_logger(__name__)


class CapabilityIntelligenceService:
    """Manages capability contracts, versioning, auto-embedding, and NL translation."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.embedding_service = EmbeddingService(db)

    # ── Contract CRUD ────────────────────────────────────────────

    async def create_contract(self, payload: CapabilityContractCreate) -> CapabilityContract:
        """Create a new capability contract and auto-generate NL summary."""
        # Auto-generate NL summary if not provided
        nl_summary = payload.natural_language_summary
        if not nl_summary:
            nl_summary = self._generate_nl_summary(payload)

        contract = CapabilityContract(
            mcp_server_id=payload.mcp_server_id,
            name=payload.name,
            version=payload.version,
            description=payload.description,
            natural_language_summary=nl_summary,
            input_schema=payload.input_schema,
            output_schema=payload.output_schema,
            examples=payload.examples,
            side_effects=payload.side_effects,
            idempotent=payload.idempotent,
            deterministic=payload.deterministic,
            max_execution_time_ms=payload.max_execution_time_ms,
            rate_limit_per_minute=payload.rate_limit_per_minute,
            data_inputs=payload.data_inputs,
            data_outputs=payload.data_outputs,
            pii_fields=payload.pii_fields,
            data_retention_hours=payload.data_retention_hours,
            requires_capabilities=payload.requires_capabilities,
            conflicts_with=payload.conflicts_with,
            tags=payload.tags,
            domain=payload.domain,
        )

        self.db.add(contract)
        await self.db.flush()
        await self.db.refresh(contract)

        # Create initial version record
        await self._create_version(
            contract, change_type="major", change_description="Initial contract creation"
        )

        # Update MCP capability hash
        await self._update_mcp_capability_hash(payload.mcp_server_id)

        # Re-index MCP embeddings to include this contract
        await self._reindex_mcp_with_contracts(payload.mcp_server_id)

        logger.info("Capability contract created", contract_id=str(contract.id), name=contract.name)
        return contract

    async def update_contract(
        self, contract_id: uuid.UUID, payload: CapabilityContractUpdate
    ) -> CapabilityContract | None:
        """Update a contract and track version changes."""
        result = await self.db.execute(
            select(CapabilityContract).where(CapabilityContract.id == contract_id)
        )
        contract = result.scalar_one_or_none()
        if not contract:
            return None

        update_data = payload.model_dump(exclude_unset=True)
        if not update_data:
            return contract

        # Detect breaking changes
        breaking = self._detect_breaking_changes(contract, update_data)
        change_type = "major" if breaking else "minor"
        changes = [f"{k}: updated" for k in update_data.keys()]

        for field, value in update_data.items():
            setattr(contract, field, value)

        # Bump version
        old_version = contract.version
        contract.version = self._bump_version(old_version, change_type)

        await self.db.flush()
        await self.db.refresh(contract)

        # Record version
        await self._create_version(
            contract,
            change_type=change_type,
            change_description=f"Updated fields: {', '.join(update_data.keys())}",
            breaking_changes=breaking,
        )

        # Update MCP hash and re-embed
        await self._update_mcp_capability_hash(contract.mcp_server_id)
        await self._reindex_mcp_with_contracts(contract.mcp_server_id)

        logger.info(
            "Capability contract updated",
            contract_id=str(contract_id),
            old_version=old_version,
            new_version=contract.version,
            change_type=change_type,
        )
        return contract

    async def get_contract(self, contract_id: uuid.UUID) -> CapabilityContract | None:
        result = await self.db.execute(
            select(CapabilityContract).where(CapabilityContract.id == contract_id)
        )
        return result.scalar_one_or_none()

    async def list_contracts(
        self,
        mcp_server_id: uuid.UUID | None = None,
        domain: str | None = None,
    ) -> list[CapabilityContract]:
        query = select(CapabilityContract)
        if mcp_server_id:
            query = query.where(CapabilityContract.mcp_server_id == mcp_server_id)
        if domain:
            query = query.where(CapabilityContract.domain == domain)
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def delete_contract(self, contract_id: uuid.UUID) -> bool:
        result = await self.db.execute(
            select(CapabilityContract).where(CapabilityContract.id == contract_id)
        )
        contract = result.scalar_one_or_none()
        if not contract:
            return False
        mcp_id = contract.mcp_server_id
        await self.db.delete(contract)
        await self.db.flush()
        await self._update_mcp_capability_hash(mcp_id)
        return True

    async def get_versions(self, contract_id: uuid.UUID) -> list[CapabilityVersion]:
        result = await self.db.execute(
            select(CapabilityVersion)
            .where(CapabilityVersion.contract_id == contract_id)
            .order_by(CapabilityVersion.created_at.desc())
        )
        return list(result.scalars().all())

    # ── NL → Capability Translation ──────────────────────────────

    async def translate_nl_to_capabilities(
        self, query: str, top_k: int = 5, min_similarity: float = 0.3
    ) -> NLCapabilityResponse:
        """Translate a natural language query into matching capability contracts."""
        # Get all contracts with their MCP info
        result = await self.db.execute(
            select(CapabilityContract, MCPServer)
            .join(MCPServer, CapabilityContract.mcp_server_id == MCPServer.id)
            .where(CapabilityContract.status == "active", MCPServer.enabled.is_(True))
        )
        rows = result.all()

        if not rows:
            return NLCapabilityResponse(query=query, matches=[], total_capabilities_searched=0)

        # Build text representations for each contract
        texts = []
        for contract, mcp in rows:
            text = self._contract_to_embedding_text(contract)
            texts.append(text)

        # Embed query and all contract texts
        query_embedding = self.embedding_service.embed_text(query)
        contract_embeddings = self.embedding_service.embed_batch(texts)

        # Score and rank
        matches: list[NLCapabilityMatch] = []
        for i, (contract, mcp) in enumerate(rows):
            similarity = EmbeddingService.cosine_similarity(query_embedding, contract_embeddings[i])
            if similarity >= min_similarity:
                matches.append(
                    NLCapabilityMatch(
                        contract_id=contract.id,
                        contract_name=contract.name,
                        mcp_server_id=mcp.id,
                        mcp_name=mcp.name,
                        similarity_score=round(similarity, 4),
                        natural_language_summary=contract.natural_language_summary,
                        description=contract.description,
                    )
                )

        matches.sort(key=lambda m: m.similarity_score, reverse=True)
        matches = matches[:top_k]

        return NLCapabilityResponse(
            query=query,
            matches=matches,
            total_capabilities_searched=len(rows),
        )

    # ── Auto-Embedding ───────────────────────────────────────────

    async def _reindex_mcp_with_contracts(self, mcp_server_id: uuid.UUID) -> None:
        """Re-embed MCP using enriched contract data."""
        result = await self.db.execute(
            select(MCPServer).where(MCPServer.id == mcp_server_id)
        )
        mcp = result.scalar_one_or_none()
        if not mcp:
            return

        # Build enriched text using contracts
        contracts = await self.list_contracts(mcp_server_id=mcp_server_id)
        parts = [self.embedding_service.build_capability_text(mcp)]

        for contract in contracts:
            parts.append(self._contract_to_embedding_text(contract))

        enriched_text = " | ".join(parts)
        embedding = self.embedding_service.embed_text(enriched_text)
        mcp.capability_embedding = embedding
        await self.db.flush()

    # ── Internal Helpers ─────────────────────────────────────────

    def _generate_nl_summary(self, payload: CapabilityContractCreate) -> str:
        """Auto-generate a natural language summary from contract fields."""
        parts = [f"This capability '{payload.name}' {payload.description}."]
        if payload.input_schema:
            inputs = list(payload.input_schema.get("properties", {}).keys())
            if inputs:
                parts.append(f"It accepts: {', '.join(inputs)}.")
        if payload.output_schema:
            outputs = list(payload.output_schema.get("properties", {}).keys())
            if outputs:
                parts.append(f"It produces: {', '.join(outputs)}.")
        if payload.side_effects:
            parts.append(f"It has side effects: {', '.join(payload.side_effects)}.")
        if payload.pii_fields:
            parts.append(f"WARNING: Handles PII fields: {', '.join(payload.pii_fields)}.")
        if payload.domain:
            parts.append(f"Domain: {payload.domain}.")
        return " ".join(parts)

    def _contract_to_embedding_text(self, contract: CapabilityContract) -> str:
        """Convert a contract to text for embedding."""
        parts = [
            f"Capability: {contract.name}",
            f"Description: {contract.description}",
        ]
        if contract.natural_language_summary:
            parts.append(f"Summary: {contract.natural_language_summary}")
        if contract.tags:
            parts.append(f"Tags: {', '.join(contract.tags)}")
        if contract.domain:
            parts.append(f"Domain: {contract.domain}")
        if contract.data_inputs:
            parts.append(f"Inputs: {', '.join(contract.data_inputs)}")
        if contract.data_outputs:
            parts.append(f"Outputs: {', '.join(contract.data_outputs)}")
        return " | ".join(parts)

    def _detect_breaking_changes(
        self, contract: CapabilityContract, updates: dict
    ) -> list[str]:
        """Detect if updates contain breaking changes."""
        breaking: list[str] = []

        if "input_schema" in updates:
            old_props = set(contract.input_schema.get("properties", {}).keys())
            new_props = set(updates["input_schema"].get("properties", {}).keys())
            removed = old_props - new_props
            if removed:
                breaking.append(f"Removed input fields: {removed}")

        if "output_schema" in updates:
            old_props = set(contract.output_schema.get("properties", {}).keys())
            new_props = set(updates["output_schema"].get("properties", {}).keys())
            removed = old_props - new_props
            if removed:
                breaking.append(f"Removed output fields: {removed}")

        if "idempotent" in updates and contract.idempotent and not updates["idempotent"]:
            breaking.append("Changed from idempotent to non-idempotent")

        if "deterministic" in updates and contract.deterministic and not updates["deterministic"]:
            breaking.append("Changed from deterministic to non-deterministic")

        return breaking

    async def _create_version(
        self,
        contract: CapabilityContract,
        change_type: str,
        change_description: str,
        breaking_changes: list[str] | None = None,
    ) -> CapabilityVersion:
        """Record a version snapshot of a contract."""
        version = CapabilityVersion(
            contract_id=contract.id,
            version=contract.version,
            change_type=change_type,
            change_description=change_description,
            schema_snapshot={
                "input_schema": contract.input_schema,
                "output_schema": contract.output_schema,
                "side_effects": contract.side_effects,
                "idempotent": contract.idempotent,
                "deterministic": contract.deterministic,
            },
            breaking_changes=breaking_changes or [],
        )
        self.db.add(version)
        await self.db.flush()
        return version

    async def _update_mcp_capability_hash(self, mcp_server_id: uuid.UUID) -> None:
        """Compute and store a hash of all capability contracts for an MCP."""
        contracts = await self.list_contracts(mcp_server_id=mcp_server_id)
        hash_data = json.dumps(
            [{"name": c.name, "version": c.version, "input": c.input_schema, "output": c.output_schema}
             for c in contracts],
            sort_keys=True,
        )
        cap_hash = hashlib.sha256(hash_data.encode()).hexdigest()

        result = await self.db.execute(
            select(MCPServer).where(MCPServer.id == mcp_server_id)
        )
        mcp = result.scalar_one_or_none()
        if mcp:
            mcp.capability_hash = cap_hash
            mcp.last_capability_check = datetime.now(timezone.utc)
            await self.db.flush()

    @staticmethod
    def _bump_version(version: str, change_type: str) -> str:
        """Bump a semantic version string."""
        parts = version.split(".")
        if len(parts) != 3:
            return "1.0.1"
        major, minor, patch = int(parts[0]), int(parts[1]), int(parts[2])
        if change_type == "major":
            return f"{major + 1}.0.0"
        elif change_type == "minor":
            return f"{major}.{minor + 1}.0"
        else:
            return f"{major}.{minor}.{patch + 1}"
