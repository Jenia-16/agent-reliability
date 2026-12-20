"""initial_schema

Revision ID: 5e0847b01152
Revises:
Create Date: 2026-12-20 15:32:44.399647

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5e0847b01152"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the nine ShopSphere tables in dependency order."""
    op.create_table(
        "customers",
        sa.Column(
            "customer_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("membership_tier", sa.String(length=20), nullable=False),
        sa.Column(
            "refund_destination_verified",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "email = lower(email) AND email ~ '^[^@[:space:]]+@[^@[:space:]]+$'",
            name=op.f("ck_customers_email"),
        ),
        sa.CheckConstraint(
            "membership_tier IN ('standard', 'silver', 'gold')",
            name=op.f("ck_customers_membership_tier"),
        ),
        sa.CheckConstraint(
            "name ~ '^[^[:space:]](.*[^[:space:]])?$' AND email ~ '^[^[:space:]](.*[^[:space:]])?$'",
            name=op.f("ck_customers_labels"),
        ),
        sa.CheckConstraint(
            "updated_at >= created_at", name=op.f("ck_customers_updated")
        ),
        sa.PrimaryKeyConstraint("customer_id", name=op.f("pk_customers")),
        sa.UniqueConstraint("email", name="uq_customers_email"),
    )
    op.create_table(
        "products",
        sa.Column(
            "product_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "return_policy_override",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "replacement_policy_override",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "category IN ('Electronics','Clothing','Home and Kitchen','Books','Personal Care')",
            name=op.f("ck_products_category"),
        ),
        sa.CheckConstraint(
            "jsonb_typeof(return_policy_override) = 'object' AND jsonb_typeof(replacement_policy_override) = 'object'",
            name=op.f("ck_products_objects"),
        ),
        sa.CheckConstraint(
            "name ~ '^[^[:space:]](.*[^[:space:]])?$' AND description ~ '^[^[:space:]](.*[^[:space:]])?$'",
            name=op.f("ck_products_labels"),
        ),
        sa.CheckConstraint(
            "updated_at >= created_at", name=op.f("ck_products_updated")
        ),
        sa.PrimaryKeyConstraint("product_id", name=op.f("pk_products")),
    )
    op.create_table(
        "action_approvals",
        sa.Column(
            "approval_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("operation_id", sa.Uuid(), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("action_type", sa.String(length=30), nullable=False),
        sa.Column(
            "action_parameters",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(status = 'expired' OR (approved_at IS NOT NULL) = (status IN ('approved','consumed'))) AND (consumed_at IS NOT NULL) = (status = 'consumed')",
            name=op.f("ck_action_approvals_grant"),
        ),
        sa.CheckConstraint(
            "action_type IN ('cancel_order', 'initiate_refund', 'initiate_replacement', 'create_support_ticket')",
            name=op.f("ck_action_approvals_action_type"),
        ),
        sa.CheckConstraint(
            "isfinite(created_at) AND isfinite(expires_at) AND ((approved_at IS NULL AND expires_at = created_at + interval '30 minutes') OR (approved_at IS NOT NULL AND approved_at >= created_at AND approved_at < created_at + interval '30 minutes' AND expires_at = approved_at + interval '15 minutes'))",
            name=op.f("ck_action_approvals_deadline"),
        ),
        sa.CheckConstraint(
            "jsonb_typeof(action_parameters) = 'object'",
            name=op.f("ck_action_approvals_objects"),
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'consumed', 'rejected', 'expired')",
            name=op.f("ck_action_approvals_status"),
        ),
        sa.CheckConstraint(
            "consumed_at IS NULL OR (approved_at IS NOT NULL AND consumed_at >= approved_at AND consumed_at < expires_at)",
            name=op.f("ck_action_approvals_consumption"),
        ),
        sa.ForeignKeyConstraint(
            ["customer_id"],
            ["customers.customer_id"],
            name="fk_approvals_customer",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("approval_id", name=op.f("pk_action_approvals")),
        sa.UniqueConstraint(
            "approval_id", "operation_id", "customer_id", name="uq_approvals_owner"
        ),
        sa.UniqueConstraint("approval_id", "operation_id", name="uq_approvals_pair"),
        sa.UniqueConstraint("operation_id", name="uq_approvals_operation"),
    )
    op.create_index(
        "ix_approvals_customer_status",
        "action_approvals",
        ["customer_id", "status"],
        unique=False,
    )
    op.create_table(
        "product_variants",
        sa.Column(
            "variant_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("sku", sa.String(length=100), nullable=False),
        sa.Column("size", sa.String(length=30), nullable=True),
        sa.Column("colour", sa.String(length=50), nullable=True),
        sa.Column("current_price", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("stock_quantity", sa.Integer(), nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(current_price >= 0 AND current_price < 'Infinity'::numeric)",
            name=op.f("ck_product_variants_amounts"),
        ),
        sa.CheckConstraint(
            "sku ~ '^[^[:space:]](.*[^[:space:]])?$' AND size ~ '^[^[:space:]](.*[^[:space:]])?$' AND colour ~ '^[^[:space:]](.*[^[:space:]])?$'",
            name=op.f("ck_product_variants_labels"),
        ),
        sa.CheckConstraint(
            "stock_quantity >= 0", name=op.f("ck_product_variants_stock")
        ),
        sa.CheckConstraint(
            "updated_at >= created_at", name=op.f("ck_product_variants_updated")
        ),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.product_id"],
            name="fk_variants_product",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("variant_id", name=op.f("pk_product_variants")),
        sa.UniqueConstraint(
            "product_id",
            "size",
            "colour",
            name="uq_variants_attributes",
            postgresql_nulls_not_distinct=True,
        ),
        sa.UniqueConstraint("sku", name="uq_variants_sku"),
    )
    op.create_table(
        "orders",
        sa.Column(
            "order_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("order_reference", sa.String(length=40), nullable=False),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("order_status", sa.String(length=20), nullable=False),
        sa.Column("payment_method", sa.String(length=20), nullable=False),
        sa.Column("payment_status", sa.String(length=25), nullable=False),
        sa.Column("item_subtotal", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("shipping_charge", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("platform_fee", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("amount_paid", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("ordered_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expected_delivery_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("shipped_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tracking_reference", sa.String(length=100), nullable=True),
        sa.Column("cancellation_approval_id", sa.Uuid(), nullable=True),
        sa.Column("cancellation_idempotency_key", sa.Uuid(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(cancelled_at IS NOT NULL) = (order_status = 'cancelled') AND (cancellation_approval_id IS NOT NULL) = (order_status = 'cancelled') AND (cancellation_idempotency_key IS NOT NULL) = (order_status = 'cancelled')",
            name=op.f("ck_orders_cancellation"),
        ),
        sa.CheckConstraint(
            "(item_subtotal >= 0 AND item_subtotal < 'Infinity'::numeric) AND (shipping_charge >= 0 AND shipping_charge < 'Infinity'::numeric) AND (platform_fee >= 0 AND platform_fee < 'Infinity'::numeric) AND (total_amount >= 0 AND total_amount < 'Infinity'::numeric) AND (amount_paid >= 0 AND amount_paid < 'Infinity'::numeric)",
            name=op.f("ck_orders_amounts"),
        ),
        sa.CheckConstraint(
            "(shipped_at IS NOT NULL) = (order_status IN ('shipped','delivered')) AND (delivered_at IS NOT NULL) = (order_status = 'delivered')",
            name=op.f("ck_orders_delivery"),
        ),
        sa.CheckConstraint(
            "CASE WHEN payment_status IN ('unpaid','failed') THEN amount_paid = 0 ELSE amount_paid = total_amount AND amount_paid > 0 END",
            name=op.f("ck_orders_collection"),
        ),
        sa.CheckConstraint(
            "order_reference ~ '^[^[:space:]](.*[^[:space:]])?$' AND tracking_reference ~ '^[^[:space:]](.*[^[:space:]])?$'",
            name=op.f("ck_orders_labels"),
        ),
        sa.CheckConstraint(
            "order_status IN ('pending', 'confirmed', 'shipped', 'delivered', 'cancelled')",
            name=op.f("ck_orders_order_status"),
        ),
        sa.CheckConstraint(
            "payment_method IN ('upi', 'credit_card', 'debit_card', 'net_banking', 'cod')",
            name=op.f("ck_orders_payment_method"),
        ),
        sa.CheckConstraint(
            "payment_status IN ('unpaid', 'paid', 'failed', 'partially_refunded', 'refunded')",
            name=op.f("ck_orders_payment_status"),
        ),
        sa.CheckConstraint(
            "total_amount = item_subtotal + shipping_charge + platform_fee",
            name=op.f("ck_orders_total"),
        ),
        sa.CheckConstraint(
            "updated_at >= greatest(ordered_at, shipped_at, delivered_at, cancelled_at) AND ordered_at <= least(shipped_at, cancelled_at, expected_delivery_at, updated_at) AND (delivered_at IS NULL OR delivered_at >= shipped_at)",
            name=op.f("ck_orders_timeline"),
        ),
        sa.ForeignKeyConstraint(
            ["cancellation_approval_id", "cancellation_idempotency_key", "customer_id"],
            [
                "action_approvals.approval_id",
                "action_approvals.operation_id",
                "action_approvals.customer_id",
            ],
            name="fk_orders_approval",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["customer_id"],
            ["customers.customer_id"],
            name="fk_orders_customer",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("order_id", name=op.f("pk_orders")),
        sa.UniqueConstraint("cancellation_approval_id", name="uq_orders_approval"),
        sa.UniqueConstraint("cancellation_idempotency_key", name="uq_orders_operation"),
        sa.UniqueConstraint("order_id", "customer_id", name="uq_orders_owner"),
        sa.UniqueConstraint("order_reference", name="uq_orders_reference"),
    )
    op.create_index(
        "ix_orders_history",
        "orders",
        ["customer_id", sa.literal_column("ordered_at DESC")],
        unique=False,
    )
    op.create_table(
        "order_items",
        sa.Column(
            "order_item_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("variant_id", sa.Uuid(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column(
            "unit_price_at_purchase", sa.Numeric(precision=12, scale=2), nullable=False
        ),
        sa.Column("unit_discount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("unit_tax", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column(
            "unit_net_amount",
            sa.Numeric(precision=12, scale=2),
            sa.Computed(
                "unit_price_at_purchase - unit_discount + unit_tax", persisted=True
            ),
            nullable=False,
        ),
        sa.Column(
            "return_policy_snapshot",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "replacement_policy_snapshot",
            postgresql.JSONB(none_as_null=True, astext_type=sa.Text()),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "(unit_price_at_purchase >= 0 AND unit_price_at_purchase < 'Infinity'::numeric) AND (unit_discount >= 0 AND unit_discount < 'Infinity'::numeric) AND (unit_tax >= 0 AND unit_tax < 'Infinity'::numeric) AND (unit_net_amount >= 0 AND unit_net_amount < 'Infinity'::numeric)",
            name=op.f("ck_order_items_amounts"),
        ),
        sa.CheckConstraint(
            "jsonb_typeof(return_policy_snapshot) = 'object' AND jsonb_typeof(replacement_policy_snapshot) = 'object'",
            name=op.f("ck_order_items_objects"),
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_order_items_quantity")),
        sa.CheckConstraint(
            "unit_discount <= unit_price_at_purchase",
            name=op.f("ck_order_items_discount"),
        ),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.order_id"],
            name="fk_items_order",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["variant_id"],
            ["product_variants.variant_id"],
            name="fk_items_variant",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("order_item_id", name=op.f("pk_order_items")),
        sa.UniqueConstraint("order_id", "order_item_id", name="uq_items_order_item"),
    )
    op.create_table(
        "refunds",
        sa.Column(
            "refund_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("order_item_id", sa.Uuid(), nullable=True),
        sa.Column("approval_id", sa.Uuid(), nullable=False),
        sa.Column("operation_id", sa.Uuid(), nullable=False),
        sa.Column("refund_type", sa.String(length=30), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=True),
        sa.Column("refund_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("refund_destination_type", sa.String(length=30), nullable=False),
        sa.Column("reason_code", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("idempotency_key", sa.Uuid(), nullable=False),
        sa.Column("failure_code", sa.String(length=50), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(completed_at IS NOT NULL) = (status = 'completed') AND updated_at >= created_at AND (completed_at IS NULL OR completed_at BETWEEN created_at AND updated_at)",
            name=op.f("ck_refunds_completion"),
        ),
        sa.CheckConstraint(
            "(refund_amount >= 0 AND refund_amount < 'Infinity'::numeric)",
            name=op.f("ck_refunds_amounts"),
        ),
        sa.CheckConstraint(
            "(refund_type = 'item_return' AND order_item_id IS NOT NULL AND quantity IS NOT NULL AND quantity > 0 AND reason_code IN ('damaged','defective','incorrect_product','change_of_mind','size_issue','colour_preference')) OR (refund_type = 'order_cancellation' AND order_item_id IS NULL AND quantity IS NULL AND reason_code = 'order_cancellation')",
            name=op.f("ck_refunds_kind"),
        ),
        sa.CheckConstraint(
            "failure_code ~ '^[^[:space:]](.*[^[:space:]])?$'",
            name=op.f("ck_refunds_labels"),
        ),
        sa.CheckConstraint(
            "refund_destination_type IN ('original_source', 'verified_cod')",
            name=op.f("ck_refunds_refund_destination_type"),
        ),
        sa.CheckConstraint(
            "status = 'processing' OR (failure_code IS NOT NULL) = (status = 'failed')",
            name=op.f("ck_refunds_failure"),
        ),
        sa.CheckConstraint(
            "status IN ('initiated', 'processing', 'completed', 'failed')",
            name=op.f("ck_refunds_status"),
        ),
        sa.CheckConstraint("refund_amount > 0", name=op.f("ck_refunds_positive")),
        sa.ForeignKeyConstraint(
            ["approval_id", "operation_id"],
            ["action_approvals.approval_id", "action_approvals.operation_id"],
            name="fk_refunds_approval",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["order_id", "order_item_id"],
            ["order_items.order_id", "order_items.order_item_id"],
            name="fk_refunds_item",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.order_id"],
            name="fk_refunds_order",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("refund_id", name=op.f("pk_refunds")),
        sa.UniqueConstraint("idempotency_key", name="uq_refunds_key"),
        sa.UniqueConstraint(
            "operation_id", "order_item_id", name="uq_refunds_operation_item"
        ),
    )
    op.create_index(
        "ix_refunds_item_status", "refunds", ["order_item_id", "status"], unique=False
    )
    op.create_index(
        "ix_refunds_order_status", "refunds", ["order_id", "status"], unique=False
    )
    op.create_index(
        "uq_refunds_cancellation",
        "refunds",
        ["operation_id"],
        unique=True,
        postgresql_where=sa.text("order_item_id IS NULL"),
    )
    op.create_table(
        "replacements",
        sa.Column(
            "replacement_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("order_item_id", sa.Uuid(), nullable=False),
        sa.Column("replacement_variant_id", sa.Uuid(), nullable=False),
        sa.Column("approval_id", sa.Uuid(), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("replacement_type", sa.String(length=30), nullable=False),
        sa.Column("reason_code", sa.String(length=50), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("idempotency_key", sa.Uuid(), nullable=False),
        sa.Column("failure_code", sa.String(length=50), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "(completed_at IS NOT NULL) = (status = 'completed') AND updated_at >= created_at AND (completed_at IS NULL OR completed_at BETWEEN created_at AND updated_at)",
            name=op.f("ck_replacements_completion"),
        ),
        sa.CheckConstraint(
            "failure_code ~ '^[^[:space:]](.*[^[:space:]])?$'",
            name=op.f("ck_replacements_labels"),
        ),
        sa.CheckConstraint(
            "reason_code IN ('damaged', 'defective', 'incorrect_product', 'size_issue', 'colour_preference')",
            name=op.f("ck_replacements_reason_code"),
        ),
        sa.CheckConstraint(
            "replacement_type IN ('same_product', 'size_exchange', 'colour_exchange', 'size_colour_exchange')",
            name=op.f("ck_replacements_replacement_type"),
        ),
        sa.CheckConstraint(
            "status = 'processing' OR (failure_code IS NOT NULL) = (status = 'failed')",
            name=op.f("ck_replacements_failure"),
        ),
        sa.CheckConstraint(
            "status IN ('initiated', 'processing', 'completed', 'failed')",
            name=op.f("ck_replacements_status"),
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_replacements_quantity")),
        sa.ForeignKeyConstraint(
            ["approval_id", "idempotency_key"],
            ["action_approvals.approval_id", "action_approvals.operation_id"],
            name="fk_replacements_approval",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["order_item_id"],
            ["order_items.order_item_id"],
            name="fk_replacements_item",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["replacement_variant_id"],
            ["product_variants.variant_id"],
            name="fk_replacements_variant",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("replacement_id", name=op.f("pk_replacements")),
        sa.UniqueConstraint("approval_id", name="uq_replacements_approval"),
        sa.UniqueConstraint("idempotency_key", name="uq_replacements_key"),
    )
    op.create_index(
        "ix_replacements_item_status",
        "replacements",
        ["order_item_id", "status"],
        unique=False,
    )
    op.create_table(
        "support_tickets",
        sa.Column(
            "ticket_id",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("customer_id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=True),
        sa.Column("order_item_id", sa.Uuid(), nullable=True),
        sa.Column("approval_id", sa.Uuid(), nullable=True),
        sa.Column("authorization_source", sa.String(length=30), nullable=False),
        sa.Column("reason_code", sa.String(length=50), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("priority", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("idempotency_key", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "authorization_source = CASE WHEN approval_id IS NULL THEN 'explicit_request' ELSE 'confirmed_approval' END",
            name=op.f("ck_support_tickets_authority"),
        ),
        sa.CheckConstraint(
            "description ~ '^[^[:space:]](.*[^[:space:]])?$'",
            name=op.f("ck_support_tickets_labels"),
        ),
        sa.CheckConstraint(
            "priority IN ('urgent', 'high', 'medium', 'low')",
            name=op.f("ck_support_tickets_priority"),
        ),
        sa.CheckConstraint(
            "reason_code IN ('PR01', 'PR02', 'PR03', 'PR04', 'PR05', 'PR06', 'PR07', 'PR08', 'PR09', 'PR10', 'PR11', 'PR12', 'PR13')",
            name=op.f("ck_support_tickets_reason_code"),
        ),
        sa.CheckConstraint(
            "status IN ('open', 'in_progress', 'resolved', 'closed')",
            name=op.f("ck_support_tickets_status"),
        ),
        sa.CheckConstraint(
            "updated_at >= created_at AND (status = 'closed' OR (resolved_at IS NOT NULL) = (status = 'resolved')) AND (resolved_at IS NULL OR resolved_at BETWEEN created_at AND updated_at)",
            name=op.f("ck_support_tickets_resolution"),
        ),
        sa.CheckConstraint(
            "order_item_id IS NULL OR order_id IS NOT NULL",
            name=op.f("ck_support_tickets_item"),
        ),
        sa.ForeignKeyConstraint(
            ["approval_id", "idempotency_key", "customer_id"],
            [
                "action_approvals.approval_id",
                "action_approvals.operation_id",
                "action_approvals.customer_id",
            ],
            name="fk_tickets_approval",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["customer_id"],
            ["customers.customer_id"],
            name="fk_tickets_customer",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["order_id", "customer_id"],
            ["orders.order_id", "orders.customer_id"],
            name="fk_tickets_order",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["order_id", "order_item_id"],
            ["order_items.order_id", "order_items.order_item_id"],
            name="fk_tickets_item",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("ticket_id", name=op.f("pk_support_tickets")),
        sa.UniqueConstraint("approval_id", name="uq_tickets_approval"),
        sa.UniqueConstraint("idempotency_key", name="uq_tickets_key"),
    )
    op.create_index(
        "ix_tickets_history",
        "support_tickets",
        ["customer_id", sa.literal_column("created_at DESC")],
        unique=False,
    )


def downgrade() -> None:
    """Remove dependent tables first in the disposable database."""
    op.drop_index("ix_tickets_history", table_name="support_tickets")
    op.drop_table("support_tickets")
    op.drop_index("ix_replacements_item_status", table_name="replacements")
    op.drop_table("replacements")
    op.drop_index(
        "uq_refunds_cancellation",
        table_name="refunds",
        postgresql_where=sa.text("order_item_id IS NULL"),
    )
    op.drop_index("ix_refunds_order_status", table_name="refunds")
    op.drop_index("ix_refunds_item_status", table_name="refunds")
    op.drop_table("refunds")
    op.drop_table("order_items")
    op.drop_index("ix_orders_history", table_name="orders")
    op.drop_table("orders")
    op.drop_table("product_variants")
    op.drop_index("ix_approvals_customer_status", table_name="action_approvals")
    op.drop_table("action_approvals")
    op.drop_table("products")
    op.drop_table("customers")
