-- 94 · Carteira de Clientes 2.0 · Todo pneu dos clientes também é MODELO (TI, 23/12/2026)
-- Pode rodar duas vezes (idempotente). Rodar ANTES de publicar a página nova.
--
-- 1) Os pneus que já estão nos clientes entram em "Modelos cadastrados" (não tira nada dos clientes).
-- 2) Daqui para frente, o pneu importado COM código do cliente também vira modelo.
-- 3) A janela do vendedor passa a mostrar só os modelos como opção: o ✕ do modelo (admin) tira a opção de todos,
--    mas os clientes que já têm o pneu continuam com ele.

insert into public.carteira_truck_pneus_modelos (medida, por_nome)
select distinct p.medida, 'pneus dos clientes (SQL 94)'
from public.carteira_truck_pneus p
where length(p.medida) between 3 and 30
on conflict (medida) do nothing;

create or replace function public.carteira_truck_pneus_importar(p_linhas jsonb)
returns integer language plpgsql security definer set search_path = public as $$
declare n integer; quem text;
begin
  if not public.eh_admin() then raise exception 'só o admin importa a planilha'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  create temp table if not exists _imp94 (cod bigint, med text) on commit drop;
  truncate _imp94;
  insert into _imp94
  select distinct x.cod, x.med
  from (select (l->>'cod')::bigint cod, public.truck_norm_medida(l->>'medida') med
        from jsonb_array_elements(coalesce(p_linhas, '[]'::jsonb)) l where coalesce(l->>'cod', '') ~ '^\d+$') x
  join public.carteira_truck c on c.cod_cliente = x.cod
  where length(x.med) between 3 and 30;
  insert into public.carteira_truck_pneus (cod_cliente, medida, fonte, por, por_nome)
  select cod, med, 'planilha', auth.uid(), quem from _imp94
  on conflict (cod_cliente, medida) do nothing;
  get diagnostics n = row_count;
  -- o pneu importado no cliente também vira modelo (opção para todos os clientes)
  insert into public.carteira_truck_pneus_modelos (medida, por, por_nome)
  select distinct med, auth.uid(), quem from _imp94
  on conflict (medida) do nothing;
  return n;
end $$;
revoke execute on function public.carteira_truck_pneus_importar(jsonb) from public, anon;
grant execute on function public.carteira_truck_pneus_importar(jsonb) to authenticated;

-- Conferir: modelos = quantidade de pneus diferentes nos clientes (ou mais)
select (select count(*) from public.carteira_truck_pneus_modelos) as modelos,
       (select count(distinct medida) from public.carteira_truck_pneus) as pneus_diferentes_nos_clientes;
