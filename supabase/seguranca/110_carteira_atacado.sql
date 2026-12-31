-- ════════════════════════════════════════════════════════════════════════
-- 110 · CARTEIRA ATACADO 2.0 (TI, 30/12/2026)
-- Sistema NOVO e separado, com a mesma ideia da Carteira de Clientes 2.0 (Truck). Não mexe em nenhuma tabela do Truck.
-- Cria as tabelas carteira_atacado*, as regras de quem vê o quê, as funções da tela e do robô, as 6 vendedoras e as metas.
-- Quem vê: vendedora (perfis.cod_atacado = o código dela no Movere) só os clientes dela; supervisor (função
--          'gerente_carteira_atacado', escolhida no 🔐 Acessos) e o admin veem tudo.
-- Só 2 coisas usadas por outros sistemas mudam, e só acrescentando: a coluna nova perfis.cod_atacado e a função
--          admin_salvar_perfil (🔐 Acessos), que passa a aceitar essa coluna.
-- Rodar ANTES de publicar. Pode rodar mais de uma vez (não apaga nada).
-- ════════════════════════════════════════════════════════════════════════
alter table public.perfis add column if not exists cod_atacado text;


-- A carteira: um cliente por linha (código negativo = grupo de empresas)
create table if not exists public.carteira_atacado (
    cod_cliente bigint NOT NULL,
    nome text,
    fantasia text,
    celular text,
    telefone text,
    cidade text,
    uf text,
    limite numeric,
    limite_disp numeric,
    situacao_credito text,
    vendedor_cod text,
    ult_compra date,
    ult_compra_valor numeric,
    cont integer,
    orc_aberto numeric,
    orc_numero text,
    orc_dia date,
    status text DEFAULT 'pendente' NOT NULL,
    agendado_para date,
    anotacao text,
    dist_dia date,
    ult_mov timestamptz,
    na_carteira boolean DEFAULT true NOT NULL,
    criado_em timestamptz DEFAULT now() NOT NULL,
    atualizado_em timestamptz DEFAULT now() NOT NULL,
    motivo_perda text,
    cont_base_mes date,
    dist_tipo text,
    grupo_cod bigint,
    retirado_de text,
    retirado_em timestamptz,
    fora_mes date,
    primary key (cod_cliente)
);

-- As vendedoras do Atacado (Vendedor 1 no Movere)
create table if not exists public.carteira_atacado_vendedores (
    cod text NOT NULL,
    nome text NOT NULL,
    apelido text,
    loja text,
    ativo boolean DEFAULT true NOT NULL,
    atualizado_em timestamptz DEFAULT now() NOT NULL,
    primary key (cod)
);

-- Histórico do cliente (só acrescenta)
create table if not exists public.carteira_atacado_hist (
    id bigserial NOT NULL,
    cod_cliente bigint NOT NULL,
    em timestamptz DEFAULT now() NOT NULL,
    por uuid,
    por_nome text,
    tipo text NOT NULL,
    status text,
    texto text,
    dados jsonb,
    primary key (id)
);

-- Controle do robô. Sem regra de acesso: só a chave de serviço
create table if not exists public.carteira_atacado_estado (
    chave text NOT NULL,
    valor jsonb,
    atualizado_em timestamptz DEFAULT now() NOT NULL,
    primary key (chave)
);

-- Notas de venda dos clientes da carteira (qualquer vendedor, qualquer loja)
create table if not exists public.carteira_atacado_compras (
    loja text NOT NULL,
    nota text NOT NULL,
    loja_nome text,
    cod_cliente bigint NOT NULL,
    dia date NOT NULL,
    valor numeric,
    itens jsonb,
    vendedor_cod text,
    primary key (loja, nota)
);

-- Faturamento no mês: notas que a vendedora emitiu, menos as devoluções
create table if not exists public.carteira_atacado_vendas (
    loja text NOT NULL,
    nota text NOT NULL,
    loja_nome text,
    vendedor_cod text NOT NULL,
    dia date NOT NULL,
    tipo text DEFAULT 'venda' NOT NULL,
    valor numeric DEFAULT 0 NOT NULL,
    atualizado_em timestamptz DEFAULT now() NOT NULL,
    primary key (loja, nota)
);

-- Orçamentos do Movere
create table if not exists public.carteira_atacado_orcamentos (
    numero text NOT NULL,
    cod_cliente bigint NOT NULL,
    loja text,
    loja_nome text,
    dia date,
    criado_em timestamptz,
    valor numeric,
    situacao text DEFAULT 'aberto' NOT NULL,
    vendedor text,
    pagamento jsonb,
    itens jsonb,
    atualizado_em timestamptz DEFAULT now() NOT NULL,
    vendedor_cod text,
    venda_os text,
    venda_em timestamptz,
    venda_de text,
    primary key (numero)
);

-- Orçamentos sem o cadastro da empresa (só contagem)
create table if not exists public.carteira_atacado_avulsas (
    numero text NOT NULL,
    vendedor_cod text NOT NULL,
    loja text,
    loja_nome text,
    dia date NOT NULL,
    criado_em timestamptz,
    valor numeric,
    atualizado_em timestamptz DEFAULT now() NOT NULL,
    aberta boolean DEFAULT true NOT NULL,
    primary key (numero)
);

-- Metas do mês e dias que não contam ('feriado_DD')
create table if not exists public.carteira_atacado_metas (
    mes text NOT NULL,
    vendedor_cod text NOT NULL,
    meta numeric NOT NULL,
    atualizado_em timestamptz DEFAULT now() NOT NULL,
    atualizado_por uuid DEFAULT auth.uid(),
    CONSTRAINT carteira_atacado_metas_mes_check CHECK ((mes ~ '^\d{4}-\d{2}$')),
    CONSTRAINT carteira_atacado_metas_meta_check CHECK ((meta >= (0))),
    primary key (mes, vendedor_cod)
);

-- Pneus do cliente
create table if not exists public.carteira_atacado_pneus (
    cod_cliente bigint NOT NULL,
    medida text NOT NULL,
    fonte text DEFAULT 'vendedor' NOT NULL,
    por uuid,
    por_nome text,
    criado_em timestamptz DEFAULT now() NOT NULL,
    primary key (cod_cliente, medida)
);

-- Modelos de pneus (opções da janela)
create table if not exists public.carteira_atacado_pneus_modelos (
    medida text NOT NULL,
    por uuid,
    por_nome text,
    criado_em timestamptz DEFAULT now() NOT NULL,
    primary key (medida)
);

-- Pedidos para tirar da carteira
create table if not exists public.carteira_atacado_retiradas (
    id bigserial NOT NULL,
    cod_cliente bigint NOT NULL,
    vendedor_cod text NOT NULL,
    cliente_nome text,
    motivo text NOT NULL,
    pedido_por uuid,
    pedido_por_nome text,
    pedido_em timestamptz DEFAULT now() NOT NULL,
    situacao text DEFAULT 'aguardando' NOT NULL,
    resposta text,
    resp_por uuid,
    resp_por_nome text,
    resp_em timestamptz,
    visto_vendedor boolean DEFAULT false NOT NULL,
    movere text,
    movere_em timestamptz,
    prazo_desde timestamptz,
    CONSTRAINT carteira_atacado_retiradas_movere_check CHECK ((movere = ANY (ARRAY['ok', 'nao_saiu']))),
    CONSTRAINT carteira_atacado_retiradas_situacao_check CHECK ((situacao = ANY (ARRAY['aguardando', 'concluido', 'recusado', 'desistido']))),
    primary key (id)
);

