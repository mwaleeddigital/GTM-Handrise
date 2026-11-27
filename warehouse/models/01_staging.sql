-- Staging: the raw exports, typed and lightly cleaned. One model per source.
create or replace table stg_users as
select user_id, lower(trim(email_domain)) as email_domain, signup_day
from read_json_auto('{raw}/users.json');

create or replace table stg_workspaces as
select workspace_id, owner as owner_user_id, plan, created_day, name
from read_json_auto('{raw}/workspaces.json');

create or replace table stg_memberships as
select workspace_id, user_id, joined_day from read_json_auto('{raw}/memberships.json');

create or replace table stg_events as
select cast(ts as timestamp) as ts,
       date_diff('day', date '{start}', cast(ts as date)) + 1 as day,
       user_id, workspace_id, event,
       coalesce(try_cast(json_extract_string(props, '$.n') as integer), 1) as n,
       json_extract_string(props, '$.variant') as variant,
       json_extract_string(props, '$.source') as source
from read_json('{raw}/events.jsonl.gz', format = 'newline_delimited',
               columns = {ts: 'varchar', user_id: 'varchar', workspace_id: 'varchar', event: 'varchar', props: 'json'});

create or replace table stg_firmographics as select * from read_json_auto('{raw}/firmographics.json');
create or replace table stg_crm_outcomes as select * from read_json_auto('{raw}/crm_outcomes.json');
create or replace table stg_assignments as select * from read_json_auto('{raw}/assignments.json');
