-- 67 · Férias: só os clientes DO DIA vão para os colegas (TI Fox Pneus, 15/12/2026)
-- Antes, "Colocar de férias" tirava TODOS os clientes em aberto do vendedor; a divisão só repassava os dos últimos 7 dias e os mais
-- antigos ficavam SEM DONO (CACOAL, 12/12: 4 clientes do Matheus). Regra do TI: vai para os colegas só a lista que o vendedor ia
-- trabalhar no dia (cotações do dia útil anterior em diante: em 15/12, as de 14/12; na segunda, as de sábado e domingo; e as ligações
-- não atendidas de hoje). Os mais antigos CONTINUAM com ele e, quando ele voltar, estão lá. Os novos durante as férias vão para os
-- colegas, como antes. Mesmo jeito do SQL 20: muda só esse trecho da função que está no banco. Pode rodar mais de uma vez.

do $$
declare def text; novo text;
begin
  select pg_get_functiondef('public.vendedor_ferias(uuid, boolean, date)'::regprocedure) into def;
  if position('clientes do dia' in def) = 0 then
    novo := replace(def,
      E'where responsavel_id = p_vendedor\n         and status in (',
      E'where responsavel_id = p_vendedor\n         -- clientes do dia (TI, 15/12/2026): os mais antigos ficam com o vendedor\n'
      || E'         and data_cotacao >= (case when extract(isodow from v_hoje) = 1 then v_hoje - 2 else v_hoje - 1 end)\n'
      || E'         and status in (');
    if novo = def then raise exception 'não achei o trecho da função de férias para mudar (nada foi alterado)'; end if;
    execute novo;
  end if;
end $$;

notify pgrst, 'reload schema';

-- Conferência: a regra nova está na função
select case when position('clientes do dia' in pg_get_functiondef('public.vendedor_ferias(uuid, boolean, date)'::regprocedure)) > 0
            then 'ok: só os clientes do dia vão para os colegas' else 'FALTA' end as ferias;
