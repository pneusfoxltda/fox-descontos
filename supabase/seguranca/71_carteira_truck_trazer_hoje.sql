-- 71 · Carteira Ativa Truck: trazer um cliente para a lista de HOJE (TI, 17/12/2026).
-- Na busca 🛞 Medidas, clicar no nome ou em "✏️ Anotar" coloca o cliente na movimentação do dia de hoje (dist_dia = hoje,
-- hora de Porto Velho), como se tivesse sido distribuído hoje. Agendado continua agendado; os outros voltam a "Pendente de contato".
-- Só o vendedor do cliente, a gerente do Truck e o admin. Fica no histórico. Pode rodar mais de uma vez.
create or replace function public.carteira_truck_trazer_hoje(p_cod bigint)
returns public.carteira_truck language plpgsql security definer set search_path = public as $$
declare c public.carteira_truck; quem text; hoje date := (now() at time zone 'America/Porto_Velho')::date;
begin
  select * into c from public.carteira_truck where cod_cliente = p_cod;
  if not found then raise exception 'cliente não está na carteira'; end if;
  if not (public.ve_carteira_truck_tudo() or c.vendedor_cod = public.meu_cod_truck()) then
    raise exception 'sem permissão para este cliente';
  end if;
  if c.dist_dia = hoje then return c; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_truck set
    dist_dia = hoje,
    status = case when status = 'agendou' then status else 'pendente' end,
    atualizado_em = now()
  where cod_cliente = p_cod returning * into c;
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, status, texto)
  values (p_cod, auth.uid(), quem, 'distribuicao', c.status, '📥 Entrou na lista de ' || to_char(hoje, 'DD/MM/YYYY') || ' pela busca 🛞 Medidas');
  return c;
end $$;
revoke execute on function public.carteira_truck_trazer_hoje(bigint) from public, anon;
grant execute on function public.carteira_truck_trazer_hoje(bigint) to authenticated;

notify pgrst, 'reload schema';
select 'ok' as carteira_truck_trazer_hoje;
