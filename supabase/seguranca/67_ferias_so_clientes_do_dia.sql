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
    -- procura o trecho sem depender de espaços e quebras de linha (o banco pode ter guardado a função de outro jeito)
    novo := regexp_replace(def,
      '(where\s+responsavel_id\s*=\s*p_vendedor)(\s+and\s+status\s+in\s*\()',
      E'\\1\n         -- clientes do dia (TI, 15/12/2026): os mais antigos ficam com o vendedor\n'
      || E'         and data_cotacao >= (case when extract(isodow from (now() at time zone ''America/Porto_Velho'')::date) = 1\n'
      || E'              then (now() at time zone ''America/Porto_Velho'')::date - 2\n'
      || E'              else (now() at time zone ''America/Porto_Velho'')::date - 1 end)\\2');
    if novo = def then raise exception 'não achei o trecho da função de férias para mudar (nada foi alterado)'; end if;
    execute novo;
  end if;
end $$;

notify pgrst, 'reload schema';

-- Conferência: a regra nova está na função
select case when position('clientes do dia' in pg_get_functiondef('public.vendedor_ferias(uuid, boolean, date)'::regprocedure)) > 0
            then 'ok: só os clientes do dia vão para os colegas' else 'FALTA' end as ferias;
