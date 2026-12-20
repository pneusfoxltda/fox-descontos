-- 74 · Carteira Ativa Truck: meses sem compra ("Cont.") com base na rotina 718 (TI, 18/12/2026)
-- O robô lê só 12 meses de notas na API; quem não compra há mais tempo ficava com 12. Agora o robô grava UMA vez por cliente
-- o mês da última compra pela rotina 718 (cont_base_mes = mês de hoje − Cont. da 718). Depois o Cont. soma +1 por mês sozinho
-- (32 → 33 → 34…) até o cliente comprar; quando a API achar uma compra mais nova, a compra vale.
-- Idempotente: pode rodar 2 vezes. Rodar depois do 69/70.

alter table public.carteira_truck add column if not exists cont_base_mes date;

create or replace function public.carteira_truck_recalcular(p_hoje date, p_12_meses boolean)
returns integer language plpgsql security definer set search_path = public as $$
declare n integer;
begin
  update public.carteira_truck c set
    ult_compra = x.dia, ult_compra_valor = x.valor,
    cont = ((extract(year from p_hoje)::int - extract(year from x.dia)::int) * 12 + extract(month from p_hoje)::int - extract(month from x.dia)::int)
  from (select distinct on (cod_cliente) cod_cliente, dia, valor from public.carteira_truck_compras
        order by cod_cliente, dia desc, valor desc) x
  where x.cod_cliente = c.cod_cliente;
  get diagnostics n = row_count;
  -- Base da rotina 718 (SQL 74): sem compra na API depois do mês da base → Cont. = meses desde a base (soma +1 por mês sozinho)
  update public.carteira_truck c set
    cont = (extract(year from p_hoje)::int - extract(year from c.cont_base_mes)::int) * 12
           + extract(month from p_hoje)::int - extract(month from c.cont_base_mes)::int
  where c.cont_base_mes is not null and (c.ult_compra is null or c.ult_compra < c.cont_base_mes)
    and c.cont is distinct from ((extract(year from p_hoje)::int - extract(year from c.cont_base_mes)::int) * 12
           + extract(month from p_hoje)::int - extract(month from c.cont_base_mes)::int);
  if p_12_meses then   -- já li 12 meses de notas: quem não comprou nada e não tem base da 718 fica com 12 (12 meses ou mais)
    update public.carteira_truck set cont = 12 where ult_compra is null and cont_base_mes is null and coalesce(cont, -1) <> 12;
  end if;
  -- Orçamento não fechado = o último orçamento aberto do cliente (qualquer loja)
  update public.carteira_truck c set orc_aberto = o.valor, orc_numero = o.numero, orc_dia = o.dia
  from (select distinct on (cod_cliente) cod_cliente, numero, valor, dia from public.carteira_truck_orcamentos
        where situacao = 'aberto' order by cod_cliente, dia desc, numero desc) o
  where o.cod_cliente = c.cod_cliente and c.orc_numero is distinct from o.numero;
  update public.carteira_truck c set orc_aberto = null, orc_numero = null, orc_dia = null
  where c.orc_numero is not null and not exists (select 1 from public.carteira_truck_orcamentos o
        where o.cod_cliente = c.cod_cliente and o.situacao = 'aberto');
  -- Orçamento feito neste mês conta como movimentação (não entra na roleta do mês)
  update public.carteira_truck c set ult_mov = o.em
  from (select cod_cliente, max(coalesce(criado_em, dia::timestamptz)) em from public.carteira_truck_orcamentos
        where dia >= date_trunc('month', p_hoje)::date group by 1) o
  where o.cod_cliente = c.cod_cliente and (c.ult_mov is null or c.ult_mov < o.em);
  -- Compra feita neste mês também conta como movimentação
  update public.carteira_truck c set ult_mov = x.em
  from (select cod_cliente, max(dia)::timestamptz + interval '12 hours' em from public.carteira_truck_compras
        where dia >= date_trunc('month', p_hoje)::date group by 1) x
  where x.cod_cliente = c.cod_cliente and (c.ult_mov is null or c.ult_mov < x.em);
  -- Comprou depois de entrar na lista (ou de agendar): status Comprou
  update public.carteira_truck c set status = 'comprou', agendado_para = null
  where c.status <> 'comprou' and c.dist_dia is not null and c.ult_compra >= c.dist_dia;
  return n;
end $$;
revoke execute on function public.carteira_truck_recalcular(date, boolean) from public, anon, authenticated;

notify pgrst, 'reload schema';

select count(*) filter (where cont_base_mes is not null) as com_base_718, count(*) as carteira from public.carteira_truck;
