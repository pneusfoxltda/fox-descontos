-- 96 · Carteira de Clientes 2.0 · "Comprou" só no mês da compra (TI, 23/12/2026)
-- Pode rodar duas vezes (idempotente). Rodar ANTES de publicar.
--
-- O recálculo do robô (carteira_truck_recalcular, SQL 85) marcava "Comprou" em quem comprou depois de entrar na lista, em QUALQUER mês.
-- Regra do TI: Comprou vale só no mês da compra; virou o mês, volta para Pendente de contato (o robô faz isso). Este SQL troca só
-- esse trecho da função que já está no banco: agora só marca Comprou se a compra é deste mês.

do $$
declare def text; velho text := 'c.ult_compra >= c.dist_dia;';
        novo text := 'c.ult_compra >= c.dist_dia and c.ult_compra >= date_trunc(''month'', p_hoje)::date;   -- SQL 96: Comprou só no mês da compra';
begin
  select pg_get_functiondef('public.carteira_truck_recalcular(date, boolean)'::regprocedure) into def;
  if position('SQL 96: Comprou' in def) > 0 then
    raise notice 'SQL 96 já estava aplicado';
  elsif position(velho in def) = 0 then
    raise exception 'Não achei o trecho do Comprou na função carteira_truck_recalcular (rodou o SQL 85?)';
  else
    execute replace(def, velho, novo);
    raise notice 'SQL 96 aplicado';
  end if;
end $$;
revoke execute on function public.carteira_truck_recalcular(date, boolean) from public, anon, authenticated;

-- Conferir: deve aparecer "sim"
select case when position('SQL 96: Comprou' in pg_get_functiondef('public.carteira_truck_recalcular(date, boolean)'::regprocedure)) > 0
            then 'sim' else 'não' end as comprou_so_no_mes;
