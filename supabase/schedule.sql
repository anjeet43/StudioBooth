-- Run after deploying the function. Create the two Vault entries in your
-- Supabase project first, named booth_project_url and booth_service_role_key.
create extension if not exists pg_cron;
create extension if not exists pg_net;
select cron.schedule(
  'booth-expire-downloads',
  '* * * * *',
  $$
  select net.http_post(
    url := (select decrypted_secret from vault.decrypted_secrets where name = 'booth_project_url')
      || '/functions/v1/booth-expire-downloads',
    headers := jsonb_build_object(
      'Content-Type', 'application/json',
      'Authorization', 'Bearer ' || (select decrypted_secret from vault.decrypted_secrets
                                     where name = 'booth_service_role_key')
    ),
    body := '{}'::jsonb
  );
  $$
);
