-- ════════════════════════════════════════════════════════════════════
-- 115 · CARTEIRA ATACADO: status em cada ORÇAMENTO, no lugar do status do cliente (TI, 31/12/2026)
-- Pendente de contato · Agendou (com a data) · Sem retorno do cliente · Venda perdida (com o motivo).
-- Só acrescenta colunas nos orçamentos da Carteira Atacado e a função que salva. Nada do Truck muda. Pode rodar 2 vezes.
-- ════════════════════════════════════════════════════════════════════
begin;

alter table public.carteira_atacado_orcamentos
  add column if not exists status text not null default 'pendente',
  add column if not exists agendado_para date,
  add column if not exists motivo_perda text,
  add column if not exists status_em timestamptz;

create index if not exists carteira_atacado_orc_agendou_idx on public.carteira_atacado_orcamentos (agendado_para) where status = 'agendou';

create or replace function public.carteira_atacado_orc_marcar(p_numero text, p_status text, p_agendado date default null,
                                                              p_anotacao text default null, p_motivo text default null)
 returns jsonb language plpgsql security definer set search_path to 'public'
as $function$
declare
  o public.carteira_atacado_orcamentos;
  c public.carteira_atacado;
  quem text;
  txt text := nullif(btrim(coalesce(p_anotacao, '')), '');
  mot text := nullif(btrim(coalesce(p_motivo, '')), '');
begin
  select * into o from public.carteira_atacado_orcamentos where numero = p_numero;
  if not found then raise exception 'orçamento não encontrado'; end if;
  select * into c from public.carteira_atacado where cod_cliente = o.cod_cliente;
  if not found or not coalesce(public.ve_carteira_atacado_tudo() or (c.vendedor_cod = public.meu_cod_atacado() and c.na_carteira), false) then
    raise exception 'sem permissão para este orçamento';
  end if;
  if p_status is null or p_status not in ('pendente','agendou','sem_retorno','perdido') then raise exception 'status inválido'; end if;
  if p_status = 'agendou' and p_agendado is null then raise exception 'escolha a data do agendamento'; end if;
  if p_status = 'perdido' and mot is null then raise exception 'escolha o motivo da perda'; end if;
  if p_status = 'perdido' and mot = 'Outro motivo' and txt is null then raise exception 'escreva qual foi o motivo'; end if;
  if o.venda_os is not null then raise exception 'este orçamento já virou venda'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_atacado_orcamentos set
    status        = p_status,
    agendado_para = case when p_status = 'agendou' then p_agendado end,
    motivo_perda  = case when p_status = 'perdido' then left(mot, 120) end,
    status_em     = now()
  where numero = p_numero returning * into o;
  update public.carteira_atacado set ult_mov = now() where cod_cliente = coalesce(c.grupo_cod, c.cod_cliente);
  -- fica no histórico do cliente (ou do grupo dele), com o número do orçamento
  insert into public.carteira_atacado_hist (cod_cliente, por, por_nome, tipo, status, texto, dados)
  values (coalesce(c.grupo_cod, c.cod_cliente), auth.uid(), quem, 'status', p_status, left(txt, 2000),
          jsonb_strip_nulls(jsonb_build_object('orcamento', o.numero, 'agendado_para', o.agendado_para, 'motivo', o.motivo_perda)));
  return jsonb_build_object('numero', o.numero, 'status', o.status, 'agendado_para', o.agendado_para, 'motivo_perda', o.motivo_perda);
end $function$;

revoke execute on function public.carteira_atacado_orc_marcar(text,text,date,text,text) from public, anon;
grant execute on function public.carteira_atacado_orc_marcar(text,text,date,text,text) to authenticated;

commit;

notify pgrst, 'reload schema';

select 'ok' as atacado_status_orcamento_115, count(*) as orcamentos, count(*) filter (where status = 'pendente') as pendentes
  from public.carteira_atacado_orcamentos;
