-- Conferência das vagas em 01/01/2027: renova 60 abertas e desativa 10.
-- Se as 60 não forem encontradas, nada é alterado.
do $$
declare total integer;
begin
  update public.jobs j
  set verificada_em = date '2027-01-01', prazo = c.prazo::date, active = true
  from (values
    ('clara-5205085007',null), ('clara-5248052007',null), ('lalamove-bb10cc0e',null),
    ('gupy-13029100','2027-03-31'), ('gupy-12972371','2027-01-31'), ('gupy-12438386','2027-01-31'),
    ('gupy-13031988','2027-01-31'), ('gupy-13072495','2027-01-29'), ('gupy-12989894','2027-02-02'),
    ('gupy-12879707','2027-01-11'), ('gupy-13058106','2027-01-11'), ('gupy-12970367','2027-01-30'),
    ('gupy-12993935','2027-01-31'), ('gupy-12953352','2027-03-31'), ('gupy-12916505','2027-03-31'),
    ('gupy-12965214','2027-03-31'), ('gupy-12545409','2027-02-01'), ('gupy-12999882','2027-02-05'),
    ('gupy-12840776','2027-01-04'), ('gupy-12860717','2027-01-08'), ('gupy-12931444','2027-01-22'),
    ('gupy-12981855','2027-01-18'), ('gupy-12915185','2027-01-17'), ('gupy-12857758','2027-02-08'),
    ('gupy-13023294','2027-02-09'), ('gupy-13072796','2027-02-21'), ('gupy-13022474','2027-02-09'),
    ('gupy-12966942','2027-01-11'), ('gupy-12984293','2027-02-01'), ('gupy-13059931','2027-02-19'),
    ('gupy-12732347','2027-01-31'), ('gupy-12726677','2027-02-15'), ('gupy-12996849','2027-02-05'),
    ('gupy-12850703','2027-01-05'), ('c6-4766700005',null), ('c6-4766681005',null),
    ('c6-4761418005',null), ('c6-4736581005',null), ('c6-4669327005',null),
    ('c6-4616927005',null), ('c6-4753069005',null), ('c6-4750699005',null),
    ('c6-4750369005',null), ('c6-4701692005',null), ('c6-4668282005',null),
    ('c6-4684488005',null), ('c6-4748850005',null), ('c6-4765037005',null),
    ('c6-4757009005',null), ('pan-6188631004',null), ('pan-6233936004',null),
    ('pan-6293252004',null), ('itau-13060165','2027-03-21'), ('itau-13029930','2027-03-14'),
    ('itau-13030868','2027-02-01'), ('nu-be62f215-903b-4769-882e-a920eb4bca77',null), ('nu-676b97cc-a614-45fc-93bc-3b6ee490032a',null),
    ('bv-5502371b',null), ('bradesco-95659',null), ('bradesco-96010',null)
  ) as c(external_id, prazo)
  where j.source_id = 'editorial' and j.external_id = c.external_id;
  get diagnostics total = row_count;
  if total <> 60 then
    raise exception 'Esperadas 60 vagas, encontradas %. Nada foi alterado.', total;
  end if;
  update public.jobs set active = false
  where source_id = 'editorial' and external_id in
    ('bradesco-95726', 'bradesco-95729', 'bradesco-95738', 'bradesco-95740', 'c6-4758950005', 'gupy-12961085', 'gupy-13015083', 'itau-12784542', 'santander-1614394', 'santander-1638397');
end $$;

select count(*) filter (where active) as ativas,
       count(*) filter (where not active) as desativadas
from public.jobs where source_id = 'editorial';
