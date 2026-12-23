"""Phase 6 AI analysis persistence, duplicate links, and human review feedback.

Revision ID: 0006_phase6
Revises: 0005_phase5
Create Date: 2026-12-17 17:45:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_phase6"
down_revision: str | Sequence[str] | None = "0005_phase5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_PRIORITY_ENUM = sa.Enum(
    "low",
    "medium",
    "high",
    "critical",
    name="complaintpriority",
    native_enum=False,
    length=24,
)


def upgrade() -> None:
    op.create_table(
        "complaint_ai_analyses",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("complaint_id", sa.Integer(), nullable=False),
        sa.Column("predicted_category", sa.String(length=64), nullable=True),
        sa.Column("category_confidence", sa.Float(), nullable=True),
        sa.Column("alternative_categories", sa.JSON(), nullable=True),
        sa.Column("recommended_priority", _PRIORITY_ENUM, nullable=True),
        sa.Column("priority_confidence", sa.Float(), nullable=True),
        sa.Column("recommended_department_id", sa.Integer(), nullable=True),
        sa.Column("recommended_department_name", sa.String(length=120), nullable=True),
        sa.Column("extractive_summary", sa.Text(), nullable=True),
        sa.Column("explanation_json", sa.JSON(), nullable=True),
        sa.Column("safety_flags_json", sa.JSON(), nullable=True),
        sa.Column("duplicate_candidates_json", sa.JSON(), nullable=True),
        sa.Column("is_low_confidence", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("model_version", sa.String(length=80), nullable=True),
        sa.Column(
            "duplicate_engine",
            sa.String(length=40),
            server_default="tfidf_fallback",
            nullable=False,
        ),
        sa.Column(
            "analysis_status",
            sa.String(length=32),
            server_default="completed",
            nullable=False,
        ),
        sa.Column("error_message", sa.String(length=300), nullable=True),
        sa.Column("inference_latency_ms", sa.Float(), nullable=True),
        sa.Column("human_reviewed", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("human_decision", sa.String(length=32), nullable=True),
        sa.Column("reviewed_by_management_id", sa.Integer(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("analyzed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["complaint_id"],
            ["complaints.id"],
            name=op.f("fk_complaint_ai_analyses_complaint_id_complaints"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["recommended_department_id"],
            ["departments.id"],
            name=op.f("fk_complaint_ai_analyses_recommended_department_id_departments"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by_management_id"],
            ["management_users.id"],
            name=op.f("fk_complaint_ai_analyses_reviewed_by_management_id_management_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_complaint_ai_analyses")),
    )
    op.create_index(
        op.f("ix_complaint_ai_analyses_complaint_id"),
        "complaint_ai_analyses",
        ["complaint_id"],
        unique=True,
    )
    op.create_index(
        op.f("ix_complaint_ai_analyses_analysis_status"),
        "complaint_ai_analyses",
        ["analysis_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_complaint_ai_analyses_human_reviewed"),
        "complaint_ai_analyses",
        ["human_reviewed"],
        unique=False,
    )
    op.create_index(
        op.f("ix_complaint_ai_analyses_is_low_confidence"),
        "complaint_ai_analyses",
        ["is_low_confidence"],
        unique=False,
    )

    op.create_table(
        "complaint_duplicate_links",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("primary_complaint_id", sa.Integer(), nullable=False),
        sa.Column("related_complaint_id", sa.Integer(), nullable=False),
        sa.Column("similarity_score", sa.Float(), nullable=False),
        sa.Column(
            "relationship_status",
            sa.String(length=24),
            server_default="suggested",
            nullable=False,
        ),
        sa.Column("decision_notes", sa.String(length=300), nullable=True),
        sa.Column("confirmed_by_management_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["confirmed_by_management_id"],
            ["management_users.id"],
            name=op.f("fk_complaint_duplicate_links_confirmed_by_management_id_management_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["primary_complaint_id"],
            ["complaints.id"],
            name=op.f("fk_complaint_duplicate_links_primary_complaint_id_complaints"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["related_complaint_id"],
            ["complaints.id"],
            name=op.f("fk_complaint_duplicate_links_related_complaint_id_complaints"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_complaint_duplicate_links")),
        sa.UniqueConstraint(
            "primary_complaint_id",
            "related_complaint_id",
            name="uq_complaint_duplicate_links_pair",
        ),
    )
    op.create_index(
        op.f("ix_complaint_duplicate_links_primary_complaint_id"),
        "complaint_duplicate_links",
        ["primary_complaint_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_complaint_duplicate_links_related_complaint_id"),
        "complaint_duplicate_links",
        ["related_complaint_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_complaint_duplicate_links_relationship_status"),
        "complaint_duplicate_links",
        ["relationship_status"],
        unique=False,
    )

    op.create_table(
        "ai_review_feedback",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("complaint_id", sa.Integer(), nullable=False),
        sa.Column("ai_analysis_id", sa.Integer(), nullable=True),
        sa.Column("predicted_category", sa.String(length=64), nullable=True),
        sa.Column("predicted_priority", sa.String(length=24), nullable=True),
        sa.Column("recommended_department", sa.String(length=120), nullable=True),
        sa.Column("final_category", sa.String(length=64), nullable=True),
        sa.Column("final_priority", sa.String(length=24), nullable=True),
        sa.Column("final_department", sa.String(length=120), nullable=True),
        sa.Column("accepted_category", sa.Boolean(), nullable=False),
        sa.Column("accepted_priority", sa.Boolean(), nullable=False),
        sa.Column("accepted_department", sa.Boolean(), nullable=False),
        sa.Column("correction_reason", sa.String(length=500), nullable=True),
        sa.Column("model_version", sa.String(length=80), nullable=True),
        sa.Column("reviewed_by_management_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["ai_analysis_id"],
            ["complaint_ai_analyses.id"],
            name=op.f("fk_ai_review_feedback_ai_analysis_id_complaint_ai_analyses"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["complaint_id"],
            ["complaints.id"],
            name=op.f("fk_ai_review_feedback_complaint_id_complaints"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by_management_id"],
            ["management_users.id"],
            name=op.f("fk_ai_review_feedback_reviewed_by_management_id_management_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_review_feedback")),
    )
    op.create_index(
        op.f("ix_ai_review_feedback_complaint_id"),
        "ai_review_feedback",
        ["complaint_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_ai_review_feedback_complaint_id"), table_name="ai_review_feedback")
    op.drop_table("ai_review_feedback")

    op.drop_index(
        op.f("ix_complaint_duplicate_links_relationship_status"),
        table_name="complaint_duplicate_links",
    )
    op.drop_index(
        op.f("ix_complaint_duplicate_links_related_complaint_id"),
        table_name="complaint_duplicate_links",
    )
    op.drop_index(
        op.f("ix_complaint_duplicate_links_primary_complaint_id"),
        table_name="complaint_duplicate_links",
    )
    op.drop_table("complaint_duplicate_links")

    op.drop_index(
        op.f("ix_complaint_ai_analyses_is_low_confidence"),
        table_name="complaint_ai_analyses",
    )
    op.drop_index(
        op.f("ix_complaint_ai_analyses_human_reviewed"),
        table_name="complaint_ai_analyses",
    )
    op.drop_index(
        op.f("ix_complaint_ai_analyses_analysis_status"),
        table_name="complaint_ai_analyses",
    )
    op.drop_index(
        op.f("ix_complaint_ai_analyses_complaint_id"),
        table_name="complaint_ai_analyses",
    )
    op.drop_table("complaint_ai_analyses")
