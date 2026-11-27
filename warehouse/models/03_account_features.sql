-- One row per account: what its people did in the observation window (days 1-60).
-- user_account comes from resolve.py (entity resolution), the rest is plain SQL.
create or replace table fct_account_features as
with ev as (
  select a.account_id, e.*
  from stg_events e join user_account a using (user_id)
  where e.day <= {cutoff}
),
users as (
  select a.account_id, count(*) as users,
         count(*) filter (where not d.is_free_mail) as work_email_users,
         min(u.signup_day) as first_signup_day
  from user_account a join stg_users u using (user_id) join int_user_domain d using (user_id)
  where u.signup_day <= {cutoff}
  group by 1
)
select u.account_id, u.users, u.work_email_users, {cutoff} - u.first_signup_day as account_age_days,
  count(distinct ev.user_id) filter (where ev.day > {cutoff} - 7) as active_users_7d,
  count(distinct ev.user_id) filter (where ev.day > {cutoff} - 28) as active_users_28d,
  count(distinct ev.workspace_id) as workspaces,
  coalesce(sum(ev.n) filter (where ev.event = 'queries_run'), 0) as queries,
  coalesce(sum(ev.n) filter (where ev.event = 'queries_run' and ev.day > {cutoff} - 14), 0) as queries_last_14d,
  coalesce(sum(ev.n) filter (where ev.event = 'queries_run' and ev.day between {cutoff} - 27 and {cutoff} - 14), 0) as queries_prior_14d,
  count(*) filter (where ev.event = 'computer_task_run') as computer_tasks,
  count(*) filter (where ev.event = 'file_uploaded') as files,
  count(*) filter (where ev.event = 'shared_thread') as shares,
  count(*) filter (where ev.event = 'invite_sent') as invites,
  count(*) filter (where ev.event = 'hit_query_limit') as limit_hits,
  count(*) filter (where ev.event = 'viewed_pricing') as pricing_views,
  count(*) filter (where ev.event in ('viewed_sso_settings', 'viewed_admin_console', 'viewed_security_page')) as enterprise_page_views,
  count(*) filter (where ev.event = 'api_key_created') as api_keys,
  count(*) filter (where ev.event = 'upgraded') as upgrades,
  max(ev.day) filter (where ev.event in ('viewed_sso_settings', 'viewed_admin_console', 'viewed_security_page', 'viewed_pricing')) as last_intent_day
from users u left join ev using (account_id)
group by all;
