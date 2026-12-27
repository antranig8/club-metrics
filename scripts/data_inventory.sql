-- Run against the collection database. Output uses local club keys only.
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

-- Count each tracked side once, including sides with no participants.
WITH sides AS (
    SELECT cm.club_id, m.api_match_type, cm.id, m.played_at, cm.goals_for,
           cm.won_by_dnf OR cm.lost_by_dnf AS dnf, cm.result,
           count(s.id) AS players, count(s.goals) AS known_goals, sum(s.goals) AS player_goals
    FROM club_matches cm
    JOIN matches m ON m.id = cm.match_id
    LEFT JOIN player_match_stats s ON s.club_match_id = cm.id
    GROUP BY cm.id, m.id
)
SELECT club_id, api_match_type, count(*) AS matches, sum(players) AS player_rows,
       min(played_at) AS earliest, max(played_at) AS latest,
       count(*) FILTER (WHERE dnf) AS dnfs,
       count(*) FILTER (WHERE result IS NULL) AS unknown_results,
       count(*) FILTER (WHERE players = 0) AS missing_rosters,
       count(*) FILTER (WHERE known_goals = players AND player_goals <> goals_for) AS goal_mismatches
FROM sides GROUP BY 1, 2 ORDER BY 1, 2;

SELECT cm.club_id, s.position, count(*) AS player_rows, count(DISTINCT s.player_id) AS players,
       count(*) FILTER (WHERE s.seconds_played IS NULL) AS unknown_duration,
       count(*) FILTER (WHERE s.seconds_played = 0) AS zero_seconds,
       count(*) FILTER (WHERE s.seconds_played = 0 AND
           (s.clean_sheet_defender OR s.clean_sheet_goalkeeper)) AS zero_second_clean_sheets,
       count(*) FILTER (WHERE s.goals_conceded <> cm.goals_against) AS conceded_mismatches,
       count(*) FILTER (WHERE s.passes_completed > s.passes_attempted OR
           s.tackles_completed > s.tackles_attempted) AS inconsistent_counts
FROM player_match_stats s JOIN club_matches cm ON cm.id = s.club_match_id
GROUP BY 1, 2 ORDER BY 1, 2;

-- Field presence and SQL nulls are different. Retained values can come from prior revisions.
WITH fields AS (
    SELECT cm.club_id, f.key, f.value
    FROM player_match_stats s JOIN club_matches cm ON cm.id = s.club_match_id
    CROSS JOIN LATERAL jsonb_each(to_jsonb(s) - ARRAY['id','player_id','club_match_id','raw']) f
)
SELECT club_id, key AS normalized_field, count(*) AS rows,
       count(*) FILTER (WHERE value = 'null'::jsonb) AS missing
FROM fields GROUP BY 1, 2 ORDER BY 1, 2;

SELECT cm.club_id, k.key AS raw_player_field, count(*) AS present
FROM player_match_stats s JOIN club_matches cm ON cm.id = s.club_match_id
CROSS JOIN LATERAL jsonb_object_keys(s.raw) k(key)
GROUP BY 1, 2 ORDER BY 1, 2;

COMMIT;