-- Avisos: a API e a rotina 718 não batem
create table if not exists public.carteira_atacado_alerta_718 (
    cod_cliente bigint NOT NULL,
    vendedor_cod text,
    cliente_nome text,
    visto_em timestamptz DEFAULT now() NOT NULL,
    ok_em timestamptz,
    ok_por_nome text,
    tipo text DEFAULT 'sem_api' NOT NULL,
    CONSTRAINT carteira_atacado_alerta_718_tipo_ck CHECK ((tipo = ANY (ARRAY['sem_api', 'sem_718']))),
    primary key (cod_cliente)
);

create sequence if not exists public.carteira_atacado_grupo_seq;

create index if not exists carteira_atacado_avulsas_dia_idx on public.carteira_atacado_avulsas (dia, vendedor_cod);

create index if not exists carteira_atacado_compras_cli_idx on public.carteira_atacado_compras (cod_cliente, dia);

create index if not exists carteira_atacado_compras_dia_idx on public.carteira_atacado_compras (dia);

create index if not exists carteira_atacado_dist_idx on public.carteira_atacado (dist_dia);

create index if not exists carteira_atacado_grupo_idx on public.carteira_atacado (grupo_cod) WHERE (grupo_cod IS NOT NULL);

create index if not exists carteira_atacado_hist_cli_idx on public.carteira_atacado_hist (cod_cliente, em);

create index if not exists carteira_atacado_hist_em_idx on public.carteira_atacado_hist (em);

create index if not exists carteira_atacado_orc_cli_idx on public.carteira_atacado_orcamentos (cod_cliente, dia);

create index if not exists carteira_atacado_orc_dia_idx on public.carteira_atacado_orcamentos (dia);

create index if not exists carteira_atacado_pneus_med_idx on public.carteira_atacado_pneus (medida);

create unique index if not exists carteira_atacado_retiradas_um_por_vez on public.carteira_atacado_retiradas (cod_cliente) WHERE (situacao = 'aguardando');

create index if not exists carteira_atacado_retiradas_vend_idx on public.carteira_atacado_retiradas (vendedor_cod, pedido_em);

create index if not exists carteira_atacado_vendas_dia_idx on public.carteira_atacado_vendas (dia, vendedor_cod);

create index if not exists carteira_atacado_vendedor_idx on public.carteira_atacado (vendedor_cod);

-- ── Quem vê o quê ──
CREATE OR REPLACE FUNCTION public.ve_carteira_atacado_tudo()
 RETURNS boolean
 LANGUAGE sql
 STABLE SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
  select exists (select 1 from public.perfis where id = auth.uid() and ativo
                 and ('admin' = any(funcoes) or 'gerente_carteira_atacado' = any(funcoes)));
$function$;

CREATE OR REPLACE FUNCTION public.meu_cod_atacado()
 RETURNS text
 LANGUAGE sql
 STABLE SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
  select nullif(btrim(cod_atacado), '') from public.perfis where id = auth.uid() and ativo;
$function$;

CREATE OR REPLACE FUNCTION public.atacado_norm_medida(t text)
 RETURNS text
 LANGUAGE sql
 IMMUTABLE
AS $function$
  select btrim(regexp_replace(replace(upper(coalesce(t, '')), ',', '.'), '\s+', ' ', 'g'));
$function$;

alter table public.carteira_atacado enable row level security;
alter table public.carteira_atacado_vendedores enable row level security;
alter table public.carteira_atacado_hist enable row level security;
alter table public.carteira_atacado_estado enable row level security;
alter table public.carteira_atacado_compras enable row level security;
alter table public.carteira_atacado_vendas enable row level security;
alter table public.carteira_atacado_orcamentos enable row level security;
alter table public.carteira_atacado_avulsas enable row level security;
alter table public.carteira_atacado_metas enable row level security;
alter table public.carteira_atacado_pneus enable row level security;
alter table public.carteira_atacado_pneus_modelos enable row level security;
alter table public.carteira_atacado_retiradas enable row level security;
alter table public.carteira_atacado_alerta_718 enable row level security;
drop policy if exists "carteira_atacado: le" on public.carteira_atacado;
create policy "carteira_atacado: le" on public.carteira_atacado FOR SELECT TO authenticated USING (((select public.ve_carteira_atacado_tudo()) OR ((vendedor_cod = (select public.meu_cod_atacado())) AND na_carteira)));
drop policy if exists "carteira_atacado_alerta_718: le" on public.carteira_atacado_alerta_718;
create policy "carteira_atacado_alerta_718: le" on public.carteira_atacado_alerta_718 FOR SELECT TO authenticated USING ((select public.ve_carteira_atacado_tudo()));
drop policy if exists "carteira_atacado_avulsas: le" on public.carteira_atacado_avulsas;
create policy "carteira_atacado_avulsas: le" on public.carteira_atacado_avulsas FOR SELECT TO authenticated USING (((select public.ve_carteira_atacado_tudo()) OR (vendedor_cod = (select public.meu_cod_atacado()))));
drop policy if exists "carteira_atacado_compras: le" on public.carteira_atacado_compras;
create policy "carteira_atacado_compras: le" on public.carteira_atacado_compras FOR SELECT TO authenticated USING (((select public.ve_carteira_atacado_tudo()) OR (EXISTS ( SELECT 1
   FROM public.carteira_atacado c
  WHERE ((c.cod_cliente = carteira_atacado_compras.cod_cliente) AND (c.vendedor_cod = (select public.meu_cod_atacado())) AND c.na_carteira)))));
drop policy if exists "carteira_atacado_hist: le" on public.carteira_atacado_hist;
create policy "carteira_atacado_hist: le" on public.carteira_atacado_hist FOR SELECT TO authenticated USING (((select public.ve_carteira_atacado_tudo()) OR (EXISTS ( SELECT 1
   FROM public.carteira_atacado c
  WHERE ((c.cod_cliente = carteira_atacado_hist.cod_cliente) AND (c.vendedor_cod = (select public.meu_cod_atacado())) AND c.na_carteira)))));
drop policy if exists "carteira_atacado_metas: gerente muda" on public.carteira_atacado_metas;
create policy "carteira_atacado_metas: gerente muda" on public.carteira_atacado_metas TO authenticated USING ((select public.ve_carteira_atacado_tudo())) WITH CHECK ((select public.ve_carteira_atacado_tudo()));
drop policy if exists "carteira_atacado_metas: le" on public.carteira_atacado_metas;
create policy "carteira_atacado_metas: le" on public.carteira_atacado_metas FOR SELECT TO authenticated USING (((select public.ve_carteira_atacado_tudo()) OR (vendedor_cod = (select public.meu_cod_atacado())) OR (vendedor_cod ~ '^feriado_\d{2}$')));
drop policy if exists "carteira_atacado_orcamentos: le" on public.carteira_atacado_orcamentos;
create policy "carteira_atacado_orcamentos: le" on public.carteira_atacado_orcamentos FOR SELECT TO authenticated USING (((select public.ve_carteira_atacado_tudo()) OR (EXISTS ( SELECT 1
   FROM public.carteira_atacado c
  WHERE ((c.cod_cliente = carteira_atacado_orcamentos.cod_cliente) AND (c.vendedor_cod = (select public.meu_cod_atacado())) AND c.na_carteira)))));
