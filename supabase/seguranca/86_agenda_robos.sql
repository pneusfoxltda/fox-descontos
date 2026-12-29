-- ════════════════════════════════════════════════════════════════════════
-- 86 · Agenda dos robôs DENTRO do Supabase (TI, 22/12/2026)
-- Troca o cron-job.org: o relógio do banco (pg_cron) avisa o GitHub na hora certa (pg_net → workflow_dispatch).
-- Cada aviso fica registrado (agenda_avisos) e o 🩺 Monitor mostra os horários de hoje: chegou, deu erro ou não saiu.
--
-- DUAS FASES (o Movere/GitHub não podem receber 2 avisos no mesmo minuto: o Sync rodaria 2 vezes):
--   1) modo 'teste' (padrão): nos mesmos horários a agenda avisa só o robô de teste "agenda-teste.yml", que não faz nada.
--      O cron-job.org continua cuidando dos robôs de verdade.
--   2) modo 'valendo': o TI desliga o cron-job.org e roda:  update public.agenda_config set valor = 'valendo' where chave = 'modo';
--      Para voltar atrás:  update public.agenda_config set valor = 'teste' where chave = 'modo';  (e religa o cron-job.org)
--
-- ANTES: guardar a chave do GitHub no cofre do Supabase (Vault) com o nome  github_agenda  (a chave NUNCA vai para o repositório).
-- Pode rodar mais de uma vez: os horários são atualizados para os desta lista.
-- ════════════════════════════════════════════════════════════════════════

create extension if not exists pg_cron;
create extension if not exists pg_net;

create table if not exists public.agenda_config (
  chave text primary key,
  valor text not null
);
insert into public.agenda_config (chave, valor) values ('modo', 'teste') on conflict (chave) do nothing;
-- quando a agenda passou a existir (os horários de antes, no 1º dia, não contam como "não saiu")
insert into public.agenda_config (chave, valor) values ('desde', to_char(now() at time zone 'America/Porto_Velho', 'YYYY-MM-DD HH24:MI')) on conflict (chave) do nothing;

-- Horários em HORA DE PORTO VELHO; dias = 0 domingo … 6 sábado
create table if not exists public.agenda_robos (
  nome     text primary key,
  workflow text not null,
  dias     int[] not null,
  hora     time not null,
  entradas jsonb not null default '{}'::jsonb,
  quando   text
);
alter table public.agenda_robos add column if not exists sempre_valendo boolean not null default false;   -- o Truck (SQL 87) vale sempre

create table if not exists public.agenda_avisos (
  id           bigserial primary key,
  nome         text not null,
  workflow     text not null,
  modo         text not null,
  dia          date not null,
  hora         time not null,
  request_id   bigint,
  status       integer,
  erro         text,
  em           timestamptz not null default now(),
  conferido_em timestamptz
);
create index if not exists agenda_avisos_dia_idx on public.agenda_avisos (dia, nome);

