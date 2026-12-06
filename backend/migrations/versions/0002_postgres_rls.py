"""PostgreSQL only: enable Row Level Security (deny-by-default) on all app tables.

Why: hosts such as Supabase expose the `public` schema through an HTTP Data API
using the `anon` / `authenticated` roles. With RLS enabled and *no* policies, those
roles can read/write nothing. This app never uses that API: only the FastAPI backend
connects, as the table-owning role, which bypasses RLS. Per-user access control is
enforced (and tested) in the API layer.

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TABLES = ("users", "auth_tokens", "analyses")


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
    op.execute(
        """
        DO $$
        BEGIN
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
            REVOKE ALL ON users, auth_tokens, analyses FROM anon;
          END IF;
          IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
            REVOKE ALL ON users, auth_tokens, analyses FROM authenticated;
          END IF;
        END $$;
        """
    )


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return
    for table in TABLES:
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")
