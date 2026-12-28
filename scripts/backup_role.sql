-- Run with ON_ERROR_STOP as the table owner in a dedicated, migrated database.
-- A backup host uses this login. It reads every table and sequence, including the version table
-- and what the application's reader may not see, and writes nothing. Repeat it after a migration
-- adds a table or a restore, then set the password as docs/private-app.md says.
do $$ begin
    if not exists (select from pg_roles where rolname = 'clubmetrics_backup') then
        create role clubmetrics_backup login noinherit;
    end if;
end $$;
alter role clubmetrics_backup set default_transaction_read_only = on;
revoke all on all tables in schema public from clubmetrics_backup;
revoke all on all sequences in schema public from clubmetrics_backup;
grant usage on schema public to clubmetrics_backup;
grant select on all tables in schema public to clubmetrics_backup;
grant select on all sequences in schema public to clubmetrics_backup;
