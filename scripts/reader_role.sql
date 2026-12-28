-- The application's own role. It can read the archive and change nothing.
-- Run once per database as the owner of the tables, then set a password with \password.
create role clubmetrics_reader login noinherit;
grant usage on schema public to clubmetrics_reader;
grant select on all tables in schema public to clubmetrics_reader;
-- Tables that later migrations add, as long as this same owner runs them.
alter default privileges in schema public grant select on tables to clubmetrics_reader;
