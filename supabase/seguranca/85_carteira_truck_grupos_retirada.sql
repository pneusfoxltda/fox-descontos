-- ════════════════════════════════════════════════════════════════════════
-- 85 · Carteira Ativa Truck (TI, 22/12/2026)
--   1. Status: saem "Aguardando retorno do WhatsApp" e "Retornar depois"
--   3. Nova distribuição: Desafio do dia (coluna dist_tipo) e pausa de 25 dias depois da compra (o robô faz a conta)
--   4. Grupos Truck: várias empresas da MESMA carteira numa linha só (o grupo é uma linha da carteira com código negativo)
--   5. Tirar da carteira: o vendedor pede (motivo obrigatório), a Bel conclui ou recusa, o robô confere no Movere
-- Rodar ANTES de publicar. Pode rodar mais de uma vez. Precisa dos SQL 69 a 76.
-- ════════════════════════════════════════════════════════════════════════

alter table public.carteira_truck add column if not exists dist_tipo   text;          -- 'desafio' | 'distribuicao' (robô)
alter table public.carteira_truck add column if not exists grupo_cod   bigint;        -- empresa dentro de um grupo: o código do grupo (negativo)
alter table public.carteira_truck add column if not exists retirado_de text;          -- tirado da carteira DESTE vendedor (pedido concluído pela Bel)
alter table public.carteira_truck add column if not exists retirado_em timestamptz;
create index if not exists carteira_truck_grupo_idx on public.carteira_truck (grupo_cod) where grupo_cod is not null;
create sequence if not exists public.carteira_truck_grupo_seq;

-- ---------- 1. Status sem "Aguardando retorno do WhatsApp" e "Retornar depois" ----------
-- Quem já está com um deles continua assim (a tela mostra "status antigo") até o vendedor mudar ou o cliente entrar na lista de novo.
create or replace function public.carteira_truck_marcar(p_cod bigint, p_status text, p_agendado date default null,
                                                        p_anotacao text default null, p_motivo text default null)
returns public.carteira_truck
language plpgsql security definer set search_path = public as $$
declare
  c public.carteira_truck;
  quem text;
  txt text := nullif(btrim(coalesce(p_anotacao, '')), '');
  mot text := nullif(btrim(coalesce(p_motivo, '')), '');
begin
  select * into c from public.carteira_truck where cod_cliente = p_cod;
  if not found then raise exception 'cliente não está na carteira'; end if;
  if not (public.ve_carteira_truck_tudo() or c.vendedor_cod = public.meu_cod_truck()) then
    raise exception 'sem permissão para este cliente';
  end if;
  if p_status is not null and p_status not in ('pendente','orcamento','sem_interesse','sem_contato','agendou','comprou','perdido') then
    raise exception 'status inválido';
  end if;
  if p_status = 'agendou' and p_agendado is null then raise exception 'escolha a data do agendamento'; end if;
  if p_status = 'perdido' and mot is null then raise exception 'escolha o motivo da perda'; end if;
  if p_status = 'perdido' and mot = 'Outro motivo' and txt is null then raise exception 'escreva qual foi o motivo'; end if;
  if p_status is null and txt is null then raise exception 'nada para salvar'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_truck set
    status        = coalesce(p_status, status),
    agendado_para = case when p_status is null then agendado_para when p_status = 'agendou' then p_agendado else null end,
    motivo_perda  = case when p_status is null then motivo_perda when p_status = 'perdido' then left(mot, 120) else null end,
    anotacao      = coalesce(txt, anotacao),
    ult_mov       = now(),
    atualizado_em = now()
  where cod_cliente = p_cod returning * into c;
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, status, texto, dados)
  values (p_cod, auth.uid(), quem, case when p_status is null then 'anotacao' else 'status' end, p_status, left(txt, 2000),
          case when p_status = 'agendou' then jsonb_build_object('agendado_para', p_agendado)
               when p_status = 'perdido' then jsonb_build_object('motivo', left(mot, 120)) end);
  return c;
