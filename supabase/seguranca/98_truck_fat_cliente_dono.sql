-- 98 · Carteira de Clientes 2.0 · "💰 Faturamento do cliente" só com as vendas do DONO da carteira (TI, 23/12/2026)
-- Pode rodar duas vezes (idempotente). Rodar ANTES de publicar.
--
-- Exemplo do TI: um cliente da carteira de um vendedor comprou em 11/2026 com outros vendedores: essas vendas NÃO aparecem nas
-- colunas 10/2026 · 11/2026 · 12/2026 do cliente; só as que o vendedor dono da carteira fez.
-- 1) carteira_truck_compras ganha o vendedor da nota (o robô preenche e relê os 3 meses das colunas na 1ª rodada depois de publicar).
-- 2) carteira_truck_resumo (colunas do faturamento do cliente) soma só as notas do vendedor dono da carteira.
--    Positivados, Cont. e última compra continuam com as compras de qualquer vendedor (regra do TI).

alter table public.carteira_truck_compras add column if not exists vendedor_cod text;

create or replace function public.carteira_truck_resumo(p_hoje date)
returns table (cod_cliente bigint, fat_m0 numeric, fat_m1 numeric, fat_m2 numeric, orc30_valor numeric, orc30_qtd bigint)
language sql stable set search_path = public as $$
  with m as (select date_trunc('month', p_hoje)::date m0),
  f as (
    select co.cod_cliente,
           sum(co.valor) filter (where co.dia >= m.m0) f0,
           sum(co.valor) filter (where co.dia >= (m.m0 - interval '1 month')::date and co.dia < m.m0) f1,
           sum(co.valor) filter (where co.dia >= (m.m0 - interval '2 month')::date and co.dia < (m.m0 - interval '1 month')::date) f2
    from public.carteira_truck_compras co
    join public.carteira_truck c on c.cod_cliente = co.cod_cliente and co.vendedor_cod = c.vendedor_cod   -- SQL 98: só o dono da carteira
    cross join m
    where co.dia >= (m.m0 - interval '2 month')::date and co.dia <= p_hoje
    group by co.cod_cliente),
  o as (
    select ob.cod_cliente, sum(ob.valor) v, count(*) q
    from public.carteira_truck_orcamentos ob
    where ob.dia > p_hoje - 30 and ob.dia <= p_hoje
    group by ob.cod_cliente)
  select coalesce(f.cod_cliente, o.cod_cliente), f.f0, f.f1, f.f2, o.v, o.q
  from f full join o on o.cod_cliente = f.cod_cliente
  order by 1;
$$;
revoke execute on function public.carteira_truck_resumo(date) from public, anon;
grant execute on function public.carteira_truck_resumo(date) to authenticated;

notify pgrst, 'reload schema';
select 'ok' as fat_cliente_dono,
       (select count(*) from public.carteira_truck_compras where vendedor_cod is not null) as compras_com_vendedor;
