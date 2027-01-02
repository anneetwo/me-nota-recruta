-- Conferência manual das vagas editoriais em 01/01/2027, nas páginas das empresas.
-- Renova 60 vagas abertas e desativa 10 encerradas ou no fim do prazo.
-- Se as 60 vagas não forem encontradas, nada é alterado.
begin;
create temp table conferidas (external_id text primary key, prazo date) on commit drop;
insert into conferidas values
  ('clara-5205085007', null::date),
  ('clara-5248052007', null::date),
  ('lalamove-bb10cc0e', null::date),
  ('gupy-13029100', date '2027-03-31'),
  ('gupy-12972371', date '2027-01-31'),
  ('gupy-12438386', date '2027-01-31'),
  ('gupy-13031988', date '2027-01-31'),
  ('gupy-13072495', date '2027-01-29'),
  ('gupy-12989894', date '2027-02-02'),
  ('gupy-12879707', date '2027-01-11'),
  ('gupy-13058106', date '2027-01-11'),
  ('gupy-12970367', date '2027-01-30'),
  ('gupy-12993935', date '2027-01-31'),
  ('gupy-12953352', date '2027-03-31'),
  ('gupy-12916505', date '2027-03-31'),
  ('gupy-12965214', date '2027-03-31'),
  ('gupy-12545409', date '2027-02-01'),
  ('gupy-12999882', date '2027-02-05'),
  ('gupy-12840776', date '2027-01-04'),
  ('gupy-12860717', date '2027-01-08'),
  ('gupy-12931444', date '2027-01-22'),
  ('gupy-12981855', date '2027-01-18'),
  ('gupy-12915185', date '2027-01-17'),
  ('gupy-12857758', date '2027-02-08'),
  ('gupy-13023294', date '2027-02-09'),
  ('gupy-13072796', date '2027-02-21'),
  ('gupy-13022474', date '2027-02-09'),
  ('gupy-12966942', date '2027-01-11'),
  ('gupy-12984293', date '2027-02-01'),
  ('gupy-13059931', date '2027-02-19'),
  ('gupy-12732347', date '2027-01-31'),
  ('gupy-12726677', date '2027-02-15'),
  ('gupy-12996849', date '2027-02-05'),
  ('gupy-12850703', date '2027-01-05'),
  ('c6-4766700005', null::date),
  ('c6-4766681005', null::date),
  ('c6-4761418005', null::date),
  ('c6-4736581005', null::date),
  ('c6-4669327005', null::date),
  ('c6-4616927005', null::date),
  ('c6-4753069005', null::date),
  ('c6-4750699005', null::date),
  ('c6-4750369005', null::date),
  ('c6-4701692005', null::date),
  ('c6-4668282005', null::date),
  ('c6-4684488005', null::date),
  ('c6-4748850005', null::date),
  ('c6-4765037005', null::date),
  ('c6-4757009005', null::date),
  ('pan-6188631004', null::date),
  ('pan-6233936004', null::date),
  ('pan-6293252004', null::date),
  ('itau-13060165', date '2027-03-21'),
  ('itau-13029930', date '2027-03-14'),
  ('itau-13030868', date '2027-02-01'),
  ('nu-be62f215-903b-4769-882e-a920eb4bca77', null::date),
  ('nu-676b97cc-a614-45fc-93bc-3b6ee490032a', null::date),
  ('bv-5502371b', null::date),
  ('bradesco-95659', null::date),
  ('bradesco-96010', null::date);
do $$
declare total integer;
begin
  update public.jobs j set verificada_em = date '2027-01-01', prazo = c.prazo, active = true
    from conferidas c where j.source_id = 'editorial' and j.external_id = c.external_id;
  get diagnostics total = row_count;
  if total <> 60 then
    raise exception 'Esperadas 60 vagas, encontradas %. Nada foi alterado.', total;
  end if;
  update public.jobs set active = false
    where source_id = 'editorial' and external_id in ('bradesco-95726', 'bradesco-95729', 'bradesco-95738', 'bradesco-95740', 'c6-4758950005', 'gupy-12961085', 'gupy-13015083', 'itau-12784542', 'santander-1614394', 'santander-1638397');
end $$;
commit;
select count(*) filter (where active) as ativas, count(*) filter (where not active) as desativadas
from public.jobs where source_id = 'editorial';
