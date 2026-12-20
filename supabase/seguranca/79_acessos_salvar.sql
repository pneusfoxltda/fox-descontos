-- 79 · Acessos: salvar a pessoa por uma função (TI, 20/12/2026)
-- No navegador do TI o pedido de alteração (PATCH) é barrado ("TypeError: Failed to fetch", igual à Cotação rápida em 11/12).
-- A página /admin/acessos passa a salvar por esta função (pedido POST). Só o admin usa. Muda só os campos de acesso da pessoa:
-- nome, primeiro nome, ativo, níveis (funcoes), função nas Ligações, loja, "Aqui é o/a", nome no Movere, vendedor do Truck, férias.
-- Proteção: o admin não consegue tirar o próprio Admin nem se desativar (para não se trancar para fora).
-- Pode rodar duas vezes.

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
    ferias         = case when d ? 'ferias' then coalesce((d->>'ferias')::boolean, false) else ferias end
  where id = p_id;
  if not found then
    raise exception 'Pessoa não encontrada.';
  end if;
end;
$$;
revoke execute on function public.admin_salvar_perfil(uuid, jsonb) from public, anon;
grant  execute on function public.admin_salvar_perfil(uuid, jsonb) to authenticated;

notify pgrst, 'reload schema';

select 'ok: salvar acessos pela função pronto' as acessos_salvar;
