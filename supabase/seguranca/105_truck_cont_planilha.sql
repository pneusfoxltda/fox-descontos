-- 105 · Carteira de Clientes 2.0 · Cont. pela planilha "Novo Cont Truck" + notas da API (TI, 24/12/2026). Rodar depois do 104, ANTES de publicar.
-- Regra do TI: a base do Cont. é a planilha dele (último mês com compra das famílias MULTIMARCAS TRUCK, PNEUS IMPORTADOS TRUCK, TRUCK PROMETEON,
-- TRUCK/AGRO BRIDGESTONE, VULCANIZAÇÃO / CONSERTO, RECAPAGEM e SERVICOS PRESTADOS, sem os grupos de serviço tirados; devolução não conta), e as
-- compras desses itens pela API, de QUALQUER vendedor, atualizam (compra nova = Cont. 0). Quem não está na planilha e não comprou = S/C.
-- Este SQL só troca o cálculo do Cont. no carteira_truck_recalcular; ele passa a valer quando a carga da planilha for rodada (é ela que cria a
-- marca 'cont_planilha'). Antes disso, nada muda. Pode rodar duas vezes.

create or replace function public.carteira_truck_recalcular(p_hoje date, p_12_meses boolean)
 RETURNS integer
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare n integer; r record;
begin
  -- SQL 102 (TI, 24/12/2026): última compra = a última compra dos itens das famílias (17, 31, 35, 10, 7, 1 e o item 10074; cont_ok gravado
  -- pelo robô) feita pelo VENDEDOR DA CARTEIRA. Vale para a pausa de 25 dias (relógio) e o Positivado. O Cont. é calculado à parte (SQL 104).
  update public.carteira_truck c set
    ult_compra = x.dia, ult_compra_valor = x.valor
  from (select distinct on (co.cod_cliente) co.cod_cliente, co.dia, co.valor
          from public.carteira_truck_compras co join public.carteira_truck k on k.cod_cliente = co.cod_cliente
         where co.cont_ok and co.vendedor_cod = k.vendedor_cod
         order by co.cod_cliente, co.dia desc, co.valor desc) x
  where x.cod_cliente = c.cod_cliente;
  get diagnostics n = row_count;
  -- quem não tem compra desses itens com o vendedor da carteira fica sem "última compra" (sem pausa, sem Positivado por compra)
  update public.carteira_truck c set ult_compra = null, ult_compra_valor = null
  where c.cod_cliente > 0 and c.ult_compra is not null and not exists (select 1 from public.carteira_truck_compras co
        where co.cod_cliente = c.cod_cliente and co.cont_ok and co.vendedor_cod = c.vendedor_cod);
  -- SQL 105 (TI, 24/12/2026): com a planilha "Novo Cont Truck" carregada (carteira_truck_estado 'cont_planilha'), o Cont. = meses desde o
  -- MAIS RECENTE entre o mês da última compra na planilha (cont_base_mes) e a última compra dos itens das famílias pela API (qualquer vendedor).
  -- Cliente sem nenhum dos dois = S/C (Cont. vazio). Sem a planilha carregada, como o SQL 104.
  if exists (select 1 from public.carteira_truck_estado where chave = 'cont_planilha') then
    update public.carteira_truck c set
      cont = (extract(year from p_hoje)::int - extract(year from x.d)::int) * 12 + extract(month from p_hoje)::int - extract(month from x.d)::int
    from (select k.cod_cliente,
                 greatest(k.cont_base_mes, (select max(co.dia) from public.carteira_truck_compras co
                                             where co.cod_cliente = k.cod_cliente and co.cont_ok)) d
            from public.carteira_truck k where k.cod_cliente > 0) x
    where x.cod_cliente = c.cod_cliente and x.d is not null
      and c.cont is distinct from ((extract(year from p_hoje)::int - extract(year from x.d)::int) * 12 + extract(month from p_hoje)::int - extract(month from x.d)::int);
    update public.carteira_truck c set cont = null
     where c.cod_cliente > 0 and c.cont is not null and c.cont_base_mes is null and not exists (select 1 from public.carteira_truck_compras co
           where co.cod_cliente = c.cod_cliente and co.cont_ok);
  else
  -- SQL 104 (TI, 24/12/2026): Cont. = meses desde a última compra dos itens das famílias feita com QUALQUER VENDEDOR da rede Fox
  -- (independe do vendedor da carteira).
  update public.carteira_truck c set
    cont = ((extract(year from p_hoje)::int - extract(year from x.dia)::int) * 12 + extract(month from p_hoje)::int - extract(month from x.dia)::int)
  from (select cod_cliente, max(dia) dia from public.carteira_truck_compras where cont_ok group by cod_cliente) x
  where x.cod_cliente = c.cod_cliente
    and c.cont is distinct from ((extract(year from p_hoje)::int - extract(year from x.dia)::int) * 12 + extract(month from p_hoje)::int - extract(month from x.dia)::int);
  -- Base da rotina 718 (SQL 74): só enquanto o robô ainda lê o histórico inteiro (p_12_meses = false). Lido tudo, o Cont. vem só das compras.
  if not p_12_meses then
  update public.carteira_truck c set
    cont = (extract(year from p_hoje)::int - extract(year from c.cont_base_mes)::int) * 12
           + extract(month from p_hoje)::int - extract(month from c.cont_base_mes)::int
  where c.cont_base_mes is not null and not exists (select 1 from public.carteira_truck_compras co
        where co.cod_cliente = c.cod_cliente and co.cont_ok and co.dia >= c.cont_base_mes)
    and c.cont is distinct from ((extract(year from p_hoje)::int - extract(year from c.cont_base_mes)::int) * 12
           + extract(month from p_hoje)::int - extract(month from c.cont_base_mes)::int);
  end if;
  if p_12_meses then   -- SQL 104: todo o histórico lido; sem compra desses itens com nenhum vendedor da rede = S/C (Cont. vazio)
    update public.carteira_truck c set cont = null
     where c.cod_cliente > 0 and c.cont is not null and not exists (select 1 from public.carteira_truck_compras co
           where co.cod_cliente = c.cod_cliente and co.cont_ok);
  end if;
  end if;
  -- Orçamento não fechado = o último orçamento aberto do cliente (qualquer loja)
  update public.carteira_truck c set orc_aberto = o.valor, orc_numero = o.numero, orc_dia = o.dia
  from (select distinct on (cod_cliente) cod_cliente, numero, valor, dia from public.carteira_truck_orcamentos
        where situacao = 'aberto' order by cod_cliente, dia desc, numero desc) o
  where o.cod_cliente = c.cod_cliente and c.orc_numero is distinct from o.numero;
  update public.carteira_truck c set orc_aberto = null, orc_numero = null, orc_dia = null
  where c.cod_cliente > 0 and c.orc_numero is not null and not exists (select 1 from public.carteira_truck_orcamentos o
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
  -- Grupos (SQL 85): sai do grupo a empresa que saiu da carteira, mudou de vendedor ou foi tirada pela Bel
  for r in select m.cod_cliente, m.nome, m.fantasia, m.grupo_cod, g.nome gnome
             from public.carteira_truck m join public.carteira_truck g on g.cod_cliente = m.grupo_cod
            where not m.na_carteira or m.vendedor_cod is distinct from g.vendedor_cod or m.retirado_de is not distinct from m.vendedor_cod
               or not g.na_carteira loop
    update public.carteira_truck set grupo_cod = null where cod_cliente = r.cod_cliente;
    insert into public.carteira_truck_hist (cod_cliente, por_nome, tipo, texto)
    values (r.grupo_cod, '🤖 Sistema (Movere)', 'grupo', 'Empresa saiu do grupo: ' || coalesce(r.nome, r.fantasia, '') || ' (cód. ' || r.cod_cliente || ', saiu da carteira)');
  end loop;
  for r in select cod_cliente from public.carteira_truck where cod_cliente < 0 and na_carteira loop
    perform public.carteira_truck_grupo_calc(r.cod_cliente);
  end loop;
  -- Comprou depois de entrar na lista (ou de agendar): status Comprou (o grupo: compra de qualquer empresa dele)
  update public.carteira_truck c set status = 'comprou', agendado_para = null
  where c.status <> 'comprou' and c.dist_dia is not null and c.ult_compra >= c.dist_dia and c.ult_compra >= date_trunc('month', p_hoje)::date;   -- SQL 96: Comprou só no mês da compra
  return n;
end $function$;

revoke execute on function public.carteira_truck_recalcular(date, boolean) from public, anon, authenticated;

select 'ok' as sql_105,
       case when position('SQL 105' in pg_get_functiondef('public.carteira_truck_recalcular(date, boolean)'::regprocedure)) > 0 then 'sim' else 'não' end as cont_planilha,
       exists (select 1 from public.carteira_truck_estado where chave = 'cont_planilha') as planilha_carregada;