drop policy if exists "carteira_atacado_pneus: le" on public.carteira_atacado_pneus;
create policy "carteira_atacado_pneus: le" on public.carteira_atacado_pneus FOR SELECT TO authenticated USING (((select public.ve_carteira_atacado_tudo()) OR (EXISTS ( SELECT 1
   FROM public.carteira_atacado c
  WHERE ((c.cod_cliente = carteira_atacado_pneus.cod_cliente) AND (c.vendedor_cod = (select public.meu_cod_atacado())) AND c.na_carteira)))));
drop policy if exists "carteira_atacado_pneus_modelos: le" on public.carteira_atacado_pneus_modelos;
create policy "carteira_atacado_pneus_modelos: le" on public.carteira_atacado_pneus_modelos FOR SELECT TO authenticated USING ((select public.ve_carteira_atacado_tudo()) or (select public.meu_cod_atacado()) is not null);
drop policy if exists "carteira_atacado_retiradas: le" on public.carteira_atacado_retiradas;
create policy "carteira_atacado_retiradas: le" on public.carteira_atacado_retiradas FOR SELECT TO authenticated USING (((select public.ve_carteira_atacado_tudo()) OR (vendedor_cod = (select public.meu_cod_atacado()))));
drop policy if exists "carteira_atacado_vendas: le" on public.carteira_atacado_vendas;
create policy "carteira_atacado_vendas: le" on public.carteira_atacado_vendas FOR SELECT TO authenticated USING (((select public.ve_carteira_atacado_tudo()) OR (vendedor_cod = (select public.meu_cod_atacado()))));
drop policy if exists "carteira_atacado_vendedores: admin muda" on public.carteira_atacado_vendedores;
create policy "carteira_atacado_vendedores: admin muda" on public.carteira_atacado_vendedores TO authenticated USING (public.eh_admin()) WITH CHECK (public.eh_admin());
drop policy if exists "carteira_atacado_vendedores: le" on public.carteira_atacado_vendedores;
create policy "carteira_atacado_vendedores: le" on public.carteira_atacado_vendedores FOR SELECT TO authenticated USING (((select public.ve_carteira_atacado_tudo()) OR ((select public.meu_cod_atacado()) IS NOT NULL)));

revoke all on public.carteira_atacado, public.carteira_atacado_vendedores, public.carteira_atacado_hist, public.carteira_atacado_estado, public.carteira_atacado_compras, public.carteira_atacado_vendas, public.carteira_atacado_orcamentos, public.carteira_atacado_avulsas, public.carteira_atacado_metas, public.carteira_atacado_pneus, public.carteira_atacado_pneus_modelos, public.carteira_atacado_retiradas, public.carteira_atacado_alerta_718 from anon, authenticated;
revoke all on sequence public.carteira_atacado_grupo_seq, public.carteira_atacado_hist_id_seq, public.carteira_atacado_retiradas_id_seq from anon, authenticated;
grant select on public.carteira_atacado, public.carteira_atacado_vendedores, public.carteira_atacado_hist, public.carteira_atacado_compras, public.carteira_atacado_vendas, public.carteira_atacado_orcamentos, public.carteira_atacado_avulsas, public.carteira_atacado_metas, public.carteira_atacado_pneus, public.carteira_atacado_pneus_modelos, public.carteira_atacado_retiradas, public.carteira_atacado_alerta_718 to authenticated;
grant insert, update, delete on public.carteira_atacado_metas to authenticated;
grant insert, update, delete on public.carteira_atacado_vendedores to authenticated;   -- a regra só deixa o admin
grant all on public.carteira_atacado, public.carteira_atacado_vendedores, public.carteira_atacado_hist, public.carteira_atacado_estado, public.carteira_atacado_compras, public.carteira_atacado_vendas, public.carteira_atacado_orcamentos, public.carteira_atacado_avulsas, public.carteira_atacado_metas, public.carteira_atacado_pneus, public.carteira_atacado_pneus_modelos, public.carteira_atacado_retiradas, public.carteira_atacado_alerta_718 to service_role;
grant usage, select on sequence public.carteira_atacado_grupo_seq, public.carteira_atacado_hist_id_seq, public.carteira_atacado_retiradas_id_seq to service_role;

-- ── Funções da tela e do robô ──
CREATE OR REPLACE FUNCTION public.carteira_atacado_alerta_718_ok(p_cod bigint)
 RETURNS integer
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare n integer; quem text;
begin
  if not public.ve_carteira_atacado_tudo() then raise exception 'só o supervisor da Carteira Atacado e o admin dispensam este aviso'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_atacado_alerta_718 set ok_em = now(), ok_por_nome = quem where cod_cliente = p_cod and ok_em is null;
  get diagnostics n = row_count;
  return n;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_grupo_add(p_grupo bigint, p_cod bigint)
 RETURNS carteira_atacado
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare g public.carteira_atacado; c public.carteira_atacado; outro text; quem text;
begin
  g := public.carteira_atacado_grupo_pegar(p_grupo);
  select * into c from public.carteira_atacado where cod_cliente = p_cod and cod_cliente > 0 for update;   -- 2 cliques ao mesmo tempo: um espera o outro
  if not found or not c.na_carteira or c.retirado_de is not distinct from c.vendedor_cod then raise exception 'empresa não está na carteira'; end if;
  if c.vendedor_cod is distinct from g.vendedor_cod then raise exception 'só empresas da carteira do mesmo vendedor do grupo'; end if;
  if c.grupo_cod = p_grupo then return g; end if;
  if c.grupo_cod is not null then
    select nome into outro from public.carteira_atacado where cod_cliente = c.grupo_cod;
    raise exception 'Esta empresa já está no grupo %', coalesce(outro, '');
  end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_atacado set grupo_cod = p_grupo where cod_cliente = p_cod;
  insert into public.carteira_atacado_hist (cod_cliente, por, por_nome, tipo, texto) values
    (p_grupo, auth.uid(), quem, 'grupo', 'Empresa entrou no grupo: ' || coalesce(c.nome, c.fantasia, '') || ' (cód. ' || p_cod || ')'),
    (p_cod, auth.uid(), quem, 'grupo', 'Entrou no grupo ' || g.nome);
  perform public.carteira_atacado_grupo_calc(p_grupo);
  select * into g from public.carteira_atacado where cod_cliente = p_grupo;
  return g;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_grupo_apagar(p_grupo bigint)
 RETURNS integer
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare g public.carteira_atacado; n integer; quem text;
begin
  g := public.carteira_atacado_grupo_pegar(p_grupo);
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  insert into public.carteira_atacado_hist (cod_cliente, por, por_nome, tipo, texto)
  select cod_cliente, auth.uid(), quem, 'grupo', 'Saiu do grupo ' || g.nome || ' (grupo apagado)' from public.carteira_atacado where grupo_cod = p_grupo;
  update public.carteira_atacado set grupo_cod = null where grupo_cod = p_grupo;
  get diagnostics n = row_count;
  update public.carteira_atacado set na_carteira = false, status = 'pendente', agendado_para = null where cod_cliente = p_grupo;
  insert into public.carteira_atacado_hist (cod_cliente, por, por_nome, tipo, texto)
  values (p_grupo, auth.uid(), quem, 'grupo', 'Grupo apagado (' || n || ' empresa(s) voltaram a aparecer sozinhas)');
  return n;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_grupo_calc(p_grupo bigint)
 RETURNS void
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
begin
  update public.carteira_atacado g set
    ult_compra       = x.ult,
    ult_compra_valor = x.ultv,
    cont             = x.cont,
    celular          = x.cel,
    telefone         = x.tel,
    cidade           = x.cid,
    uf               = x.uf,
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
           (array_agg(m.orc_aberto order by m.orc_dia desc nulls last) filter (where m.orc_numero is not null))[1] oval,
           (array_agg(m.orc_numero order by m.orc_dia desc nulls last) filter (where m.orc_numero is not null))[1] onum,
           (array_agg(m.orc_dia order by m.orc_dia desc nulls last) filter (where m.orc_numero is not null))[1] odia
    from public.carteira_atacado m where m.grupo_cod = p_grupo
  ) x
  where g.cod_cliente = p_grupo and g.cod_cliente < 0;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_grupo_criar(p_nome text, p_vendedor text DEFAULT NULL::text)
 RETURNS carteira_atacado
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare
  g public.carteira_atacado;
  v text;
  nm text := regexp_replace(btrim(coalesce(p_nome, '')), '\s+', ' ', 'g');
  quem text;
