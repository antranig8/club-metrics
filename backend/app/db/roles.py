"""What the scheduled collector's database login may do. scripts/collector_role.sql grants it."""

from sqlalchemy import Engine, bindparam, text
from sqlalchemy.dialects.postgresql import JSONB

# The columns it may change in each table it may add to. The rest are kept as first written.
COLLECTOR_CHANGES = {
    "clubs": {"name", "verified_at"},
    "players": {"gamertag", "gamertag_as_of"},
    "club_memberships": {"first_seen_at", "last_seen_at", "is_active"},
    "matches": {"played_at", "content_hash", "raw"},
    "match_revisions": set(),
    "club_matches": {
        *("opponent_ea_club_id", "opponent_name", "goals_for", "goals_against"),
        *("result", "result_source", "won_by_dnf", "lost_by_dnf"),
    },
    "player_match_stats": {
        *("position", "rating", "goals", "assists", "shots", "saves", "goals_conceded"),
        *("passes_attempted", "passes_completed", "tackles_attempted", "tackles_completed"),
        *("clean_sheet_defender", "clean_sheet_goalkeeper", "red_cards", "seconds_played"),
        *("man_of_the_match", "raw"),
    },
    "rejected_matches": {"resolved_at"},
    "club_snapshots": {"last_observed_at"},
    "player_stat_snapshots": {"last_observed_at"},
    "match_classifications": set(),
    "ingestion_runs": {
        *("club_id", "finished_at", "status", "matches_synced", "matches_inserted"),
        *("matches_updated", "matches_rejected", "player_stats_inserted", "snapshots_inserted"),
        *("endpoint_results", "suspected_gaps", "error_summary", "retry_at"),
    },
}


def require_collector(engine: Engine) -> None:
    """Refuse a login that could rewrite history, or that lacks what collection needs."""
    with engine.connect() as connection:
        forbidden = "DELETE, TRUNCATE, TRIGGER"
        # Earlier servers reject MAINTAIN even in a privilege inquiry.
        if connection.dialect.server_version_info >= (17,):
            forbidden += ", MAINTAIN"
        unsafe = connection.scalar(
            text("""
                select rolsuper or rolcreaterole or rolcreatedb or rolreplication or rolbypassrls
                    or current_user <> session_user
                    or current_schema() is distinct from 'public'
                    or has_database_privilege(current_database(), 'CREATE')
                    or has_schema_privilege('public', 'CREATE')
                    or exists (select from pg_auth_members where member = r.oid)
                    or not exists (
                        select from pg_trigger
                        where tgrelid = to_regclass('public.club_snapshots')
                        and tgname = 'protect_manual_evidence' and tgenabled in ('O', 'A')
                    )
                    or exists (
                        select from jsonb_object_keys(:changes) t
                        where not has_table_privilege(t, 'SELECT')
                        or not has_table_privilege(t, 'INSERT')
                        or not has_sequence_privilege(t || '_id_seq', 'USAGE')
                    )
                    or exists (
                        select from pg_class c where c.relnamespace = 'public'::regnamespace
                        and c.relkind in ('r', 'p', 'v', 'm', 'f')
                        and (c.relowner = r.oid
                             or has_table_privilege(c.oid, :forbidden)
                             or has_any_column_privilege(c.oid, 'REFERENCES')
                             or has_any_column_privilege(
                                 c.oid, 'SELECT WITH GRANT OPTION, INSERT WITH GRANT OPTION, '
                                        'UPDATE WITH GRANT OPTION')
                             or (not :changes ? c.relname
                                 and has_any_column_privilege(c.oid, 'SELECT, INSERT, UPDATE')))
                    )
                    or exists (
                        select from pg_attribute a join pg_class c on c.oid = a.attrelid
                        where c.relnamespace = 'public'::regnamespace and :changes ? c.relname
                        and a.attnum > 0 and not a.attisdropped
                        and has_column_privilege(c.oid, a.attnum, 'UPDATE')
                            <> (:changes -> c.relname ? a.attname)
                    )
                    or exists (
                        select from pg_class c where c.relnamespace = 'public'::regnamespace
                        and c.relkind = 'S'
                        and (c.relowner = r.oid or has_sequence_privilege(c.oid, 'UPDATE'))
                    )
                from pg_roles r where rolname = current_user
            """).bindparams(bindparam("changes", type_=JSONB)),
            {
                "changes": {table: sorted(names) for table, names in COLLECTOR_CHANGES.items()},
                "forbidden": forbidden,
            },
        )
    if unsafe is not False:
        raise PermissionError(
            "scheduled collection needs its own login with exactly the grants in "
            "scripts/collector_role.sql, in a database migrated to the current version"
        )