end $$;
revoke execute on function public.carteira_truck_marcar(bigint, text, date, text, text) from public, anon;
grant execute on function public.carteira_truck_marcar(bigint, text, date, text, text) to authenticated;

-- Retorno do agendamento: "Não compareceu" volta para Pendente de contato (antes ia para "Retornar depois", que saiu)
create or replace function public.carteira_truck_retorno(p_cod bigint, p_resultado text, p_texto text, p_nova date default null)
returns public.carteira_truck
language plpgsql security definer set search_path = public as $$
declare
  c public.carteira_truck;
  quem text;
  txt text := nullif(btrim(coalesce(p_texto, '')), '');
  novo text;
begin
  select * into c from public.carteira_truck where cod_cliente = p_cod;
  if not found then raise exception 'cliente não está na carteira'; end if;
  if not (public.ve_carteira_truck_tudo() or c.vendedor_cod = public.meu_cod_truck()) then raise exception 'sem permissão para este cliente'; end if;
  if txt is null then raise exception 'escreva o que aconteceu'; end if;
  novo := case p_resultado when 'comprou' then 'comprou' when 'outro_local' then 'sem_interesse' when 'nao_compareceu' then 'pendente'
                           when 'mudou_data' then 'agendou' when 'negociando' then 'orcamento' end;
  if novo is null then raise exception 'resultado inválido'; end if;
  if p_resultado = 'mudou_data' and (p_nova is null or p_nova < current_date) then raise exception 'escolha a nova data'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, status, texto, dados)
  values (p_cod, auth.uid(), quem, 'retorno', novo, txt,
          jsonb_build_object('resultado', p_resultado, 'agendado_era', c.agendado_para, 'nova_data', p_nova));
  update public.carteira_truck set status = novo, agendado_para = case when novo = 'agendou' then p_nova end,
         anotacao = txt, ult_mov = now(), atualizado_em = now()
   where cod_cliente = p_cod returning * into c;
  return c;
end $$;
revoke execute on function public.carteira_truck_retorno(bigint, text, text, date) from public, anon;
grant execute on function public.carteira_truck_retorno(bigint, text, text, date) to authenticated;

-- ---------- 4. Grupos Truck ----------
-- O grupo é uma linha da carteira com código NEGATIVO (status, agendamento, histórico, distribuição e retorno funcionam igual a um
-- cliente). As empresas do grupo ficam com grupo_cod = código do grupo e somem da lista sozinhas. Números do grupo:
-- Cont. e última compra = a empresa que comprou mais recentemente; celular e cidade = dessa empresa (o telefone da última venda).
create or replace function public.carteira_truck_grupo_calc(p_grupo bigint)
returns void language plpgsql security definer set search_path = public as $$
begin
  update public.carteira_truck g set
    ult_compra       = x.ult,
    ult_compra_valor = x.ultv,
    cont             = x.cont,
    celular          = x.cel,
    telefone         = x.tel,
    cidade           = x.cid,
    uf               = x.uf,
    potencial        = x.pot,
    orc_aberto       = x.oval,
    orc_numero       = x.onum,
    orc_dia          = x.odia,
    limite           = null,
    limite_disp      = null
  from (
    select max(m.ult_compra) ult,
           (array_agg(m.ult_compra_valor order by m.ult_compra desc nulls last))[1] ultv,
           min(m.cont) cont,
           (array_agg(m.celular order by m.ult_compra desc nulls last, m.cont asc nulls last, m.cod_cliente)
              filter (where coalesce(m.celular, m.telefone) is not null))[1] cel,
           (array_agg(m.telefone order by m.ult_compra desc nulls last, m.cont asc nulls last, m.cod_cliente)
              filter (where coalesce(m.celular, m.telefone) is not null))[1] tel,
           (array_agg(m.cidade order by m.ult_compra desc nulls last, m.cont asc nulls last, m.cod_cliente))[1] cid,
           (array_agg(m.uf order by m.ult_compra desc nulls last, m.cont asc nulls last, m.cod_cliente))[1] uf,
           (array_agg(m.potencial order by m.ult_compra desc nulls last, m.cont asc nulls last, m.cod_cliente))[1] pot,
           (array_agg(m.orc_aberto order by m.orc_dia desc nulls last) filter (where m.orc_numero is not null))[1] oval,
           (array_agg(m.orc_numero order by m.orc_dia desc nulls last) filter (where m.orc_numero is not null))[1] onum,
           (array_agg(m.orc_dia order by m.orc_dia desc nulls last) filter (where m.orc_numero is not null))[1] odia
    from public.carteira_truck m where m.grupo_cod = p_grupo
  ) x
  where g.cod_cliente = p_grupo and g.cod_cliente < 0;
