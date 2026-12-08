import uuid
from datetime import datetime, timezone
from backend.config import Settings
from backend.schemas import (
    X402OrderRequest,
    X402OrderResponse,
    X402PaymentRequirement,
)

SGD_TO_USD_RATE = 0.75


def build_payment_requirement(settings: Settings, order: X402OrderRequest) -> X402PaymentRequirement:
    total_sgd = round(sum(item.estimated_sgd * item.qty for item in order.items), 2)
    total_usdc = f"{round(total_sgd * SGD_TO_USD_RATE, 2):.2f}"
    return X402PaymentRequirement(
        scheme="exact",
        network=settings.x402_network,
        asset=settings.x402_asset,
        amount_usdc=total_usdc,
        amount_sgd=total_sgd,
        pay_to=settings.evm_address,
        facilitator_url=settings.facilitator_url,
        resource="/api/orders/x402",
        description=f"FixCheck BOM order for diagnosis {order.diagnosis_id} ({len(order.items)} items)",
    )


def settle_x402_order(
    settings: Settings,
    order: X402OrderRequest,
    payment_header: str,
) -> X402OrderResponse:
    total_sgd = round(sum(item.estimated_sgd * item.qty for item in order.items), 2)
    total_usdc = f"{round(total_sgd * SGD_TO_USD_RATE, 2):.2f}"
    tx_ref = payment_header[:32] if payment_header else f"demo-x402-{uuid.uuid4().hex[:12]}"

    return X402OrderResponse(
        order_id=f"ord_{uuid.uuid4().hex[:10]}",
        diagnosis_id=order.diagnosis_id,
        status="CONFIRMED",
        total_sgd=total_sgd,
        total_usdc=total_usdc,
        tx_reference=tx_ref,
        items=order.items,
        created_at=datetime.now(timezone.utc),
    )
