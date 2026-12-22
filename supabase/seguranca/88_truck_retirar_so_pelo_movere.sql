-- ════════════════════════════════════════════════════════════════════════
-- 88 · Tirar da carteira: o cliente só sai quando o Movere confirmar (TI, 22/12/2026)
-- Antes: o "Concluir" da gerente do Truck já escondia o cliente da lista do vendedor.
-- Agora: o Concluir só registra a resposta; o cliente sai da Carteira Truck quando o robô ler o
-- cadastro do Movere e ele não estiver mais com o vendedor (a cada 3 a 4 horas de rodadas).
-- Rodar DEPOIS do 85. Pode rodar mais de uma vez.
-- ════════════════════════════════════════════════════════════════════════

create or replace function public.carteira_truck_retirar_responder(p_id bigint, p_concluir boolean, p_texto text default null)
returns public.carteira_truck_retiradas language plpgsql security definer set search_path = public as $$
declare r public.carteira_truck_retiradas; c public.carteira_truck; quem text; txt text := nullif(btrim(coalesce(p_texto, '')), '');
begin
  if not public.ve_carteira_truck_tudo() then raise exception 'só a gerente do Truck responde os pedidos'; end if;
  select * into r from public.carteira_truck_retiradas where id = p_id for update;
  if not found then raise exception 'pedido não encontrado'; end if;
  if r.situacao <> 'aguardando' then raise exception 'este pedido já foi respondido'; end if;
  if not p_concluir and txt is null then raise exception 'escreva o motivo da recusa'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_truck_retiradas set situacao = case when p_concluir then 'concluido' else 'recusado' end,
         resposta = left(txt, 1000), resp_por = auth.uid(), resp_por_nome = quem, resp_em = now(), visto_vendedor = false
   where id = p_id returning * into r;
  -- TI, 22/12/2026 (SQL 88): o Concluir NÃO tira o cliente da lista; ele só sai quando o robô ler o cadastro do Movere sem ele.
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, texto)
  values (r.cod_cliente, auth.uid(), quem, 'retirada',
          case when p_concluir then 'Tirado no Movere pela gerente (pedido de ' || coalesce(r.pedido_por_nome, '') || '); sai da lista quando o robô confirmar' || coalesce(': ' || txt, '')
               else 'Pedido para tirar da carteira recusado: ' || txt end);
  return r;
end $$;
revoke execute on function public.carteira_truck_retirar_responder(bigint, boolean, text) from public, anon;
grant execute on function public.carteira_truck_retirar_responder(bigint, boolean, text) to authenticated;
-- Quem já tinha sido escondido pelo Concluir volta para a lista até o Movere confirmar
update public.carteira_truck set retirado_de = null, retirado_em = null where retirado_de is not null;

notify pgrst, 'reload schema';

select 'ok' as truck_retirar_88,
       (select count(*) from public.carteira_truck_retiradas where situacao = 'concluido' and coalesce(movere, '') <> 'ok') as concluidos_esperando_o_movere,
       (select count(*) from public.carteira_truck where retirado_de is not null) as escondidos_agora;
