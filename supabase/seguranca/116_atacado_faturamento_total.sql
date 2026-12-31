-- ════════════════════════════════════════════════════════════════════
-- 116 · CARTEIRA ATACADO: o faturamento e os pneus do cliente somam TUDO que ele comprou na rede, com qualquer vendedor (TI, 31/12/2026)
-- Muda só as 3 colunas de mês da lista de clientes. Os quadros do topo (Faturamento no mês e Positivados) não mudam. Nada do Truck muda.
-- Pode rodar 2 vezes. Rodar depois do 113.
-- ════════════════════════════════════════════════════════════════════
begin;

-- Faturamento e pneus dos 3 meses (tudo que o cliente comprou na rede, com qualquer vendedor) + orçamentos de 30 dias, por cliente
create or replace function public.carteira_atacado_resumo(p_hoje date)
 returns table(cod_cliente bigint, fat_m0 numeric, fat_m1 numeric, fat_m2 numeric, orc30_valor numeric, orc30_qtd bigint,
               pn_m0 numeric, pn_m1 numeric, pn_m2 numeric)
 language sql stable set search_path to 'public'
as $function$
  with m as (select date_trunc('month', p_hoje)::date m0),
  n as (
    select co.cod_cliente, co.dia, co.valor, m.m0,
           (select sum((i->>'q')::numeric) from jsonb_array_elements(coalesce(co.itens, '[]'::jsonb)) i
             where i->>'p' = 'true' or public.carteira_atacado_eh_pneu(i->>'d')) pn
    from public.carteira_atacado_compras co
    join public.carteira_atacado c on c.cod_cliente = co.cod_cliente   -- qualquer vendedor da rede
    cross join m
    where co.dia >= (m.m0 - interval '2 month')::date and co.dia <= p_hoje),
  f as (
    select n.cod_cliente,
           sum(n.valor) filter (where n.dia >= n.m0) f0,
           sum(n.valor) filter (where n.dia >= (n.m0 - interval '1 month')::date and n.dia < n.m0) f1,
           sum(n.valor) filter (where n.dia < (n.m0 - interval '1 month')::date) f2,
           sum(n.pn) filter (where n.dia >= n.m0) p0,
           sum(n.pn) filter (where n.dia >= (n.m0 - interval '1 month')::date and n.dia < n.m0) p1,
           sum(n.pn) filter (where n.dia < (n.m0 - interval '1 month')::date) p2
    from n group by n.cod_cliente),
  o as (
    select ob.cod_cliente, sum(ob.valor) v, count(*) q
    from public.carteira_atacado_orcamentos ob
    where ob.dia > p_hoje - 30 and ob.dia <= p_hoje
    group by ob.cod_cliente)
  select coalesce(f.cod_cliente, o.cod_cliente), f.f0, f.f1, f.f2, o.v, o.q,
         case when f.f0 is not null then coalesce(f.p0, 0) end, case when f.f1 is not null then coalesce(f.p1, 0) end,
         case when f.f2 is not null then coalesce(f.p2, 0) end
  from f full join o on o.cod_cliente = f.cod_cliente
  order by 1;
$function$;

revoke execute on function public.carteira_atacado_resumo(date) from public, anon;
grant execute on function public.carteira_atacado_resumo(date) to authenticated;

commit;

notify pgrst, 'reload schema';

-- conferência: o mês atual antes (só a dona da carteira) e agora (a rede toda)
with h as (select (now() at time zone 'America/Porto_Velho')::date d)
select 'ok' as atacado_faturamento_total_116,
       round(sum(co.valor) filter (where co.vendedor_cod = c.vendedor_cod)) as antes_so_a_dona,
       round(sum(co.valor)) as agora_rede_toda
  from public.carteira_atacado_compras co join public.carteira_atacado c on c.cod_cliente = co.cod_cliente cross join h
 where c.na_carteira and co.dia >= date_trunc('month', h.d)::date and co.dia <= h.d;
