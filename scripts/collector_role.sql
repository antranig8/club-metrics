-- Run once with ON_ERROR_STOP as the table owner in a dedicated, migrated database.
-- A hosted collector uses this login, so the owner's password stays with whoever migrates.
-- It adds and corrects records. It cannot delete them or change the tables. Repeat the grants
-- after a migration adds a table or a restore, and set the password as docs/private-app.md says.
create role clubmetrics_collector login noinherit;
grant usage on schema public to clubmetrics_collector;
grant select, insert, update on public.clubs, public.players, public.club_memberships,
    public.matches, public.match_revisions, public.club_matches, public.player_match_stats,
    public.rejected_matches, public.club_snapshots, public.player_stat_snapshots,
    public.opponent_snapshots, public.match_classifications, public.ingestion_runs
    to clubmetrics_collector;
grant usage on all sequences in schema public to clubmetrics_collector;