begin
  v := case when public.ve_carteira_atacado_tudo() then coalesce(nullif(btrim(coalesce(p_vendedor, '')), ''), public.meu_cod_atacado())
            else public.meu_cod_atacado() end;
  if v is null then raise exception 'escolha o vendedor do grupo'; end if;
  if not exists (select 1 from public.carteira_atacado_vendedores where cod = v) then raise exception 'vendedor do Atacado não encontrado'; end if;
  if length(nm) < 2 then raise exception 'escreva o nome do grupo'; end if;
  if length(nm) > 80 then raise exception 'nome do grupo muito grande (até 80 letras)'; end if;
  if exists (select 1 from public.carteira_atacado where cod_cliente < 0 and na_carteira and vendedor_cod = v and lower(nome) = lower(nm)) then
    raise exception 'já existe um grupo com esse nome';
  end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  insert into public.carteira_atacado (cod_cliente, nome, vendedor_cod, status, na_carteira)
  values (-nextval('public.carteira_atacado_grupo_seq'), nm, v, 'pendente', true) returning * into g;
  insert into public.carteira_atacado_hist (cod_cliente, por, por_nome, tipo, texto)
  values (g.cod_cliente, auth.uid(), quem, 'grupo', 'Grupo criado: ' || nm);
  return g;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_grupo_pegar(p_grupo bigint)
 RETURNS carteira_atacado
 LANGUAGE plpgsql
 STABLE SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare g public.carteira_atacado;
begin
  select * into g from public.carteira_atacado where cod_cliente = p_grupo and cod_cliente < 0 and na_carteira;
  if not found then raise exception 'grupo não encontrado'; end if;
  if not (public.ve_carteira_atacado_tudo() or g.vendedor_cod = public.meu_cod_atacado()) then raise exception 'sem permissão para este grupo'; end if;
  return g;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_grupo_renomear(p_grupo bigint, p_nome text)
 RETURNS carteira_atacado
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare g public.carteira_atacado; nm text := regexp_replace(btrim(coalesce(p_nome, '')), '\s+', ' ', 'g'); quem text;
begin
  g := public.carteira_atacado_grupo_pegar(p_grupo);
  if length(nm) < 2 then raise exception 'escreva o nome do grupo'; end if;
  if length(nm) > 80 then raise exception 'nome do grupo muito grande (até 80 letras)'; end if;
  if nm = g.nome then return g; end if;
  if exists (select 1 from public.carteira_atacado where cod_cliente < 0 and na_carteira and vendedor_cod = g.vendedor_cod
             and lower(nome) = lower(nm) and cod_cliente <> p_grupo) then raise exception 'já existe um grupo com esse nome'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_atacado set nome = nm where cod_cliente = p_grupo returning * into g;
  insert into public.carteira_atacado_hist (cod_cliente, por, por_nome, tipo, texto)
  values (p_grupo, auth.uid(), quem, 'grupo', 'Grupo renomeado para ' || nm);
  return g;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_grupo_tirar(p_grupo bigint, p_cod bigint)
 RETURNS carteira_atacado
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare g public.carteira_atacado; c public.carteira_atacado; quem text;
begin
  g := public.carteira_atacado_grupo_pegar(p_grupo);
  select * into c from public.carteira_atacado where cod_cliente = p_cod and grupo_cod = p_grupo;
  if not found then return g; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_atacado set grupo_cod = null where cod_cliente = p_cod;
  insert into public.carteira_atacado_hist (cod_cliente, por, por_nome, tipo, texto) values
    (p_grupo, auth.uid(), quem, 'grupo', 'Empresa saiu do grupo: ' || coalesce(c.nome, c.fantasia, '') || ' (cód. ' || p_cod || ')'),
    (p_cod, auth.uid(), quem, 'grupo', 'Saiu do grupo ' || g.nome);
  perform public.carteira_atacado_grupo_calc(p_grupo);
  select * into g from public.carteira_atacado where cod_cliente = p_grupo;
  return g;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_marcar(p_cod bigint, p_status text, p_agendado date DEFAULT NULL::date, p_anotacao text DEFAULT NULL::text, p_motivo text DEFAULT NULL::text)
 RETURNS carteira_atacado
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare
  c public.carteira_atacado;
  quem text;
  txt text := nullif(btrim(coalesce(p_anotacao, '')), '');
  mot text := nullif(btrim(coalesce(p_motivo, '')), '');
begin
  select * into c from public.carteira_atacado where cod_cliente = p_cod;
  if not found then raise exception 'cliente não está na carteira'; end if;
  if not (public.ve_carteira_atacado_tudo() or c.vendedor_cod = public.meu_cod_atacado()) then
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
  update public.carteira_atacado set
    status        = coalesce(p_status, status),
    agendado_para = case when p_status is null then agendado_para when p_status = 'agendou' then p_agendado else null end,
    motivo_perda  = case when p_status is null then motivo_perda when p_status = 'perdido' then left(mot, 120) else null end,
    anotacao      = coalesce(txt, anotacao),
    ult_mov       = now(),
    atualizado_em = now()
  where cod_cliente = p_cod returning * into c;
  insert into public.carteira_atacado_hist (cod_cliente, por, por_nome, tipo, status, texto, dados)
  values (p_cod, auth.uid(), quem, case when p_status is null then 'anotacao' else 'status' end, p_status, left(txt, 2000),
          case when p_status = 'agendou' then jsonb_build_object('agendado_para', p_agendado)
               when p_status = 'perdido' then jsonb_build_object('motivo', left(mot, 120)) end);
  return c;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_medidas()
 RETURNS TABLE(medida text, clientes bigint, pneus numeric)
 LANGUAGE sql
 STABLE
 SET search_path TO 'public'
AS $function$
  select i->>'m', count(distinct co.cod_cliente), sum(coalesce((i->>'q')::numeric, 0))
  from public.carteira_atacado_compras co, jsonb_array_elements(coalesce(co.itens, '[]'::jsonb)) i
  where co.dia >= current_date - 365 and coalesce(i->>'m', '') <> ''
  group by 1 order by 3 desc;
