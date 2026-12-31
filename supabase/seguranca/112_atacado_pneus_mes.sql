-- ════════════════════════════════════════════════════════════════════
-- 112 · CARTEIRA ATACADO: quantidade de pneus por cliente nos 3 meses (TI, 31/12/2026)
-- Embaixo do faturamento de cada mês. Só acrescenta 3 colunas no resumo da Carteira Atacado; nada do Truck muda.
-- Pode rodar 2 vezes. Rodar depois do 110.
-- ════════════════════════════════════════════════════════════════════
begin;

-- Item de pneu pela medida no nome: a MESMA regra do Resultado Atacado (eh_pneu do resultados_atacado.py; câmara, protetor e bico não contam)
create or replace function public.carteira_atacado_eh_pneu(d text)
 returns boolean language sql immutable set search_path to 'public'
as $function$
  select coalesce(d, '') !~* '^\s*(CAMARA|CÂMARA|PROTETOR|BICO|VALVULA|VÁLVULA)'
     and (d ~* '\y(LT)?\d{3}/\d{2}\s*Z?R\s*\d{2}([.,]5)?\y'
       or d ~* '\y\d{2}X\d{1,2}[.,]\d{2}\s*R\s*\d{2}\y'
       or d ~* '\y(\d{3,4}|\d{1,2}[.,]\d{2})\s*[-R]\s*(15|16|17|20|22|24)\y'
       or d ~* '\y\d{1,2}[.,]\d{1,2}\s*-\s*(24|25|26|28|30|32|34|36|38|42)\y');
$function$;

-- Faturamento e pneus dos 3 meses (só as vendas da dona da carteira) + orçamentos de 30 dias, por cliente
drop function if exists public.carteira_atacado_resumo(date);
create function public.carteira_atacado_resumo(p_hoje date)
 returns table(cod_cliente bigint, fat_m0 numeric, fat_m1 numeric, fat_m2 numeric, orc30_valor numeric, orc30_qtd bigint,
               pn_m0 numeric, pn_m1 numeric, pn_m2 numeric)
 language sql stable set search_path to 'public'
as $function$
  with m as (select date_trunc('month', p_hoje)::date m0),
  n as (
    select co.cod_cliente, co.dia, co.valor, m.m0,
           (select sum((i->>'q')::numeric) from jsonb_array_elements(coalesce(co.itens, '[]'::jsonb)) i
             where public.carteira_atacado_eh_pneu(i->>'d')) pn
    from public.carteira_atacado_compras co
    join public.carteira_atacado c on c.cod_cliente = co.cod_cliente and co.vendedor_cod = c.vendedor_cod   -- só a dona da carteira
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
revoke execute on function public.carteira_atacado_eh_pneu(text) from public, anon;
grant execute on function public.carteira_atacado_eh_pneu(text) to authenticated;

commit;

notify pgrst, 'reload schema';

select 'ok' as atacado_pneus_112,
       public.carteira_atacado_eh_pneu('PNEU 295/80R22.5 TESTE') as pneu_conta,
       public.carteira_atacado_eh_pneu('CAMARA 1000R20 TESTE') as camara_conta,
       (select sum((i->>'q')::numeric) from public.carteira_atacado_compras co
          join public.carteira_atacado c on c.cod_cliente = co.cod_cliente and c.vendedor_cod = co.vendedor_cod
          cross join lateral jsonb_array_elements(coalesce(co.itens, '[]'::jsonb)) i
         where co.dia between '2026-12-01' and '2026-12-31' and public.carteira_atacado_eh_pneu(i->>'d')) as pneus_dezembro;
