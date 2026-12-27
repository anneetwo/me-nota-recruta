-- Execute uma vez no projeto Supabase dedicado à Me Nota, Recruta.
-- Nenhuma permissão de escrita para visitantes ou usuários autenticados.
begin;
create table if not exists public.job_sources (
  id text primary key,
  company text not null,
  board_token text not null,
  sector text not null,
  authorization_reference text not null check (length(trim(authorization_reference)) >= 10),
  enabled boolean not null default false,
  premium_allowed boolean not null default false
);
create table if not exists public.jobs (
  id uuid primary key default gen_random_uuid(),
  source_id text not null references public.job_sources(id),
  external_id text not null,
  cargo text not null,
  empresa text not null,
  cidade text not null,
  setor text not null,
  modalidade text not null default 'Não informado',
  contrato text not null default 'Não informado',
  pcd text not null default 'Não informado',
  fonte text not null,
  premium boolean not null default false,
  active boolean not null default true,
  verificada_em date not null default current_date,
  prazo date,
  unique(source_id, external_id)
);
create table if not exists public.job_links (
  job_id uuid primary key references public.jobs(id) on delete cascade,
  url text not null check (url ~ '^https://')
);
create table if not exists public.payment_orders (
  order_id uuid primary key,
  email text not null check (email = lower(trim(email))),
  state text not null check (state in ('paid','revoked')),
  provider_updated_at timestamptz not null,
  recorded_at timestamptz not null default now()
);
create index if not exists orders_email_state on public.payment_orders(email,state);
create index if not exists jobs_visible on public.jobs(active,verificada_em,prazo);
alter table public.job_sources enable row level security;
alter table public.jobs enable row level security;
alter table public.job_links enable row level security;
alter table public.payment_orders enable row level security;
revoke all on public.job_sources, public.jobs, public.job_links, public.payment_orders from anon, authenticated;
grant select on public.jobs, public.job_links to anon, authenticated;
grant all on public.job_sources, public.jobs, public.job_links, public.payment_orders to service_role;

-- Access is tied to an existing, confirmed email belonging to the authenticated user.
create or replace function public.has_premium_access()
returns boolean language sql stable security definer set search_path = ''
as $$
  select exists (
    select 1 from auth.users u join public.payment_orders p
      on p.email = lower(trim(u.email))
    where u.id = auth.uid() and u.email_confirmed_at is not null and p.state = 'paid'
  );
$$;
revoke all on function public.has_premium_access() from public;
grant execute on function public.has_premium_access() to anon, authenticated;

create or replace function public.source_is_visible(p_source text, p_premium boolean)
returns boolean language sql stable security definer set search_path = ''
as $$
  select exists(select 1 from public.job_sources s where s.id=p_source
    and s.enabled and (not p_premium or s.premium_allowed));
$$;
revoke all on function public.source_is_visible(text,boolean) from public;
grant execute on function public.source_is_visible(text,boolean) to anon, authenticated;

drop policy if exists read_current_jobs on public.jobs;
create policy read_current_jobs on public.jobs for select to anon, authenticated
using(active and verificada_em >= (now() at time zone 'America/Sao_Paulo')::date - 7
  and (prazo is null or prazo >= (now() at time zone 'America/Sao_Paulo')::date)
  and public.source_is_visible(source_id,premium));

drop policy if exists read_authorized_links on public.job_links;
create policy read_authorized_links on public.job_links for select to anon, authenticated
using(exists (select 1 from public.jobs j where j.id=job_links.job_id
    and (not j.premium or public.has_premium_access())));

-- Webhook verified against the Kiwify sales API. Idempotent and terminal revocation.
create or replace function public.record_verified_payment(p_order uuid, p_email text,
  p_state text, p_updated timestamptz)
returns void language plpgsql security definer set search_path = ''
as $$
begin
  insert into public.payment_orders(order_id,email,state,provider_updated_at)
  values(p_order,lower(trim(p_email)),p_state,p_updated)
  on conflict(order_id) do update set
    state=case when public.payment_orders.state='revoked' or excluded.state='revoked'
           then 'revoked' else 'paid' end,
    provider_updated_at=greatest(public.payment_orders.provider_updated_at,excluded.provider_updated_at)
  where public.payment_orders.email=excluded.email;
end;
$$;
revoke all on function public.record_verified_payment(uuid,text,text,timestamptz) from public, anon, authenticated;
grant execute on function public.record_verified_payment(uuid,text,text,timestamptz) to service_role;

-- Replace an entire authorized source snapshot only after successful parsing.
-- The public-facing source flag determines which links can be paid.
create or replace function public.sync_job_source(p_source text, p_rows jsonb)
returns integer language plpgsql security definer set search_path = ''
as $$
declare
  source public.job_sources%rowtype;
  item jsonb;
  jid uuid;
  day date := (now() at time zone 'America/Sao_Paulo')::date;
begin
  select * into source from public.job_sources where id=p_source and enabled for update;
  if not found then raise exception 'Source not approved'; end if;
  if jsonb_typeof(p_rows) <> 'array' or jsonb_array_length(p_rows)>20000 then
    raise exception 'Invalid snapshot'; end if;
  update public.jobs set active=false where source_id=p_source;
  for item in select value from jsonb_array_elements(p_rows) loop
    if not (item->>'url' ~ '^https://') or coalesce(trim(item->>'external_id'),'')=''
      or coalesce(trim(item->>'cargo'),'')='' then raise exception 'Invalid job'; end if;
    insert into public.jobs(source_id,external_id,cargo,empresa,cidade,setor,modalidade,contrato,pcd,fonte,premium,active,verificada_em,prazo)
    values(p_source,item->>'external_id',item->>'cargo',source.company,item->>'cidade',source.sector,
      coalesce(item->>'modalidade','Não informado'),coalesce(item->>'contrato','Não informado'),
      coalesce(item->>'pcd','Não informado'), 'Carreiras '||source.company,source.premium_allowed,true,day,null)
    on conflict(source_id,external_id) do update set cargo=excluded.cargo,empresa=excluded.empresa,
      cidade=excluded.cidade,setor=excluded.setor,modalidade=excluded.modalidade,contrato=excluded.contrato,
      pcd=excluded.pcd,fonte=excluded.fonte,premium=excluded.premium,active=true,verificada_em=day,prazo=null
    returning id into jid;
    insert into public.job_links(job_id,url) values(jid,item->>'url')
      on conflict(job_id) do update set url=excluded.url;
  end loop;
  return jsonb_array_length(p_rows);
end;
$$;
revoke all on function public.sync_job_source(text,jsonb) from public, anon, authenticated;
grant execute on function public.sync_job_source(text,jsonb) to service_role;
commit;
