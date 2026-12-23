-- 97 · Carteira de Clientes 2.0 · Cont. vazio no Movere fica VAZIO (S/C) (TI, 23/12/2026)
-- Pode rodar duas vezes (idempotente). Rodar ANTES de publicar (o robô não muda; só o recálculo do banco).
--
-- O recálculo (carteira_truck_recalcular, SQL 85) punha Cont. = 12 em quem não tinha compra nos 12 meses lidos pela API E não tinha o
-- Cont. da rotina 718 (o campo Cont. vazio no Movere). Regra do TI: vazio no Movere = S/C (sem número), e o S/C é prioridade no
-- Desafio do dia. Este SQL troca só esse trecho: agora esses clientes ficam com o Cont. vazio (e os que já estavam com o 12 automático
-- voltam a ficar vazios na próxima rodada do robô).

do $$
declare def text;
        velho text := 'update public.carteira_truck set cont = 12
     where cod_cliente > 0 and ult_compra is null and cont_base_mes is null and coalesce(cont, -1) <> 12;';
        novo text := 'update public.carteira_truck set cont = null   -- SQL 97: Cont. vazio no Movere = S/C
     where cod_cliente > 0 and ult_compra is null and cont_base_mes is null and cont is not null;';
begin
  select pg_get_functiondef('public.carteira_truck_recalcular(date, boolean)'::regprocedure) into def;
  if position('SQL 97: Cont.' in def) > 0 then
    raise notice 'SQL 97 já estava aplicado';
  elsif position(velho in def) = 0 then
    raise exception 'Não achei o trecho do Cont. = 12 na função carteira_truck_recalcular (rodou o SQL 85?)';
  else
    execute replace(def, velho, novo);
    raise notice 'SQL 97 aplicado';
  end if;
end $$;
revoke execute on function public.carteira_truck_recalcular(date, boolean) from public, anon, authenticated;

-- Conferir: deve aparecer "sim" e quantos clientes estão com o 12 automático hoje (ficam S/C na próxima rodada do robô)
select case when position('SQL 97: Cont.' in pg_get_functiondef('public.carteira_truck_recalcular(date, boolean)'::regprocedure)) > 0
            then 'sim' else 'não' end as cont_vazio_sc,
       (select count(*) from public.carteira_truck where cod_cliente > 0 and na_carteira and ult_compra is null
          and cont_base_mes is null and cont = 12) as vao_ficar_sc;
