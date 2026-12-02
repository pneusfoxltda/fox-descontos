-- 41 · Situação das atualizações das páginas (TI, 02/12/2026)
-- Cada robô (Televendas, Varejo, Atacado) anota quando começou, quando terminou e se deu certo. As páginas mostram no topo:
-- "Última atualização · Próxima · ✅ Atualizado / 🔄 Atualizando agora… / ⚠️ Atualização com problema".
-- Sem dado de cliente: só horários. Qualquer um lê (o painel do Televendas é aberto); só o robô (chave de serviço) grava.
-- Pode rodar duas vezes.

create table if not exists public.paginas_atualizacao (
  sistema     text primary key,          -- televendas | varejo | atacado
  inicio      timestamptz,               -- começou a rodada
  fim         timestamptz,               -- terminou (certo ou com erro)
  ok          boolean,                   -- a última rodada deu certo?
  ultima_ok   timestamptz,               -- última rodada que deu certo
  mensagem    text
);
alter table public.paginas_atualizacao enable row level security;
drop policy if exists paginas_atualizacao_ler on public.paginas_atualizacao;
create policy paginas_atualizacao_ler on public.paginas_atualizacao for select to anon, authenticated using (true);
grant select on public.paginas_atualizacao to anon, authenticated;

insert into public.paginas_atualizacao (sistema) values ('televendas'), ('varejo'), ('atacado') on conflict (sistema) do nothing;

select * from public.paginas_atualizacao order by sistema;