-- A lista (a mesma do cron-job.org em 22/12/2026)
do $$
declare
  lista jsonb := '[
    {"n":"sync_0640","w":"sync-televendas.yml","d":[1,2,3,4,5,6],"h":"06:40","q":"Sync completo (pronto 7h)"},
    {"n":"sync_0745","w":"sync-televendas.yml","d":[1,2,3,4,5,6],"h":"07:45","q":"Sync (pronto 8h)"},
    {"n":"sync_0845","w":"sync-televendas.yml","d":[1,2,3,4,5,6],"h":"08:45","q":"Sync (pronto 9h)"},
    {"n":"sync_0945","w":"sync-televendas.yml","d":[1,2,3,4,5,6],"h":"09:45","q":"Sync (pronto 10h)"},
    {"n":"sync_1045","w":"sync-televendas.yml","d":[1,2,3,4,5,6],"h":"10:45","q":"Sync (pronto 11h)"},
    {"n":"sync_1145","w":"sync-televendas.yml","d":[1,2,3,4,5,6],"h":"11:45","q":"Sync (pronto 12h)"},
    {"n":"sync_sab_1225","w":"sync-televendas.yml","d":[6],"h":"12:25","q":"Sync de sábado (reforço, pronto 12h30)"},
    {"n":"sync_sab_1255","w":"sync-televendas.yml","d":[6],"h":"12:55","q":"Sync de sábado (a última, pronta 13h)"},
    {"n":"sync_1245","w":"sync-televendas.yml","d":[1,2,3,4,5],"h":"12:45","q":"Sync (pronto 13h)"},
    {"n":"sync_1345","w":"sync-televendas.yml","d":[1,2,3,4,5],"h":"13:45","q":"Sync (pronto 14h)"},
    {"n":"sync_1445","w":"sync-televendas.yml","d":[1,2,3,4,5],"h":"14:45","q":"Sync (pronto 15h)"},
    {"n":"sync_1545","w":"sync-televendas.yml","d":[1,2,3,4,5],"h":"15:45","q":"Sync (pronto 16h)"},
    {"n":"sync_1625","w":"sync-televendas.yml","d":[1,2,3,4,5],"h":"16:25","q":"Sync (pronto 16h30)"},
    {"n":"sync_1645","w":"sync-televendas.yml","d":[1,2,3,4,5],"h":"16:45","q":"Sync (pronto 17h)"},
    {"n":"sync_1725","w":"sync-televendas.yml","d":[1,2,3,4,5],"h":"17:25","q":"Sync (pronto 17h30)"},
    {"n":"sync_1745","w":"sync-televendas.yml","d":[1,2,3,4,5],"h":"17:45","q":"Sync (pronto 18h)"},
    {"n":"sync_1755","w":"sync-televendas.yml","d":[1,2,3,4,5],"h":"17:55","q":"Sync (pronto 18h15: Televendas, Varejo, Atacado e a Rede)"},
    {"n":"sync_1810","w":"sync-televendas.yml","d":[1,2,3,4,5],"h":"18:10","q":"Sync (pronto 18h20)"},
    {"n":"sync_1820","w":"sync-televendas.yml","d":[1,2,3,4,5],"h":"18:20","q":"Sync (pronto 18h30)"},
    {"n":"sync_1830","w":"sync-televendas.yml","d":[1,2,3,4,5],"h":"18:30","q":"Sync (pronto 18h45)"},
    {"n":"sync_1855","w":"sync-televendas.yml","d":[1,2,3,4,5],"h":"18:55","q":"Sync (a última, pronta 19h, + fechamento do mês)"},
    {"n":"varejo_dom_0640","w":"varejo-extra.yml","d":[0],"h":"06:40","q":"Varejo completo de domingo (pronto 7h)"},
    {"n":"validacao_sab_1745","w":"validacao-televendas.yml","d":[6],"h":"17:45","q":"Validação do televendas de sábado"},
    {"n":"mercado_2300","w":"inteligencia-mercado.yml","d":[6,0],"h":"23:00","q":"Seção 12 (Inteligência de mercado) de sábado e domingo"}
  ]'::jsonb;
  x jsonb;
begin
  for x in select * from jsonb_array_elements(lista) loop
    insert into public.agenda_robos (nome, workflow, dias, hora, quando)
    values (x->>'n', x->>'w', array(select jsonb_array_elements_text(x->'d')::int), (x->>'h')::time, x->>'q')
    on conflict (nome) do update set workflow = excluded.workflow, dias = excluded.dias, hora = excluded.hora, quando = excluded.quando;
  end loop;
  delete from public.agenda_robos where nome not like 'truck\_%' and nome not in (select y->>'n' from jsonb_array_elements(lista) y);   -- os do Truck vêm do SQL 87
end $$;

-- Hora de Porto Velho (UTC−4, sem horário de verão) → horário do pg_cron (UTC). Passou da meia-noite em UTC: o dia anda 1.
create or replace function public.agenda_cron(p_dias int[], p_hora time)
returns text language sql immutable as $$
  select format('%s %s * * %s',
    extract(minute from p_hora)::int,
    (extract(hour from p_hora)::int + 4) % 24,
    (select string_agg(d::text, ',' order by d) from (
       select distinct case when extract(hour from p_hora)::int + 4 >= 24 then (x + 1) % 7 else x end d from unnest(p_dias) x) z));
