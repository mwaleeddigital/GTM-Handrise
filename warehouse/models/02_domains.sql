-- Each user's email domain, reduced to the registrable part, with free-mail flagged.
create or replace table int_user_domain as
with d as (
  select user_id, email_domain,
         case when len(string_split(email_domain, '.')) > 2 then array_to_string(list_slice(string_split(email_domain, '.'), -2, -1), '.')
              else email_domain end as registrable
  from stg_users
)
select user_id, email_domain, registrable,
       registrable in ('gmail.com', 'outlook.com', 'yahoo.com', 'icloud.com', 'proton.me', 'hotmail.com') as is_free_mail
from d;