end $$;
revoke execute on function public.carteira_truck_grupo_calc(bigint) from public, anon, authenticated;

-- Grupo do vendedor (o vendedor: a própria carteira; a Bel e o admin: de qualquer vendedor)
create or replace function public.carteira_truck_grupo_pegar(p_grupo bigint)
returns public.carteira_truck language plpgsql stable security definer set search_path = public as $$
declare g public.carteira_truck;
begin
  select * into g from public.carteira_truck where cod_cliente = p_grupo and cod_cliente < 0 and na_carteira;
  if not found then raise exception 'grupo não encontrado'; end if;
  if not (public.ve_carteira_truck_tudo() or g.vendedor_cod = public.meu_cod_truck()) then raise exception 'sem permissão para este grupo'; end if;
  return g;
end $$;
revoke execute on function public.carteira_truck_grupo_pegar(bigint) from public, anon, authenticated;

create or replace function public.carteira_truck_grupo_criar(p_nome text, p_vendedor text default null)
returns public.carteira_truck language plpgsql security definer set search_path = public as $$
declare
  g public.carteira_truck;
  v text;
  nm text := regexp_replace(btrim(coalesce(p_nome, '')), '\s+', ' ', 'g');
  quem text;
begin
  v := case when public.ve_carteira_truck_tudo() then coalesce(nullif(btrim(coalesce(p_vendedor, '')), ''), public.meu_cod_truck())
            else public.meu_cod_truck() end;
  if v is null then raise exception 'escolha o vendedor do grupo'; end if;
  if not exists (select 1 from public.carteira_truck_vendedores where cod = v) then raise exception 'vendedor do Truck não encontrado'; end if;
  if length(nm) < 2 then raise exception 'escreva o nome do grupo'; end if;
  if length(nm) > 80 then raise exception 'nome do grupo muito grande (até 80 letras)'; end if;
  if exists (select 1 from public.carteira_truck where cod_cliente < 0 and na_carteira and vendedor_cod = v and lower(nome) = lower(nm)) then
    raise exception 'já existe um grupo com esse nome';
  end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  insert into public.carteira_truck (cod_cliente, nome, vendedor_cod, status, na_carteira)
  values (-nextval('public.carteira_truck_grupo_seq'), nm, v, 'pendente', true) returning * into g;
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, texto)
  values (g.cod_cliente, auth.uid(), quem, 'grupo', 'Grupo criado: ' || nm);
  return g;
end $$;
revoke execute on function public.carteira_truck_grupo_criar(text, text) from public, anon;
grant execute on function public.carteira_truck_grupo_criar(text, text) to authenticated;