$$;

-- O aviso: no modo 'teste' vai para o agenda-teste.yml; no 'valendo', para o robô de verdade.
create or replace function public.agenda_disparar(p_nome text)
returns bigint language plpgsql security definer set search_path = public, extensions as $$
declare
  a public.agenda_robos;
  v_modo text;
  tok text;
  wf text;
  corpo jsonb;
  rid bigint;
  agora timestamp := now() at time zone 'America/Porto_Velho';
begin
  select * into a from public.agenda_robos where nome = p_nome;
  if not found then return null; end if;
  select valor into v_modo from public.agenda_config where chave = 'modo';
  v_modo := case when a.sempre_valendo then 'valendo' else coalesce(v_modo, 'teste') end;
  wf := case when v_modo = 'valendo' then a.workflow else 'agenda-teste.yml' end;
  corpo := jsonb_build_object('ref', 'main', 'inputs',
             case when v_modo = 'valendo' then a.entradas else jsonb_build_object('horario', a.nome) end);
  begin
    select decrypted_secret into tok from vault.decrypted_secrets where name = 'github_agenda' limit 1;
  exception when others then tok := null;
  end;
  if coalesce(btrim(tok), '') = '' then
    insert into public.agenda_avisos (nome, workflow, modo, dia, hora, erro, conferido_em)
    values (a.nome, wf, v_modo, agora::date, a.hora, 'Falta a chave do GitHub no cofre (Vault) com o nome github_agenda', now());
    return null;
  end if;
  rid := net.http_post(
    url := 'https://api.github.com/repos/pneusfoxltda/fox-descontos/actions/workflows/' || wf || '/dispatches',
    body := corpo,
    headers := jsonb_build_object('Authorization', 'Bearer ' || btrim(tok), 'Accept', 'application/vnd.github+json',
                                  'X-GitHub-Api-Version', '2022-11-28', 'User-Agent', 'fox-agenda', 'Content-Type', 'application/json'),
    timeout_milliseconds := 15000);
  insert into public.agenda_avisos (nome, workflow, modo, dia, hora, request_id)
  values (a.nome, wf, v_modo, agora::date, a.hora, rid);
  return rid;
end $$;

-- A cada 5 min: lê a resposta do GitHub (204 = aceitou) e limpa o que é velho
create or replace function public.agenda_conferir()
returns integer language plpgsql security definer set search_path = public, extensions as $$
declare n integer;
begin
  update public.agenda_avisos v set
    status = r.status_code,
    erro = case when r.status_code between 200 and 299 then null
                else left(coalesce(nullif(r.error_msg, ''), r.content::text, 'sem detalhe'), 300) end,
    conferido_em = now()
  from net._http_response r
  where r.id = v.request_id and v.status is null and v.erro is null;
  get diagnostics n = row_count;
  update public.agenda_avisos set erro = 'Sem resposta do GitHub em 15 minutos', conferido_em = now()
   where request_id is not null and status is null and erro is null and em < now() - interval '15 minutes';
  delete from public.agenda_avisos where em < now() - interval '60 days';
  begin
    delete from cron.job_run_details where end_time < now() - interval '7 days';
  exception when others then null;
  end;
  return n;
end $$;

revoke execute on function public.agenda_disparar(text) from public, anon, authenticated;
revoke execute on function public.agenda_conferir() from public, anon, authenticated;

-- Liga os horários no pg_cron (um por linha da lista) e tira os que saíram da lista
do $$
declare r record;
begin
  for r in select * from public.agenda_robos loop
    perform cron.schedule('agenda_' || r.nome, public.agenda_cron(r.dias, r.hora), format('select public.agenda_disparar(%L)', r.nome));
  end loop;
  perform cron.schedule('agenda_conferir', '*/5 * * * *', 'select public.agenda_conferir()');
  for r in select jobname from cron.job
            where jobname like 'agenda\_%' and jobname <> 'agenda_conferir'
              and substr(jobname, 8) not in (select nome from public.agenda_robos) loop
    perform cron.unschedule(r.jobname);
  end loop;
