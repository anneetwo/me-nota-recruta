-- Colunas consultadas por portal.py e scripts/sync_jobs.py que faltavam em 001_portal.sql.
-- Não altera colunas que já existam; pode ser executado novamente.
begin;
alter table public.jobs
  add column if not exists tambem_linkedin text not null default '';
alter table public.job_sources
  add column if not exists source_kind text not null default 'greenhouse';
commit;
