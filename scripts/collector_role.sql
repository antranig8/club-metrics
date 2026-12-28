-- Run with ON_ERROR_STOP as the table owner in a dedicated, migrated database.
-- A hosted collector uses this login, so the owner's password stays with whoever migrates.
-- It adds records and changes only the columns named here. Repeating the script replaces
-- earlier grants. Do that after a restore and whenever it changes, then set the password as
-- docs/private-app.md says. backend/app/db/roles.py checks the result before each run.
do $$ begin
    if not exists (select from pg_roles where rolname = 'clubmetrics_collector') then
        create role clubmetrics_collector login noinherit;
    end if;
end $$;
revoke all on all tables in schema public from clubmetrics_collector;
revoke all on all sequences in schema public from clubmetrics_collector;
grant usage on schema public to clubmetrics_collector;

grant select, insert on public.clubs, public.players, public.club_memberships,
    public.matches, public.match_revisions, public.club_matches, public.player_match_stats,
    public.rejected_matches, public.club_snapshots, public.player_stat_snapshots,
    public.match_classifications, public.ingestion_runs
    to clubmetrics_collector;
grant usage on public.clubs_id_seq, public.players_id_seq, public.club_memberships_id_seq,
    public.matches_id_seq, public.match_revisions_id_seq, public.club_matches_id_seq,
    public.player_match_stats_id_seq, public.rejected_matches_id_seq,
    public.club_snapshots_id_seq, public.player_stat_snapshots_id_seq,
    public.match_classifications_id_seq, public.ingestion_runs_id_seq
    to clubmetrics_collector;

-- EA renames clubs and players, and corrects matches. The replaced payload is kept as a revision.
grant update (name, verified_at) on public.clubs to clubmetrics_collector;
grant update (gamertag, gamertag_as_of) on public.players to clubmetrics_collector;
grant update (first_seen_at, last_seen_at, is_active) on public.club_memberships
    to clubmetrics_collector;
grant update (played_at, content_hash, raw) on public.matches to clubmetrics_collector;
grant update (opponent_ea_club_id, opponent_name, goals_for, goals_against, result,
    result_source, won_by_dnf, lost_by_dnf) on public.club_matches to clubmetrics_collector;
grant update (position, rating, goals, assists, shots, passes_attempted, passes_completed,
    tackles_attempted, tackles_completed, saves, goals_conceded, clean_sheet_defender,
    clean_sheet_goalkeeper, red_cards, seconds_played, man_of_the_match, raw)
    on public.player_match_stats to clubmetrics_collector;
-- Everything else is kept as first written, apart from when it was last confirmed or resolved.
grant update (resolved_at) on public.rejected_matches to clubmetrics_collector;
grant update (last_observed_at) on public.club_snapshots to clubmetrics_collector;
grant update (last_observed_at) on public.player_stat_snapshots to clubmetrics_collector;
grant update (club_id, finished_at, status, matches_synced, matches_inserted, matches_updated,
    matches_rejected, player_stats_inserted, snapshots_inserted, endpoint_results,
    suspected_gaps, error_summary, retry_at) on public.ingestion_runs to clubmetrics_collector;
