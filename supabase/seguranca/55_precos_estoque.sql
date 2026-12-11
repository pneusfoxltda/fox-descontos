-- 55 · Preços de VAREJO e estoque dos pneus por loja (TI, 09/12/2026: Movere fora do ar, "colocar a medida e aparecer os que temos em
-- estoque por loja", só o preço da tabela VAREJO, a que a equipe do Jonathan e o televendas usam).
-- 10/12/2026: TODOS os produtos (não só pneus), ~180 mil linhas (8 lojas × ~25 mil com estoque ou preço de Varejo).
-- O robô precos_estoque.py guarda uma CÓPIA de hora em hora (API do Movere); a página /precos busca nela. Se o Movere cair,
-- a página continua com a última cópia e mostra a hora dela. NÃO guarda o preço de custo.
-- Quem lê: qualquer pessoa com login ATIVO. Só o robô (chave de serviço) grava. Pode rodar mais de uma vez.

create table if not exists public.precos_estoque (
  loja_cod      text        not null,            -- código do estabelecimento no Movere
  loja          text        not null,            -- MATRIZ, C.AUTO PVH…
  codigo_item   text        not null,            -- código do produto no Movere
  descricao     text        not null,
  medida        text        not null,            -- 185/65R15 (normalizada)
  estoque       numeric     not null default 0,
  preco_varejo  numeric,                         -- tabela 1 VAREJO; vazio = sem preço de Varejo
  atualizado_em timestamptz not null default now(),
  primary key (loja_cod, codigo_item)
);
create index if not exists precos_estoque_medida_idx on public.precos_estoque (medida);
create index if not exists precos_estoque_codigo_idx on public.precos_estoque (codigo_item);
create index if not exists precos_estoque_com_estoque_idx on public.precos_estoque (loja, codigo_item) where estoque > 0;

alter table public.precos_estoque enable row level security;
drop policy if exists "precos_estoque: ler (login ativo)" on public.precos_estoque;
create policy "precos_estoque: ler (login ativo)" on public.precos_estoque
  for select to authenticated using ((select public.perfil_ativo()));
revoke all on public.precos_estoque from anon;
grant select on public.precos_estoque to authenticated;
