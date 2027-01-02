-- Samo za NOV, izdvojen testni projekat. Postojeća tabela namerno zaustavlja skriptu.
begin;
create table public.user_data (
  user_id uuid primary key references auth.users(id) on delete cascade,
  data jsonb not null check (
    jsonb_typeof(data) = 'object'
    and data ? 'format' and data->>'format' = 'mojesmene-cloud-1'
    and data ? 'values' and jsonb_typeof(data->'values') = 'object'
    and data->'values' <> '{}'::jsonb
    and octet_length(data::text) <= 8000000
  ),
  revision bigint not null default 1 check (revision > 0),
  updated_at timestamptz not null default clock_timestamp()
);
alter table public.user_data enable row level security;
alter table public.user_data force row level security;
revoke all on public.user_data from public, anon, authenticated;
grant select, insert(user_id,data), update(data) on public.user_data to authenticated;

create policy read_own on public.user_data for select to authenticated
  using ((select auth.uid()) = user_id);
create policy insert_own on public.user_data for insert to authenticated
  with check ((select auth.uid()) = user_id);
create policy update_own on public.user_data for update to authenticated
  using ((select auth.uid()) = user_id)
  with check ((select auth.uid()) = user_id);

-- Klijent šalje PATCH uz user_id i očekivanu revision. PostgreSQL ponovo proverava
-- uslov posle čekanja na zaključani red. Nula vraćenih redova traži novo čitanje.
create function public.ms095_version() returns trigger
language plpgsql security invoker set search_path = '' as $$
begin
  if new.user_id is distinct from old.user_id then
    raise exception 'Promena vlasnika nije dozvoljena';
  end if;
  new.revision := old.revision + 1;
  new.updated_at := clock_timestamp();
  return new;
end;
$$;
revoke all on function public.ms095_version() from public, anon, authenticated;
create trigger ms095_before_update before update on public.user_data
  for each row execute function public.ms095_version();
commit;