$function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_modelo_tirar(p_medida text)
 RETURNS integer
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare n integer;
begin
  if not public.eh_admin() then raise exception 'só o admin tira um modelo'; end if;
  delete from public.carteira_atacado_pneus_modelos where medida = p_medida;
  get diagnostics n = row_count;
  return n;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_modelos_importar(p_medidas jsonb)
 RETURNS integer
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare n integer; quem text;
begin
  if not public.eh_admin() then raise exception 'só o admin importa os modelos'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  insert into public.carteira_atacado_pneus_modelos (medida, por, por_nome)
  select distinct x.med, auth.uid(), quem
  from (select public.atacado_norm_medida(m #>> '{}') med
        from jsonb_array_elements(coalesce(p_medidas, '[]'::jsonb)) m) x
  where length(x.med) between 3 and 30
  on conflict (medida) do nothing;
  get diagnostics n = row_count;
  return n;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_pneu(p_cod bigint, p_medida text, p_tirar boolean DEFAULT false)
 RETURNS integer
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare c public.carteira_atacado; quem text; med text := public.atacado_norm_medida(p_medida); n integer;
begin
  select * into c from public.carteira_atacado where cod_cliente = p_cod;
  if not found then raise exception 'cliente não está na carteira'; end if;
  if not (public.ve_carteira_atacado_tudo() or c.vendedor_cod = public.meu_cod_atacado()) then
    raise exception 'sem permissão para este cliente';
  end if;
  if length(med) < 3 or length(med) > 30 then raise exception 'medida inválida'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  if p_tirar then
    delete from public.carteira_atacado_pneus where cod_cliente = p_cod and medida = med;
    get diagnostics n = row_count;
    if n = 0 then return 0; end if;
  else
    if (select count(*) from public.carteira_atacado_pneus where cod_cliente = p_cod) >= 10 then raise exception 'no máximo 10 medidas por cliente'; end if;
    insert into public.carteira_atacado_pneus (cod_cliente, medida, fonte, por, por_nome) values (p_cod, med, 'vendedor', auth.uid(), quem)
    on conflict (cod_cliente, medida) do nothing;
    get diagnostics n = row_count;
    if n = 0 then return 0; end if;
  end if;
  insert into public.carteira_atacado_hist (cod_cliente, por, por_nome, tipo, texto, dados)
  values (p_cod, auth.uid(), quem, 'pneu', case when p_tirar then '🛞 Tirou o pneu ' else '🛞 Pneu do cliente: ' end || med,
          jsonb_build_object('medida', med, 'tirou', p_tirar));
  return 1;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_pneus_importar(p_linhas jsonb)
 RETURNS integer
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare n integer; quem text;
begin
  if not public.eh_admin() then raise exception 'só o admin importa a planilha'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  create temp table if not exists _imp_atac (cod bigint, med text) on commit drop;
  truncate _imp_atac;
  insert into _imp_atac
  select distinct x.cod, x.med
  from (select (l->>'cod')::bigint cod, public.atacado_norm_medida(l->>'medida') med
        from jsonb_array_elements(coalesce(p_linhas, '[]'::jsonb)) l where coalesce(l->>'cod', '') ~ '^\d+$') x
  join public.carteira_atacado c on c.cod_cliente = x.cod
  where length(x.med) between 3 and 30;
  insert into public.carteira_atacado_pneus (cod_cliente, medida, fonte, por, por_nome)
  select cod, med, 'planilha', auth.uid(), quem from _imp_atac
  on conflict (cod_cliente, medida) do nothing;
  get diagnostics n = row_count;
  -- o pneu importado no cliente também vira modelo (opção para todos os clientes)
  insert into public.carteira_atacado_pneus_modelos (medida, por, por_nome)
  select distinct med, auth.uid(), quem from _imp_atac
  on conflict (medida) do nothing;
  return n;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_por_medida(p_medida text)
 RETURNS TABLE(cod_cliente bigint, pneus numeric, compras bigint, ult date)
 LANGUAGE sql
 STABLE
 SET search_path TO 'public'
AS $function$
  select co.cod_cliente, sum(coalesce((i->>'q')::numeric, 0)), count(distinct co.nota), max(co.dia)
  from public.carteira_atacado_compras co, jsonb_array_elements(coalesce(co.itens, '[]'::jsonb)) i
  where co.dia >= current_date - 365 and i->>'m' = p_medida
  group by 1 order by 2 desc;
$function$;

create or replace function public.carteira_atacado_recalcular(p_hoje date)
 returns integer language plpgsql security definer set search_path to 'public'
as $function$
declare n integer; r record;
begin
  -- Última compra = a última nota de venda (qualquer item ou serviço) feita pela VENDEDORA DA CARTEIRA: relógio de 25 dias e Positivado
  update public.carteira_atacado c set ult_compra = x.dia, ult_compra_valor = x.valor
  from (select distinct on (co.cod_cliente) co.cod_cliente, co.dia, co.valor
          from public.carteira_atacado_compras co join public.carteira_atacado k on k.cod_cliente = co.cod_cliente
         where co.vendedor_cod = k.vendedor_cod
         order by co.cod_cliente, co.dia desc, co.valor desc) x
  where x.cod_cliente = c.cod_cliente;
  get diagnostics n = row_count;
  update public.carteira_atacado c set ult_compra = null, ult_compra_valor = null
  where c.cod_cliente > 0 and c.ult_compra is not null and not exists (select 1 from public.carteira_atacado_compras co
        where co.cod_cliente = c.cod_cliente and co.vendedor_cod = c.vendedor_cod);
  -- Cont. = meses desde o MAIS RECENTE entre a base da rotina 718 (cont_base_mes) e a última compra na API, com qualquer vendedor da rede.
  -- Sem nenhum dos dois = S/C (Cont. vazio).
  update public.carteira_atacado c set cont = x.cont
  from (select y.cod_cliente, (extract(year from p_hoje)::int - extract(year from y.d)::int) * 12
                              + extract(month from p_hoje)::int - extract(month from y.d)::int cont
          from (select k.cod_cliente, greatest(k.cont_base_mes, (select max(co.dia) from public.carteira_atacado_compras co
                                                                  where co.cod_cliente = k.cod_cliente)) d
                  from public.carteira_atacado k where k.cod_cliente > 0) y) x
  where x.cod_cliente = c.cod_cliente and c.cont is distinct from x.cont;
  -- Orçamento não fechado = o último orçamento aberto do cliente (qualquer loja)
  update public.carteira_atacado c set orc_aberto = o.valor, orc_numero = o.numero, orc_dia = o.dia
  from (select distinct on (cod_cliente) cod_cliente, numero, valor, dia from public.carteira_atacado_orcamentos
        where situacao = 'aberto' order by cod_cliente, dia desc, numero desc) o
  where o.cod_cliente = c.cod_cliente and (c.orc_numero is distinct from o.numero or c.orc_aberto is distinct from o.valor);
  update public.carteira_atacado c set orc_aberto = null, orc_numero = null, orc_dia = null
  where c.cod_cliente > 0 and c.orc_numero is not null and not exists (select 1 from public.carteira_atacado_orcamentos o
        where o.cod_cliente = c.cod_cliente and o.situacao = 'aberto');
  -- Orçamento e compra deste mês contam como movimentação
  update public.carteira_atacado c set ult_mov = o.em
  from (select cod_cliente, max(coalesce(criado_em, dia::timestamptz)) em from public.carteira_atacado_orcamentos
        where dia >= date_trunc('month', p_hoje)::date group by 1) o
  where o.cod_cliente = c.cod_cliente and (c.ult_mov is null or c.ult_mov < o.em);
  update public.carteira_atacado c set ult_mov = x.em
  from (select cod_cliente, max(dia)::timestamptz + interval '12 hours' em from public.carteira_atacado_compras
        where dia >= date_trunc('month', p_hoje)::date group by 1) x
  where x.cod_cliente = c.cod_cliente and (c.ult_mov is null or c.ult_mov < x.em);
  -- Grupos: sai do grupo a empresa que saiu da carteira ou mudou de vendedora
  for r in select m.cod_cliente, m.nome, m.fantasia, m.grupo_cod
             from public.carteira_atacado m join public.carteira_atacado g on g.cod_cliente = m.grupo_cod
            where not m.na_carteira or m.vendedor_cod is distinct from g.vendedor_cod or m.retirado_de is not distinct from m.vendedor_cod
               or not g.na_carteira loop
    update public.carteira_atacado set grupo_cod = null where cod_cliente = r.cod_cliente;
    insert into public.carteira_atacado_hist (cod_cliente, por_nome, tipo, texto)
    values (r.grupo_cod, '🤖 Sistema (Movere)', 'grupo', 'Empresa saiu do grupo: ' || coalesce(r.nome, r.fantasia, '') || ' (cód. ' || r.cod_cliente || ', saiu da carteira)');
  end loop;
  for r in select cod_cliente from public.carteira_atacado where cod_cliente < 0 and na_carteira loop
    perform public.carteira_atacado_grupo_calc(r.cod_cliente);
  end loop;
  -- O status NUNCA muda sozinho: só a vendedora muda
  return n;
end $function$;


-- Item de pneu pela medida no nome: a MESMA regra do Resultado Atacado (eh_pneu do resultados_atacado.py; câmara, protetor e bico não contam)
create or replace function public.carteira_atacado_eh_pneu(d text)
 returns boolean language sql immutable set search_path to 'public'
as $function$
  select coalesce(d, '') !~* '^\s*(CAMARA|CÂMARA|PROTETOR|BICO|VALVULA|VÁLVULA)'
     and (d ~* '\y(LT)?\d{3}/\d{2}\s*Z?R\s*\d{2}([.,]5)?\y'
       or d ~* '\y\d{2}X\d{1,2}[.,]\d{2}\s*R\s*\d{2}\y'
       or d ~* '\y(\d{3,4}|\d{1,2}[.,]\d{2})\s*[-R]\s*(15|16|17|20|22|24)\y'
       or d ~* '\y\d{1,2}[.,]\d{1,2}\s*-\s*(24|25|26|28|30|32|34|36|38|42)\y');
$function$;

-- Faturamento e pneus dos 3 meses (só as vendas da dona da carteira) + orçamentos de 30 dias, por cliente
drop function if exists public.carteira_atacado_resumo(date);
create function public.carteira_atacado_resumo(p_hoje date)
 returns table(cod_cliente bigint, fat_m0 numeric, fat_m1 numeric, fat_m2 numeric, orc30_valor numeric, orc30_qtd bigint,
               pn_m0 numeric, pn_m1 numeric, pn_m2 numeric)
 language sql stable set search_path to 'public'
as $function$
  with m as (select date_trunc('month', p_hoje)::date m0),
  n as (
    select co.cod_cliente, co.dia, co.valor, m.m0,
           (select sum((i->>'q')::numeric) from jsonb_array_elements(coalesce(co.itens, '[]'::jsonb)) i
             where public.carteira_atacado_eh_pneu(i->>'d')) pn
    from public.carteira_atacado_compras co
    join public.carteira_atacado c on c.cod_cliente = co.cod_cliente and co.vendedor_cod = c.vendedor_cod   -- só a dona da carteira
    cross join m
    where co.dia >= (m.m0 - interval '2 month')::date and co.dia <= p_hoje),
  f as (
    select n.cod_cliente,
           sum(n.valor) filter (where n.dia >= n.m0) f0,
           sum(n.valor) filter (where n.dia >= (n.m0 - interval '1 month')::date and n.dia < n.m0) f1,
           sum(n.valor) filter (where n.dia < (n.m0 - interval '1 month')::date) f2,
           sum(n.pn) filter (where n.dia >= n.m0) p0,
           sum(n.pn) filter (where n.dia >= (n.m0 - interval '1 month')::date and n.dia < n.m0) p1,
           sum(n.pn) filter (where n.dia < (n.m0 - interval '1 month')::date) p2
    from n group by n.cod_cliente),
  o as (
    select ob.cod_cliente, sum(ob.valor) v, count(*) q
    from public.carteira_atacado_orcamentos ob
    where ob.dia > p_hoje - 30 and ob.dia <= p_hoje
    group by ob.cod_cliente)
  select coalesce(f.cod_cliente, o.cod_cliente), f.f0, f.f1, f.f2, o.v, o.q,
         case when f.f0 is not null then coalesce(f.p0, 0) end, case when f.f1 is not null then coalesce(f.p1, 0) end,
         case when f.f2 is not null then coalesce(f.p2, 0) end
  from f full join o on o.cod_cliente = f.cod_cliente
  order by 1;
$function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_retirar_decidir(p_id bigint, p_continuar boolean)
 RETURNS carteira_atacado_retiradas
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare r public.carteira_atacado_retiradas; quem text;
begin
  if not public.ve_carteira_atacado_tudo() then raise exception 'só o supervisor da Carteira Atacado decide'; end if;
  select * into r from public.carteira_atacado_retiradas where id = p_id for update;
  if not found then raise exception 'pedido não encontrado'; end if;
  if r.situacao <> 'concluido' or coalesce(r.movere, '') = 'ok' then raise exception 'este pedido não está esperando o Movere'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  if p_continuar then
    update public.carteira_atacado_retiradas set movere = null, movere_em = null, prazo_desde = now() where id = p_id returning * into r;
    insert into public.carteira_atacado_hist (cod_cliente, por, por_nome, tipo, texto)
    values (r.cod_cliente, auth.uid(), quem, 'retirada', 'Tirar da carteira: o supervisor vai continuar (o cliente ainda está com o vendedor no Movere)');
  else
    update public.carteira_atacado_retiradas set situacao = 'desistido', resp_por = auth.uid(), resp_por_nome = quem, visto_vendedor = false
     where id = p_id returning * into r;
    insert into public.carteira_atacado_hist (cod_cliente, por, por_nome, tipo, texto)
    values (r.cod_cliente, auth.uid(), quem, 'retirada', 'Tirar da carteira: o supervisor desistiu; o cliente continua na carteira');
  end if;
  return r;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_retirar_pedir(p_cod bigint, p_motivo text)
 RETURNS bigint
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare c public.carteira_atacado; quem text; mot text := btrim(coalesce(p_motivo, '')); novo bigint;
begin
  select * into c from public.carteira_atacado where cod_cliente = p_cod and cod_cliente > 0;
  if not found or not c.na_carteira or c.retirado_de is not distinct from c.vendedor_cod then raise exception 'cliente não está na carteira'; end if;
  if not (public.ve_carteira_atacado_tudo() or c.vendedor_cod = public.meu_cod_atacado()) then raise exception 'sem permissão para este cliente'; end if;
  if length(mot) < 3 then raise exception 'escreva o motivo para tirar da carteira'; end if;
  if exists (select 1 from public.carteira_atacado_retiradas where cod_cliente = p_cod and situacao = 'aguardando') then
    raise exception 'já existe um pedido deste cliente esperando a resposta';
  end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  insert into public.carteira_atacado_retiradas (cod_cliente, vendedor_cod, cliente_nome, motivo, pedido_por, pedido_por_nome)
  values (p_cod, c.vendedor_cod, coalesce(c.nome, c.fantasia), left(mot, 1000), auth.uid(), quem) returning id into novo;
  insert into public.carteira_atacado_hist (cod_cliente, por, por_nome, tipo, texto)
  values (p_cod, auth.uid(), quem, 'retirada', 'Pediu para tirar da carteira: ' || left(mot, 1000));
  return novo;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_retirar_responder(p_id bigint, p_concluir boolean, p_texto text DEFAULT NULL::text)
 RETURNS carteira_atacado_retiradas
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare r public.carteira_atacado_retiradas; c public.carteira_atacado; quem text; txt text := nullif(btrim(coalesce(p_texto, '')), '');
begin
  if not public.ve_carteira_atacado_tudo() then raise exception 'só o supervisor da Carteira Atacado responde os pedidos'; end if;
  select * into r from public.carteira_atacado_retiradas where id = p_id for update;
  if not found then raise exception 'pedido não encontrado'; end if;
  if r.situacao <> 'aguardando' then raise exception 'este pedido já foi respondido'; end if;
  if not p_concluir and txt is null then raise exception 'escreva o motivo da recusa'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_atacado_retiradas set situacao = case when p_concluir then 'concluido' else 'recusado' end,
         resposta = left(txt, 1000), resp_por = auth.uid(), resp_por_nome = quem, resp_em = now(), visto_vendedor = false
   where id = p_id returning * into r;
  -- TI, 22/12/2026 (SQL 88): o Concluir NÃO tira o cliente da lista; ele só sai quando o robô ler o cadastro do Movere sem ele.
  insert into public.carteira_atacado_hist (cod_cliente, por, por_nome, tipo, texto)
  values (r.cod_cliente, auth.uid(), quem, 'retirada',
          case when p_concluir then 'Tirado no Movere pelo supervisor (pedido de ' || coalesce(r.pedido_por_nome, '') || '); sai da lista quando o robô confirmar' || coalesce(': ' || txt, '')
               else 'Pedido para tirar da carteira recusado: ' || txt end);
  return r;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_retirar_visto()
 RETURNS integer
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare n integer;
begin
  update public.carteira_atacado_retiradas set visto_vendedor = true
   where vendedor_cod = public.meu_cod_atacado() and situacao <> 'aguardando' and not visto_vendedor;
  get diagnostics n = row_count;
  return n;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_retorno(p_cod bigint, p_resultado text, p_texto text, p_nova date DEFAULT NULL::date)
 RETURNS carteira_atacado
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare
  c public.carteira_atacado;
  quem text;
  txt text := nullif(btrim(coalesce(p_texto, '')), '');
  novo text;
begin
  select * into c from public.carteira_atacado where cod_cliente = p_cod;
  if not found then raise exception 'cliente não está na carteira'; end if;
  if not (public.ve_carteira_atacado_tudo() or c.vendedor_cod = public.meu_cod_atacado()) then raise exception 'sem permissão para este cliente'; end if;
  if txt is null then raise exception 'escreva o que aconteceu'; end if;
  novo := case p_resultado when 'comprou' then 'comprou' when 'outro_local' then 'sem_interesse' when 'nao_compareceu' then 'pendente'
                           when 'mudou_data' then 'agendou' when 'negociando' then 'orcamento' end;
  if novo is null then raise exception 'resultado inválido'; end if;
  if p_resultado = 'mudou_data' and (p_nova is null or p_nova < current_date) then raise exception 'escolha a nova data'; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  insert into public.carteira_atacado_hist (cod_cliente, por, por_nome, tipo, status, texto, dados)
  values (p_cod, auth.uid(), quem, 'retorno', novo, txt,
          jsonb_build_object('resultado', p_resultado, 'agendado_era', c.agendado_para, 'nova_data', p_nova));
  update public.carteira_atacado set status = novo, agendado_para = case when novo = 'agendou' then p_nova end,
         anotacao = txt, ult_mov = now(), atualizado_em = now()
   where cod_cliente = p_cod returning * into c;
  return c;
end $function$;

CREATE OR REPLACE FUNCTION public.carteira_atacado_trazer_hoje(p_cod bigint)
 RETURNS carteira_atacado
 LANGUAGE plpgsql
 SECURITY DEFINER
 SET search_path TO 'public'
AS $function$
declare c public.carteira_atacado; quem text; hoje date := (now() at time zone 'America/Porto_Velho')::date;
begin
  select * into c from public.carteira_atacado where cod_cliente = p_cod;
  if not found then raise exception 'cliente não está na carteira'; end if;
  if not (public.ve_carteira_atacado_tudo() or c.vendedor_cod = public.meu_cod_atacado()) then
    raise exception 'sem permissão para este cliente';
  end if;
  if c.dist_dia = hoje then return c; end if;
  select coalesce(nullif(apelido, ''), nome) into quem from public.perfis where id = auth.uid();
  update public.carteira_atacado set
    dist_dia = hoje,
    status = case when status = 'agendou' then status else 'pendente' end,
    atualizado_em = now()
  where cod_cliente = p_cod returning * into c;
  insert into public.carteira_atacado_hist (cod_cliente, por, por_nome, tipo, status, texto)
  values (p_cod, auth.uid(), quem, 'distribuicao', c.status, '📥 Entrou na lista de ' || to_char(hoje, 'DD/MM/YYYY') || ' pela busca 🛞 Medidas');
  return c;
end $function$;

revoke execute on function public.carteira_atacado_alerta_718_ok(bigint) from public, anon;
grant execute on function public.carteira_atacado_alerta_718_ok(bigint) to authenticated;
revoke execute on function public.carteira_atacado_grupo_add(bigint,bigint) from public, anon;
grant execute on function public.carteira_atacado_grupo_add(bigint,bigint) to authenticated;
revoke execute on function public.carteira_atacado_grupo_apagar(bigint) from public, anon;
grant execute on function public.carteira_atacado_grupo_apagar(bigint) to authenticated;
revoke execute on function public.carteira_atacado_grupo_calc(bigint) from public, anon, authenticated;
grant execute on function public.carteira_atacado_grupo_calc(bigint) to service_role;
revoke execute on function public.carteira_atacado_grupo_criar(text,text) from public, anon;
grant execute on function public.carteira_atacado_grupo_criar(text,text) to authenticated;
revoke execute on function public.carteira_atacado_grupo_pegar(bigint) from public, anon, authenticated;
grant execute on function public.carteira_atacado_grupo_pegar(bigint) to service_role;
revoke execute on function public.carteira_atacado_grupo_renomear(bigint,text) from public, anon;
grant execute on function public.carteira_atacado_grupo_renomear(bigint,text) to authenticated;
revoke execute on function public.carteira_atacado_grupo_tirar(bigint,bigint) from public, anon;
grant execute on function public.carteira_atacado_grupo_tirar(bigint,bigint) to authenticated;
revoke execute on function public.carteira_atacado_marcar(bigint,text,date,text,text) from public, anon;
grant execute on function public.carteira_atacado_marcar(bigint,text,date,text,text) to authenticated;
revoke execute on function public.carteira_atacado_medidas() from public, anon;
grant execute on function public.carteira_atacado_medidas() to authenticated;
revoke execute on function public.carteira_atacado_modelo_tirar(text) from public, anon;
grant execute on function public.carteira_atacado_modelo_tirar(text) to authenticated;
revoke execute on function public.carteira_atacado_modelos_importar(jsonb) from public, anon;
grant execute on function public.carteira_atacado_modelos_importar(jsonb) to authenticated;
revoke execute on function public.carteira_atacado_pneu(bigint,text,boolean) from public, anon;
grant execute on function public.carteira_atacado_pneu(bigint,text,boolean) to authenticated;
revoke execute on function public.carteira_atacado_pneus_importar(jsonb) from public, anon;
grant execute on function public.carteira_atacado_pneus_importar(jsonb) to authenticated;
revoke execute on function public.carteira_atacado_por_medida(text) from public, anon;
grant execute on function public.carteira_atacado_por_medida(text) to authenticated;
revoke execute on function public.carteira_atacado_recalcular(date) from public, anon, authenticated;
grant execute on function public.carteira_atacado_recalcular(date) to service_role;
revoke execute on function public.carteira_atacado_resumo(date) from public, anon;
grant execute on function public.carteira_atacado_resumo(date) to authenticated;
revoke execute on function public.carteira_atacado_eh_pneu(text) from public, anon;
grant execute on function public.carteira_atacado_eh_pneu(text) to authenticated;
revoke execute on function public.carteira_atacado_retirar_decidir(bigint,boolean) from public, anon;
grant execute on function public.carteira_atacado_retirar_decidir(bigint,boolean) to authenticated;
revoke execute on function public.carteira_atacado_retirar_pedir(bigint,text) from public, anon;
grant execute on function public.carteira_atacado_retirar_pedir(bigint,text) to authenticated;
revoke execute on function public.carteira_atacado_retirar_responder(bigint,boolean,text) from public, anon;
grant execute on function public.carteira_atacado_retirar_responder(bigint,boolean,text) to authenticated;
revoke execute on function public.carteira_atacado_retirar_visto() from public, anon;
grant execute on function public.carteira_atacado_retirar_visto() to authenticated;
revoke execute on function public.carteira_atacado_retorno(bigint,text,text,date) from public, anon;
grant execute on function public.carteira_atacado_retorno(bigint,text,text,date) to authenticated;
revoke execute on function public.carteira_atacado_trazer_hoje(bigint) from public, anon;
grant execute on function public.carteira_atacado_trazer_hoje(bigint) to authenticated;
revoke execute on function public.meu_cod_atacado() from public, anon;
grant execute on function public.meu_cod_atacado() to authenticated;
revoke execute on function public.atacado_norm_medida(text) from public, anon, authenticated;
grant execute on function public.atacado_norm_medida(text) to service_role;
revoke execute on function public.ve_carteira_atacado_tudo() from public, anon;
grant execute on function public.ve_carteira_atacado_tudo() to authenticated;

-- ── 🔐 Acessos: a função de salvar (SQL 79) passa a aceitar também o código da Carteira Atacado; o resto é igual ──
create or replace function public.admin_salvar_perfil(p_id uuid, p_dados jsonb)
returns void
language plpgsql security definer
set search_path = public
as $$
declare
  d jsonb := coalesce(p_dados, '{}'::jsonb);
begin
  if not public.eh_admin() then
    raise exception 'Só o administrador.' using errcode = '42501';
  end if;
  if d ? 'papel_ligacoes' and d->>'papel_ligacoes' is not null and d->>'papel_ligacoes' not in ('vendedor', 'gerente') then
    raise exception 'Função das Ligações inválida: %', d->>'papel_ligacoes';
  end if;
  if d ? 'artigo' and d->>'artigo' is not null and d->>'artigo' not in ('o', 'a') then
    raise exception '"Aqui é" inválido: use o, a ou em branco.';
  end if;
  if d ? 'funcoes' and jsonb_typeof(d->'funcoes') <> 'array' then
    raise exception 'Níveis inválidos.';
  end if;
  if p_id = auth.uid() and d ? 'funcoes' and not (d->'funcoes' ? 'admin') then
    raise exception 'Você não pode tirar o seu próprio Admin (ficaria sem acesso a esta página).';
  end if;
  if p_id = auth.uid() and d ? 'ativo' and not coalesce((d->>'ativo')::boolean, true) then
    raise exception 'Você não pode desativar o seu próprio acesso.';
  end if;

  update public.perfis set
    nome           = case when d ? 'nome' then coalesce(nullif(btrim(d->>'nome'), ''), nome) else nome end,
    apelido        = case when d ? 'apelido' then nullif(btrim(d->>'apelido'), '') else apelido end,
    ativo          = case when d ? 'ativo' then coalesce((d->>'ativo')::boolean, ativo) else ativo end,
    funcoes        = case when d ? 'funcoes' then array(select distinct jsonb_array_elements_text(d->'funcoes')) else funcoes end,
    papel_ligacoes = case when d ? 'papel_ligacoes' then d->>'papel_ligacoes' else papel_ligacoes end,
    dash_ligacoes  = case when d ? 'dash_ligacoes' then coalesce((d->>'dash_ligacoes')::boolean, false) else dash_ligacoes end,
    loja           = case when d ? 'loja' then nullif(btrim(d->>'loja'), '') else loja end,
    artigo         = case when d ? 'artigo' then d->>'artigo' else artigo end,
    nome_movere    = case when d ? 'nome_movere' then nullif(btrim(d->>'nome_movere'), '') else nome_movere end,
    cod_movere     = case when d ? 'cod_movere' then nullif(btrim(d->>'cod_movere'), '') else cod_movere end,
    cod_atacado    = case when d ? 'cod_atacado' then nullif(btrim(d->>'cod_atacado'), '') else cod_atacado end,
    ferias         = case when d ? 'ferias' then coalesce((d->>'ferias')::boolean, false) else ferias end
  where id = p_id;
  if not found then
    raise exception 'Pessoa não encontrada.';
  end if;
end;
$$;
revoke execute on function public.admin_salvar_perfil(uuid, jsonb) from public, anon;
grant  execute on function public.admin_salvar_perfil(uuid, jsonb) to authenticated;

-- ── As 6 vendedoras do Atacado ──
insert into public.carteira_atacado_vendedores (cod, nome, apelido) values
  ('322540', 'ALYSSANDRA SALES MARINHO', 'Alyssandra'),
  ('309110', 'CAMILA DA SILVA FEITOZA', 'Camila Silva'),
  ('318707', 'CAMILA RAMOS BRILHANTE', 'Camila Ramos'),
  ('303101', 'NAYZA MINELLI PEREIRA OLIVEIRA', 'Nayza'),
  ('291608', 'NIORRANA CARRIÇO GHISLERI', 'Niorrana'),
  ('324865', 'RAFAELA FERNANDES DA SILVA', 'Rafaela')
on conflict (cod) do nothing;

-- ── Metas de dezembro/2026 (as mesmas do Resultado Atacado) e os dias que não contam. Só na 1ª vez; depois é no ✏️ Editar metas ──
do $$
begin
  if not exists (select 1 from public.carteira_atacado_metas) then
    insert into public.carteira_atacado_metas (mes, vendedor_cod, meta) values
      ('2026-12', '322540', 570000), ('2026-12', '309110', 1000000), ('2026-12', '318707', 920000),
      ('2026-12', '303101', 1000000), ('2026-12', '291608', 1040000), ('2026-12', '324865', 470000);
    insert into public.carteira_atacado_metas (mes, vendedor_cod, meta)
      select to_char(mes, 'YYYY-MM'), chave, 0 from public.atacado_metas
       where mes >= date '2026-12-01' and chave ~ '^feriado_\d{2}$'
    on conflict do nothing;
  end if;
end $$;

notify pgrst, 'reload schema';

select 'ok' as carteira_atacado_110,
       (select count(*) from public.carteira_atacado_vendedores) as vendedoras,
       (select count(*) from public.carteira_atacado_metas where vendedor_cod !~ '^feriado') as metas,
       (select count(*) from public.carteira_atacado) as clientes;
