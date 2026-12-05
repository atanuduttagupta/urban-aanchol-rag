from collections.abc import Generator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status

from backend.app.api.schemas.inventory import (
    CreateHoldRequest,
    HoldCreationResponse,
    HoldRecordResponse,
    HoldReleaseResponse,
    InventoryResponse,
    ReservationCheckRequest,
    ReservationDecisionResponse,
)
from backend.app.audit.models import AuditContext
from backend.app.audit.repository import AuditRepository
from backend.app.database.connection import get_database_connection
from backend.app.inventory.inventory_repository import (
    PostgresInventoryRepository,
)
from backend.app.inventory.inventory_service import InventoryService
from backend.app.inventory.models import (
    HoldReleaseReason,
    ReservationReason,
)

router = APIRouter(prefix="/api/inventory", tags=["Inventory"])


def get_inventory_service() -> Generator[
    tuple[InventoryService, AuditContext], None, None
]:
    connection = get_database_connection()

    try:
        with connection.transaction():
            system_actor_id = AuditRepository(
                connection
            ).get_active_system_actor_id()

        audit_context = AuditContext(
            actor_id=system_actor_id,
            executed_by=None,
            session_id=None,
        )
        repository = PostgresInventoryRepository(connection)
        yield InventoryService(repository), audit_context
    finally:
        connection.close()


@router.get("/holds", response_model=list[HoldRecordResponse])
def list_active_holds(
    service_and_audit_context: Annotated[
        tuple[InventoryService, AuditContext],
        Depends(get_inventory_service),
    ],
    product_id: str | None = None,
) -> list[HoldRecordResponse]:
    service, _ = service_and_audit_context
    holds = service.list_active_holds(product_id)

    return [
        HoldRecordResponse(
            hold_id=hold.hold_id,
            product_id=hold.product_id,
            customer_reference=hold.customer_reference,
            quantity=hold.quantity,
            status=hold.status,
            notes=hold.notes,
            created_at=hold.created_at,
            updated_at=hold.updated_at,
        )
        for hold in holds
    ]


@router.post(
    "/holds/{hold_id}/release",
    response_model=HoldReleaseResponse,
)
def release_hold(
    hold_id: int,
    service_and_audit_context: Annotated[
        tuple[InventoryService, AuditContext],
        Depends(get_inventory_service),
    ],
) -> HoldReleaseResponse:
    service, audit_context = service_and_audit_context
    result = service.release_hold(
        hold_id,
        audit_context=audit_context,
    )

    if result.reason == HoldReleaseReason.HOLD_NOT_FOUND:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Hold not found.",
        )

    if result.reason == HoldReleaseReason.HOLD_NOT_ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Hold is no longer active.",
        )

    return HoldReleaseResponse(
        released=result.released,
        hold_id=result.hold_id,
        product_id=result.product_id,
        reason=result.reason,
    )


@router.get("/{product_id}", response_model=InventoryResponse)
def get_inventory(
    product_id: str,
    service_and_audit_context: Annotated[
        tuple[InventoryService, AuditContext],
        Depends(get_inventory_service),
    ],
) -> InventoryResponse:
    service, _ = service_and_audit_context
    inventory = service.get_inventory(product_id)

    if inventory is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Product not found.",
        )

    return InventoryResponse(
        product_id=inventory.product_id,
        stock_quantity=inventory.stock_quantity,
        reserved_quantity=inventory.reserved_quantity,
        available_quantity=inventory.available_quantity,
        admin_availability=inventory.admin_availability,
        customer_availability=inventory.customer_availability,
        can_reserve=inventory.can_reserve,
    )


@router.post(
    "/check-reservation",
    response_model=ReservationDecisionResponse,
)
def check_reservation(
    request: ReservationCheckRequest,
    service_and_audit_context: Annotated[
        tuple[InventoryService, AuditContext],
        Depends(get_inventory_service),
    ],
) -> ReservationDecisionResponse:
    service, _ = service_and_audit_context
    decision = service.check_reservation(
        request.product_id,
        request.quantity,
    )

    return ReservationDecisionResponse(
        allowed=decision.allowed,
        product_id=decision.product_id,
        requested_quantity=decision.requested_quantity,
        available_quantity=decision.available_quantity,
        customer_availability=decision.customer_availability,
        reason=decision.reason,
    )


@router.post(
    "/create-hold",
    response_model=HoldCreationResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_hold(
    request: CreateHoldRequest,
    response: Response,
    service_and_audit_context: Annotated[
        tuple[InventoryService, AuditContext],
        Depends(get_inventory_service),
    ],
) -> HoldCreationResponse:
    service, audit_context = service_and_audit_context
    result = service.create_hold(
        product_id=request.product_id,
        quantity=request.quantity,
        customer_reference=request.customer_reference,
        notes=request.notes,
        audit_context=audit_context,
    )

    if result.created:
        response.status_code = status.HTTP_201_CREATED
    elif result.reason == ReservationReason.PRODUCT_NOT_FOUND:
        response.status_code = status.HTTP_404_NOT_FOUND
    else:
        response.status_code = status.HTTP_409_CONFLICT

    return HoldCreationResponse(
        created=result.created,
        hold_id=result.hold_id,
        product_id=result.product_id,
        requested_quantity=result.requested_quantity,
        available_quantity=result.available_quantity,
        customer_availability=result.customer_availability,
        reason=result.reason,
    )
