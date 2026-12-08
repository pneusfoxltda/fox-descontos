-- 52 · Validação do televendas (TI Fox Pneus, 08/12/2026) · botão "✅ Validação" no painel do televendas, só o admin vê.
-- Duas validações (vendas do Varejo dos últimos 7 dias, todas as lojas, que saíram SEM operador), desde o dia 1º de dois meses atrás:
--   📞 'telefone' · cotação do televendas que não virou venda, pelos 8 últimos dígitos do telefone → a operadora da cotação;
--   🪪 'codigo'   · o mesmo código do cliente já teve venda com operador do televendas → a operadora dessa venda anterior.
-- Venda que já tem operador fica de fora. O robô atualiza a lista; o robô da 348 (quando ligado) marca lançado / erro.
-- Nada de nome nem telefone. Pode rodar mais de uma vez.

create table if not exists public.validacao_televendas (
  loja_cod       text        not null,               -- código do estabelecimento no Movere
  os             text        not null,               -- nº da O.S. (repete entre lojas: a chave é loja + O.S.)
  loja           text,                               -- nome da loja
  nota           text,                               -- nº da nota de venda
  dia            date        not null,               -- dia da venda
  valor          numeric(14,2) not null default 0,
  operador_cod   text        not null,               -- operadora a colocar (a da cotação)
  operador_nome  text,
  cotacao        text,                               -- nº da cotação do televendas
  cotacao_dia    date,
  cotacao_os     text,                               -- nº da cotação que virou esta O.S. (a da loja)
  validacao      text        not null default 'telefone',   -- telefone · codigo · ambos
  ref_os         text,                               -- 🪪 venda anterior com operador: nº da O.S.
  ref_nota       text,                               --    nº da nota
  ref_dia        date,                               --    dia
  ref_loja       text,                               --    loja
  situacao       text        not null default 'pendente',   -- pendente · lancado · resolvido · erro
  tentativas     integer     not null default 0,
  erro           text,                               -- mensagem do último erro do robô da 348
  achado_em      timestamptz not null default now(),
  atualizado_em  timestamptz not null default now(),
  primary key (loja_cod, os)
);
create index if not exists validacao_televendas_dia on public.validacao_televendas (dia);
alter table public.validacao_televendas add column if not exists validacao text not null default 'telefone';
alter table public.validacao_televendas add column if not exists ref_os text;
alter table public.validacao_televendas add column if not exists ref_nota text;
alter table public.validacao_televendas add column if not exists ref_dia date;
alter table public.validacao_televendas add column if not exists ref_loja text;

alter table public.validacao_televendas enable row level security;
drop policy if exists "validacao_televendas: admin lê" on public.validacao_televendas;
create policy "validacao_televendas: admin lê" on public.validacao_televendas for select to authenticated using (public.eh_admin());

-- O robô grava a lista do dia. Linha que já existe: atualiza os dados da venda, mas NÃO apaga o que o robô da 348 marcou
-- (lançado / erro / tentativas). Venda que agora tem operador vira "resolvido" (quando não foi o robô que lançou).
create or replace function public.validacao_gravar(p_linhas jsonb, p_resolvidas jsonb default '[]'::jsonb)
returns integer
language plpgsql security definer
set search_path = public
as $$
declare n integer;
begin
  insert into public.validacao_televendas as v (loja_cod, os, loja, nota, dia, valor, operador_cod, operador_nome, cotacao, cotacao_dia,
                                                cotacao_os, validacao, ref_os, ref_nota, ref_dia, ref_loja)
  select x.loja_cod, x.os, x.loja, x.nota, x.dia, coalesce(x.valor, 0), x.operador_cod, x.operador_nome, x.cotacao, x.cotacao_dia, x.cotacao_os,
         coalesce(x.validacao, 'telefone'), x.ref_os, x.ref_nota, x.ref_dia, x.ref_loja
  from jsonb_to_recordset(coalesce(p_linhas, '[]'::jsonb)) as x(
    loja_cod text, os text, loja text, nota text, dia date, valor numeric, operador_cod text, operador_nome text,
    cotacao text, cotacao_dia date, cotacao_os text, validacao text, ref_os text, ref_nota text, ref_dia date, ref_loja text)
  where x.loja_cod is not null and x.os is not null and x.dia is not null and x.operador_cod is not null
  on conflict (loja_cod, os) do update set
    loja = excluded.loja, nota = excluded.nota, dia = excluded.dia, valor = excluded.valor,
    operador_cod = case when v.situacao in ('lancado', 'resolvido') then v.operador_cod else excluded.operador_cod end,
    operador_nome = case when v.situacao in ('lancado', 'resolvido') then v.operador_nome else excluded.operador_nome end,
    cotacao = excluded.cotacao, cotacao_dia = excluded.cotacao_dia, cotacao_os = excluded.cotacao_os,
    validacao = excluded.validacao, ref_os = excluded.ref_os, ref_nota = excluded.ref_nota, ref_dia = excluded.ref_dia, ref_loja = excluded.ref_loja,
    situacao = case when v.situacao = 'resolvido' then 'pendente' else v.situacao end,
    atualizado_em = now();
  get diagnostics n = row_count;
  update public.validacao_televendas v set situacao = 'resolvido', atualizado_em = now()
  from jsonb_to_recordset(coalesce(p_resolvidas, '[]'::jsonb)) as r(loja_cod text, os text)
  where v.loja_cod = r.loja_cod and v.os = r.os and v.situacao in ('pendente', 'erro');
  delete from public.validacao_televendas where dia < current_date - 60;    -- guarda 60 dias
  return n;
end $$;
revoke execute on function public.validacao_gravar(jsonb, jsonb) from public, anon, authenticated;

-- O robô da 348 marca cada tentativa: 'lancado' (deu certo) ou 'erro' (com a mensagem); conta as tentativas.
create or replace function public.validacao_marcar(p_loja_cod text, p_os text, p_situacao text, p_erro text default null)
returns void
language sql security definer
set search_path = public
as $$
  update public.validacao_televendas
     set situacao = p_situacao, erro = p_erro, tentativas = tentativas + 1, atualizado_em = now()
   where loja_cod = p_loja_cod and os = p_os;
$$;
revoke execute on function public.validacao_marcar(text, text, text, text) from public, anon, authenticated;

notify pgrst, 'reload schema';

-- Conferência (depois da próxima rodada do robô aparecem as linhas)
select count(*) as vendas_para_validar from public.validacao_televendas;