create or replace function public.carteira_truck_grupo_add(p_grupo bigint, p_cod bigint)
returns public.carteira_truck language plpgsql security definer set search_path = public as $$
declare g public.carteira_truck; c public.carteira_truck; outro text; quem text;
begin
  g := public.carteira_truck_grupo_pegar(p_grupo);
  select * into c from public.carteira_truck where cod_cliente = p_cod and cod_cliente > 0 for update;   -- 2 cliques ao mesmo tempo: um espera o outro
  if not found or not c.na_carteira or c.retirado_de is not distinct from c.vendedor_cod then raise exception 'empresa não está na carteira'; end if;
  if c.vendedor_cod is distinct from g.vendedor_cod then raise exception 'só empresas da carteira do mesmo vendedor do grupo'; end if;
  if c.grupo_cod = p_grupo then return g; end if;
  if c.grupo_cod is not null then
    select nome into outro from public.carteira_truck where cod_cliente = c.grupo_cod;
    raise exception 'Esta empresa já está no grupo %', coalesce(outro, '');
  end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_truck set grupo_cod = p_grupo where cod_cliente = p_cod;
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, texto) values
    (p_grupo, auth.uid(), quem, 'grupo', 'Empresa entrou no grupo: ' || coalesce(c.nome, c.fantasia, '') || ' (cód. ' || p_cod || ')'),
    (p_cod, auth.uid(), quem, 'grupo', 'Entrou no grupo ' || g.nome);
  perform public.carteira_truck_grupo_calc(p_grupo);
  select * into g from public.carteira_truck where cod_cliente = p_grupo;
  return g;
end $$;
revoke execute on function public.carteira_truck_grupo_add(bigint, bigint) from public, anon;
grant execute on function public.carteira_truck_grupo_add(bigint, bigint) to authenticated;

create or replace function public.carteira_truck_grupo_tirar(p_grupo bigint, p_cod bigint)
returns public.carteira_truck language plpgsql security definer set search_path = public as $$
declare g public.carteira_truck; c public.carteira_truck; quem text;
begin
  g := public.carteira_truck_grupo_pegar(p_grupo);
  select * into c from public.carteira_truck where cod_cliente = p_cod and grupo_cod = p_grupo;
  if not found then return g; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_truck set grupo_cod = null where cod_cliente = p_cod;
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, texto) values
    (p_grupo, auth.uid(), quem, 'grupo', 'Empresa saiu do grupo: ' || coalesce(c.nome, c.fantasia, '') || ' (cód. ' || p_cod || ')'),
    (p_cod, auth.uid(), quem, 'grupo', 'Saiu do grupo ' || g.nome);
  perform public.carteira_truck_grupo_calc(p_grupo);
  select * into g from public.carteira_truck where cod_cliente = p_grupo;
  return g;
end $$;
revoke execute on function public.carteira_truck_grupo_tirar(bigint, bigint) from public, anon;
grant execute on function public.carteira_truck_grupo_tirar(bigint, bigint) to authenticated;

create or replace function public.carteira_truck_grupo_renomear(p_grupo bigint, p_nome text)
returns public.carteira_truck language plpgsql security definer set search_path = public as $$
declare g public.carteira_truck; nm text := regexp_replace(btrim(coalesce(p_nome, '')), '\s+', ' ', 'g'); quem text;
begin
  g := public.carteira_truck_grupo_pegar(p_grupo);
  if length(nm) < 2 then raise exception 'escreva o nome do grupo'; end if;
  if length(nm) > 80 then raise exception 'nome do grupo muito grande (até 80 letras)'; end if;
  if nm = g.nome then return g; end if;
  if exists (select 1 from public.carteira_truck where cod_cliente < 0 and na_carteira and vendedor_cod = g.vendedor_cod
             and lower(nome) = lower(nm) and cod_cliente <> p_grupo) then raise exception 'já existe um grupo com esse nome'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_truck set nome = nm where cod_cliente = p_grupo returning * into g;
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, texto)
  values (p_grupo, auth.uid(), quem, 'grupo', 'Grupo renomeado para ' || nm);
  return g;
end $$;
revoke execute on function public.carteira_truck_grupo_renomear(bigint, text) from public, anon;
grant execute on function public.carteira_truck_grupo_renomear(bigint, text) to authenticated;

