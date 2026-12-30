"""only the table owner may record or change manual evidence

Revision ID: 0004
Revises: 0003

Observations made in the game share club_snapshots with EA's answers. A scheduled collector must
add those answers, and must not be able to add, change or relabel an observation. A trigger is
used because row security would stop pg_dump for every login but the owner's.
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        create function protect_manual_evidence() returns trigger
        language plpgsql set search_path = pg_catalog, pg_temp as $$
        begin
            if (new.source_endpoint like 'manual:%'
                or (tg_op = 'UPDATE' and old.source_endpoint like 'manual:%'))
                and not pg_has_role(
                    current_user, (select relowner from pg_class where oid = tg_relid), 'MEMBER')
            then
                raise exception 'manual evidence belongs to the database owner'
                    using errcode = 'insufficient_privilege';
            end if;
            return new;
        end
        $$
    """)
    op.execute("""
        create trigger protect_manual_evidence before insert or update on club_snapshots
        for each row execute function protect_manual_evidence()
    """)


def downgrade() -> None:
    op.execute("drop trigger protect_manual_evidence on club_snapshots")
    op.execute("drop function protect_manual_evidence()")
