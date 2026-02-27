"""Model-Agnostic Gateway API — model registry, auto-selection, benchmarking, fallback."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.schemas.gateway import (
    BenchmarkResponse,
    ModelRegisterRequest,
    ModelResponse,
    ModelSelectRequest,
    ModelSelectResponse,
    ModelUpdateRequest,
    RecordUsageRequest,
    UsageResponse,
)
from app.services.gateway import GatewayService

router = APIRouter(prefix="/gateway", tags=["Model Gateway"])


@router.post("/models", response_model=ModelResponse)
async def register_model(
    payload: ModelRegisterRequest,
    db: AsyncSession = Depends(get_db),
) -> ModelResponse:
    svc = GatewayService(db)
    result = await svc.register_model(**payload.model_dump())
    await db.commit()
    return ModelResponse(**result)


@router.get("/models", response_model=list[ModelResponse])
async def list_models(
    provider: str | None = None,
    status: str | None = None,
    capability: str | None = None,
    enabled_only: bool = True,
    db: AsyncSession = Depends(get_db),
) -> list[ModelResponse]:
    svc = GatewayService(db)
    models = await svc.list_models(
        provider=provider, status=status,
        capability=capability, enabled_only=enabled_only,
    )
    return [ModelResponse(**m) for m in models]


@router.get("/models/{model_id}", response_model=ModelResponse)
async def get_model(
    model_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> ModelResponse:
    svc = GatewayService(db)
    return ModelResponse(**await svc.get_model(model_id))


@router.patch("/models/{model_id}", response_model=ModelResponse)
async def update_model(
    model_id: uuid.UUID,
    payload: ModelUpdateRequest,
    db: AsyncSession = Depends(get_db),
) -> ModelResponse:
    svc = GatewayService(db)
    result = await svc.update_model(model_id, **payload.model_dump(exclude_unset=True))
    await db.commit()
    return ModelResponse(**result)


@router.delete("/models/{model_id}")
async def delete_model(
    model_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> dict:
    svc = GatewayService(db)
    result = await svc.delete_model(model_id)
    await db.commit()
    return result


@router.post("/select", response_model=ModelSelectResponse)
async def select_model(
    payload: ModelSelectRequest,
    db: AsyncSession = Depends(get_db),
) -> ModelSelectResponse:
    svc = GatewayService(db)
    result = await svc.select_best_model(**payload.model_dump())
    if result.get("selected"):
        result["selected"] = ModelResponse(**result["selected"])
    return ModelSelectResponse(**result)


@router.get("/models/{model_id}/fallback-chain", response_model=list[ModelResponse])
async def fallback_chain(
    model_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> list[ModelResponse]:
    svc = GatewayService(db)
    chain = await svc.get_fallback_chain(model_id)
    return [ModelResponse(**m) for m in chain]


@router.post("/usage", response_model=UsageResponse)
async def record_usage(
    payload: RecordUsageRequest,
    db: AsyncSession = Depends(get_db),
) -> UsageResponse:
    svc = GatewayService(db)
    result = await svc.record_usage(**payload.model_dump())
    await db.commit()
    return UsageResponse(**result)


@router.get("/benchmark", response_model=BenchmarkResponse)
async def benchmark(
    db: AsyncSession = Depends(get_db),
) -> BenchmarkResponse:
    svc = GatewayService(db)
    return BenchmarkResponse(**await svc.benchmark_report())