-- Apagar o grupo: as empresas voltam a aparecer sozinhas; o histórico do grupo fica guardado
create or replace function public.carteira_truck_grupo_apagar(p_grupo bigint)
returns integer language plpgsql security definer set search_path = public as $$
declare g public.carteira_truck; n integer; quem text;
begin
  g := public.carteira_truck_grupo_pegar(p_grupo);
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, texto)
  select cod_cliente, auth.uid(), quem, 'grupo', 'Saiu do grupo ' || g.nome || ' (grupo apagado)' from public.carteira_truck where grupo_cod = p_grupo;
  update public.carteira_truck set grupo_cod = null where grupo_cod = p_grupo;
  get diagnostics n = row_count;
  update public.carteira_truck set na_carteira = false, status = 'pendente', agendado_para = null where cod_cliente = p_grupo;
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, texto)
  values (p_grupo, auth.uid(), quem, 'grupo', 'Grupo apagado (' || n || ' empresa(s) voltaram a aparecer sozinhas)');
  return n;
end $$;
revoke execute on function public.carteira_truck_grupo_apagar(bigint) from public, anon;
grant execute on function public.carteira_truck_grupo_apagar(bigint) to authenticated;

-- ---------- 5. Tirar da carteira ----------
create table if not exists public.carteira_truck_retiradas (
  id              bigserial primary key,
  cod_cliente     bigint not null,
  vendedor_cod    text not null,
  cliente_nome    text,
  motivo          text not null,
  pedido_por      uuid,
  pedido_por_nome text,
  pedido_em       timestamptz not null default now(),
  situacao        text not null default 'aguardando' check (situacao in ('aguardando', 'concluido', 'recusado')),
  resposta        text,
  resp_por        uuid,
  resp_por_nome   text,
  resp_em         timestamptz,
  visto_vendedor  boolean not null default false,
  movere          text check (movere in ('ok', 'nao_saiu')),   -- robô: conferido no Movere depois da Bel concluir
  movere_em       timestamptz
);
create unique index if not exists carteira_truck_retiradas_um_por_vez on public.carteira_truck_retiradas (cod_cliente) where situacao = 'aguardando';
create index if not exists carteira_truck_retiradas_vend_idx on public.carteira_truck_retiradas (vendedor_cod, pedido_em);
alter table public.carteira_truck_retiradas enable row level security;
drop policy if exists "carteira_truck_retiradas: le" on public.carteira_truck_retiradas;
create policy "carteira_truck_retiradas: le" on public.carteira_truck_retiradas for select to authenticated
  using ((select public.ve_carteira_truck_tudo()) or vendedor_cod = (select public.meu_cod_truck()));
grant select on public.carteira_truck_retiradas to authenticated;

create or replace function public.carteira_truck_retirar_pedir(p_cod bigint, p_motivo text)
returns bigint language plpgsql security definer set search_path = public as $$
declare c public.carteira_truck; quem text; mot text := btrim(coalesce(p_motivo, '')); novo bigint;
begin
  select * into c from public.carteira_truck where cod_cliente = p_cod and cod_cliente > 0;
  if not found or not c.na_carteira or c.retirado_de is not distinct from c.vendedor_cod then raise exception 'cliente não está na carteira'; end if;
  if not (public.ve_carteira_truck_tudo() or c.vendedor_cod = public.meu_cod_truck()) then raise exception 'sem permissão para este cliente'; end if;
  if length(mot) < 3 then raise exception 'escreva o motivo para tirar da carteira'; end if;
  if exists (select 1 from public.carteira_truck_retiradas where cod_cliente = p_cod and situacao = 'aguardando') then
    raise exception 'já existe um pedido deste cliente esperando a resposta';
  end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  insert into public.carteira_truck_retiradas (cod_cliente, vendedor_cod, cliente_nome, motivo, pedido_por, pedido_por_nome)
  values (p_cod, c.vendedor_cod, coalesce(c.nome, c.fantasia), left(mot, 1000), auth.uid(), quem) returning id into novo;
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, texto)
  values (p_cod, auth.uid(), quem, 'retirada', 'Pediu para tirar da carteira: ' || left(mot, 1000));
  return novo;
