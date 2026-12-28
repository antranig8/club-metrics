-- Run once with ON_ERROR_STOP as the table owner in a dedicated, migrated database.
-- Locally use \password clubmetrics_reader. For Neon, follow docs/private-app.md before committing.
create role clubmetrics_reader login noinherit;
grant usage on schema public to clubmetrics_reader;
grant select on public.clubs, public.players, public.club_memberships, public.matches,
    public.match_revisions, public.club_matches, public.player_match_stats,
    public.rejected_matches, public.club_snapshots, public.player_stat_snapshots,
    public.match_classifications, public.ingestion_runs to clubmetrics_reader;