end $$;

-- Só o admin lê (o Monitor); só o banco grava
alter table public.agenda_config enable row level security;
alter table public.agenda_robos enable row level security;
alter table public.agenda_avisos enable row level security;
drop policy if exists "agenda_config: admin le" on public.agenda_config;
create policy "agenda_config: admin le" on public.agenda_config for select to authenticated using (public.eh_admin());
drop policy if exists "agenda_robos: admin le" on public.agenda_robos;
create policy "agenda_robos: admin le" on public.agenda_robos for select to authenticated using (public.eh_admin());
drop policy if exists "agenda_avisos: admin le" on public.agenda_avisos;
create policy "agenda_avisos: admin le" on public.agenda_avisos for select to authenticated using (public.eh_admin());

-- 🩺 Monitor: os horários de hoje com a situação de cada aviso + os erros dos últimos 7 dias
create or replace function public.monitor_agenda()
returns jsonb language plpgsql stable security definer set search_path = public as $$
declare
  agora timestamp := now() at time zone 'America/Porto_Velho';
  hoje date := (now() at time zone 'America/Porto_Velho')::date;
  tem_chave boolean := false;
  desde timestamp;
  v_modo text;
begin
  if not public.eh_admin() then raise exception 'só o admin'; end if;
  select valor::timestamp into desde from public.agenda_config where chave = 'desde';
  select valor into v_modo from public.agenda_config where chave = 'modo';
  begin
    select exists (select 1 from vault.secrets where name = 'github_agenda') into tem_chave;
  exception when others then tem_chave := null;
  end;
  return jsonb_build_object(
    'modo', v_modo,
    'chave', tem_chave,
    'agora', to_char(agora, 'HH24:MI'),
    'hoje', coalesce((
      select jsonb_agg(jsonb_build_object(
               'nome', a.nome, 'workflow', a.workflow, 'hora', to_char(a.hora, 'HH24:MI'), 'quando', a.quando,
               'valendo', a.sempre_valendo or v_modo = 'valendo',
               'situacao', case
                 when v.id is null and desde is not null and hoje + a.hora < desde then 'antes'
                 when v.id is null and a.hora + interval '5 minutes' < agora::time then 'faltou'
                 when v.id is null then 'futuro'
                 when v.status between 200 and 299 then 'ok'
                 when v.erro is not null or v.status is not null then 'erro'
                 else 'enviado' end,
               'erro', v.erro, 'status', v.status, 'modo', v.modo,
               'em', to_char(v.em at time zone 'America/Porto_Velho', 'HH24:MI:SS'))
             order by a.hora, a.nome)
      from public.agenda_robos a
      left join lateral (select * from public.agenda_avisos x where x.nome = a.nome and x.dia = hoje order by x.id desc limit 1) v on true
      where extract(dow from hoje)::int = any(a.dias)), '[]'::jsonb),
    'erros', coalesce((
      select jsonb_agg(jsonb_build_object('dia', to_char(x.dia, 'DD/MM'), 'hora', to_char(x.hora, 'HH24:MI'), 'nome', x.nome,
                                          'status', x.status, 'erro', x.erro) order by x.id desc)
      from (select * from public.agenda_avisos where dia > hoje - 7 and dia < hoje
              and (erro is not null or (status is not null and status not between 200 and 299)) order by id desc limit 30) x), '[]'::jsonb));
end $$;
revoke execute on function public.monitor_agenda() from public, anon;
grant execute on function public.monitor_agenda() to authenticated;

notify pgrst, 'reload schema';

select 'ok' as agenda_86,
       (select valor from public.agenda_config where chave = 'modo') as modo,
       (select count(*) from public.agenda_robos) as horarios,
       (select count(*) from cron.job where jobname like 'agenda\_%') as no_relogio,
       (select exists (select 1 from vault.secrets where name = 'github_agenda')) as chave_no_cofre;