end $$;
revoke execute on function public.carteira_truck_retirar_pedir(bigint, text) from public, anon;
grant execute on function public.carteira_truck_retirar_pedir(bigint, text) to authenticated;

-- Só a Bel (gerente do Truck) e o admin. Concluir = já tirou no Movere: o cliente sai da lista na hora.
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
  if p_concluir then
    select * into c from public.carteira_truck where cod_cliente = r.cod_cliente;
    if c.grupo_cod is not null then
      insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, texto)
      values (c.grupo_cod, auth.uid(), quem, 'grupo', 'Empresa saiu do grupo: ' || coalesce(c.nome, c.fantasia, '') || ' (cód. ' || c.cod_cliente || ', tirada da carteira)');
    end if;
    update public.carteira_truck set retirado_de = r.vendedor_cod, retirado_em = now(), grupo_cod = null where cod_cliente = r.cod_cliente;
    if c.grupo_cod is not null then perform public.carteira_truck_grupo_calc(c.grupo_cod); end if;
  end if;
  insert into public.carteira_truck_hist (cod_cliente, por, por_nome, tipo, texto)
  values (r.cod_cliente, auth.uid(), quem, 'retirada',
          case when p_concluir then 'Tirado da carteira (pedido de ' || coalesce(r.pedido_por_nome, '') || ')' || coalesce(': ' || txt, '')
               else 'Pedido para tirar da carteira recusado: ' || txt end);
  return r;
end $$;
revoke execute on function public.carteira_truck_retirar_responder(bigint, boolean, text) from public, anon;
grant execute on function public.carteira_truck_retirar_responder(bigint, boolean, text) to authenticated;

-- O vendedor viu as respostas (a bolinha do botão some)
create or replace function public.carteira_truck_retirar_visto()
returns integer language plpgsql security definer set search_path = public as $$
declare n integer;
begin
  update public.carteira_truck_retiradas set visto_vendedor = true
   where vendedor_cod = public.meu_cod_truck() and situacao <> 'aguardando' and not visto_vendedor;
  get diagnostics n = row_count;
  return n;
end $$;
revoke execute on function public.carteira_truck_retirar_visto() from public, anon;
grant execute on function public.carteira_truck_retirar_visto() to authenticated;

-- ---------- Recálculo do robô (o do SQL 74 + os grupos) ----------
create or replace function public.carteira_truck_recalcular(p_hoje date, p_12_meses boolean)
returns integer language plpgsql security definer set search_path = public as $$
declare n integer; r record;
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
    update public.carteira_truck set cont = 12
     where cod_cliente > 0 and ult_compra is null and cont_base_mes is null and coalesce(cont, -1) <> 12;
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
  where c.status <> 'comprou' and c.dist_dia is not null and c.ult_compra >= c.dist_dia;
  return n;
end $$;
revoke execute on function public.carteira_truck_recalcular(date, boolean) from public, anon, authenticated;

notify pgrst, 'reload schema';

select 'ok' as carteira_truck_85,
       (select count(*) from public.carteira_truck where cod_cliente > 0 and na_carteira and status = 'aguardando_wa') as status_aguardando_whatsapp,
       (select count(*) from public.carteira_truck where cod_cliente > 0 and na_carteira and status = 'retornar') as status_retornar_depois,
       (select count(*) from public.carteira_truck where cod_cliente < 0 and na_carteira) as grupos,
       (select count(*) from public.carteira_truck_retiradas where situacao = 'aguardando') as pedidos_esperando;
