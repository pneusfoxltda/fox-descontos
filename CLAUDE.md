# FOXNET · Sistema Integrado Rede Fox Pneus

Memória do projeto. Quem abrir este repositório no Claude Code começa por aqui.
Converse sempre em **português do Brasil**, com linguagem simples e passo a passo:
o responsável é o TI da Fox Pneus, não programador. Ele manda prints; peça print
quando precisar ver uma tela.

⚠️ **O repositório é PÚBLICO.** Nunca grave aqui senhas, chaves (service_role,
tokens), dados bancários nem a lista de IPs das lojas.

---

## O que existe

| Sistema | Endereço | Arquivo |
|---|---|---|
| **FOXNET** (intranet) | https://foxnet-intranet.vercel.app/ (também `/foxnet/` em qualquer domínio) | `public/foxnet/index.html`, `public/foxnet/frases.js` |
| App de descontos | https://fox-descontos.vercel.app/ e `/descontos` | `src/App.jsx` (React + Vite), `src/supabase.js` |
| Cadastrar desconto | `/cadastrardescontos.html` | `public/cadastrardescontos.html` |
| Consulta (pública p/ lojas) | `/consulta.html` | `public/consulta.html` |
| Carteira de Clientes 2.0 (antes Carteira Ativa Truck) | `/carteira-truck` | `public/carteira-truck.html`, robô `carteira_truck.py` |
| Painel do televendas | `/televendas.html` | `public/televendas.html` (dados de `televendas-dados.json` e Supabase) |
| Fernanda (assistente) | aparece em todas as páginas | `public/fernanda.js` |
| Trava por IP + domínios | todas as requisições | `middleware.js` (Vercel Routing Middleware) |
| 📦 Carteira Atacado 2.0 | https://carteira-fox-atacado.vercel.app (também `/carteira-atacado`) | `public/carteira-atacado.html`, robô `carteira_atacado.py` |
| **🔐 Acessos** (só admin) | https://foxnet-intranet.vercel.app/admin/acessos (também em fox-descontos) | `public/acessos.html` |
| 🩺 Monitor (só admin) | https://foxnet-intranet.vercel.app/admin/monitor (e `/monitor`) | `public/monitor.html` |

Hospedagem: **Vercel** (projeto `fox-descontos`, plano Hobby, publica a branch `main`).
Banco e login: **Supabase** (projeto `dxwkiaxpygibzmwzvcuz`).
**Horário ATUAL (TI, 09/12/2026, "tudo junto"; vale sobre os textos de horário mais abaixo):** o **cron-job.org** (chave clássica
`cron-televendas` da conta pneusfoxltda, escopos repo + workflow; o TI entra no cron-job.org) dispara SÓ o Sync: **seg–sex 6h40 (completa),
7h45 … 15h45, 16h25, 16h45, 17h25, 17h45, 18h25 (reforço, pronta 18h30) e 18h55 (a ÚLTIMA, pronta 19h, depois o fechamento do mês de
Televendas, Varejo e Atacado)** · **sáb 6h40, 7h45 … 11h45, 12h25 (12h30) e 12h55 (a última, 13h)**. Em TODA rodada atualizam juntos:
Televendas, Varejo, Atacado/GM, ligações não atendidas (jobs do Sync) e, acordados pelo `acordar-robos`: Descontos, Validação (+ 348),
Ligações das lojas e Funil. Com hora própria: Avisos (acordados pelas :45 de 7/9/11/13/15/17h) e Seção 12 (6h40 e 23h chamada pela última).
Domingo pelo cron-job.org: Varejo completo 6h40 (`varejo-extra.yml`, só domingo agora), Seção 12 23h (sáb e dom), e Validação sáb 17h45.
**Rodada das 18h15** (TI, 29/12/2026): o cron-job.org dispara também **17h55 seg–sex** (pronta 18h15: Televendas, Varejo e Atacado ≈ 17h58, a Rede ≈ 18h15,
porque espera a Rede da 17h45); SQL **`108_agenda_sync_1755.sql`** põe o mesmo horário na agenda do Supabase (`sync_1755`). `status-rodada.js`: pronta 18h15
(começou 17h50–17h59 → "18h15"; conta se terminou a partir das 17h55).
**Fim do dia seg–sex** (TI, 29/12/2026; SQL **`109_agenda_fim_do_dia.sql`**): Sync às **17h45, 17h55, 18h10, 18h20, 18h30 e a última 18h55** (a 18h25 saiu;
prontos 18h · 18h15 · 18h20 · 18h30 · 18h45 · 19h); o resto do dia igual. A última = começou aos :50+ (`ULTIMA` no step `hora`; a 18h30 não fecha o mês).
A Rede (~13 min) junta: o grupo do rede-fox.yml guarda só 1 na fila.
Step `hora`: `FIM` = 19 (sáb 13) = hora PRONTA da última; `REFORCO` = começou :20–:29 na hora antes da última; `fech_varejo` = `fechar`.
`status-rodada.js` `prontas`: 7h … 18h, 16h30, 17h30, 18h30, 19h (sáb 7h … 12h, 12h30, 13h; domingo só o Varejo às 7h).
**⏰ Agenda dos robôs DENTRO do Supabase** (TI, 22/12/2026; SQL **`86_agenda_robos.sql`**, troca o cron-job.org): o relógio do banco (**pg_cron**)
manda o aviso ao GitHub (**pg_net** → `workflow_dispatch`) nos MESMOS horários do cron-job.org (`agenda_robos`, hora de Porto Velho convertida para
UTC por `agenda_cron`; 21 horários: Sync seg–sáb, Varejo de domingo 6h40, Validação de sábado 17h45, Seção 12 sáb/dom 23h). Chave do GitHub no
**cofre (Vault) com o nome `github_agenda`** (nunca no repositório); cada aviso fica em `agenda_avisos` (204 = aceitou; `agenda_conferir` a cada 5 min
lê a resposta) e o 🩺 Monitor mostra o quadro **"⏰ Agenda dos robôs (Supabase)"** (`monitor_agenda`, só admin: ✅ aceitou · 🔴 erro · 🔴 não saiu ·
falta a chave). **2 fases** (2 avisos no mesmo minuto fariam o Sync rodar 2 vezes, o grupo de concorrência põe o 2º na fila): modo **'teste'**
(padrão) avisa só o `agenda-teste.yml` (não faz nada, só registra) enquanto o cron-job.org segue valendo; conferido, o TI desliga o cron-job.org e
roda `update public.agenda_config set valor = 'valendo' where chave = 'modo';` (voltar: 'teste' e religar o cron-job.org). **O Movere NÃO tem
webhook** (resposta do suporte, 22/12/2026: só a API de extração e a de gerar cotação), então os robôs continuam perguntando de tempos em tempos.
**Horário dos robôs**: o horário agendado do GitHub atrasa horas ou pula (23/11: a rodada das 7h não
aconteceu). O `sync-televendas.yml` é disparado de fora, em ponto (seg–sáb, :45), e no fim acorda os
outros (job `acordar-robos`, pela hora de Porto Velho em que o Sync COMEÇOU, não a de quando terminou; em 24/11 ele passou das 7h e pulou as Ligações).
**Horário (TI, 04/12/2026): começa 5 min antes e fica pronto em ponto.** Disparo de fora (o TI configura o serviço externo que chama o
`workflow_dispatch`), horário que o TI escolheu: **seg–sex 6h40 (mês inteiro, ~16 min, pronta 7h), 7h45 … 17h45, 17h55 e a última 18h10**
(prontos 7h, 8h … 18h e 18h15) · **sáb 6h40, 7h45 … 11h45, 11h55 e 12h10** (prontos 7h … 12h e 12h15). A 17h55/11h55 repete a das :45 (sem problema). O step `hora` calcula a hora PRONTA (começou aos :30 ou depois → hora seguinte; antes → a última do dia):
**completo** na de 6h55 (mês + conferências com o BI) · **hoje** nas outras · **fechamento** (`fechar=true`) na última (18h10 / 12h10).
Uma rodada antiga aos :45 também cai certo. Crons de reserva `40 10`, `45 11-21` (seg–sáb), `10 22` (seg–sex), `10 16` (sáb), em UTC. `acordar-robos` usa a
hora do começo (6h55 = 6: Ligações + Funil; 7h55 = 7: Avisos às 8h; 9h55 = 9; 14h55; 16h55; 17h55). `status-rodada.js` mostra a hora PRONTA
("aguardando a das 18h15"; erro "Atualização das 18h com erro"; `prontas()`/`rotulo()`; `proxima(agora, ok)`: uma rodada que terminou até 15 min antes
da hora pronta já conta para ela, 10 min para a das :15: serve para começar aos :40, :45 ou :55).
**Linha real na pílula** (TI, 04/12/2026): com `data-meta="id"` a linha da página ("Vendas até 04/12 · atualizado em 04/12/2026, 17:49 ·
fonte: …") fica escondida e vai DENTRO da pílula: ✅ verde "… · aguardando a das 7h de amanhã" · 🔄 "Atualizando agora (começou às 17h45) · …" ·
🔴 "Erro na atualização das 18h · …". Televendas e Atacado usam `page-meta`; Varejo `varejo-meta` (preenchido no desenhar do resultados.html).
O Televendas mostrava a hora no fuso de São Paulo (18:49 em vez de 17:49): agora `America/Porto_Velho`. Os jobs `fech-*` também marcam
rodando/ok/erro (`status_rodada.py`), então o fechamento das 18h10 aparece como "Atualizando agora". O texto abaixo (30/11) era o horário anterior (:45).
**Horário anterior (TI, 30/11/2026), tudo pela API:** Televendas, Varejo, Atacado + Venda GM e Descontos (venda Movere) **prontos nas horas
cheias**: seg–sex 8h, 9h … 18h · sáb 8h … 12h. O disparo de fora aos :45 roda o job `sync` (Televendas, ~2 min; fora dessas horas ele
pula: step `hora`, entrada `forcar` roda à mão) e, logo depois, os jobs `varejo` e `atacado` no MESMO workflow, ao mesmo tempo (~3 min;
`SO_API=1`: se a API falhar sai com 3 e o job instala o navegador e roda pela 553). Prontos ≈ :53. Conferências com o BI (Televendas,
Varejo modo `completo`, Atacado) só na rodada das **7h45**. Despertador (`acordar-robos`): Descontos em toda hora de resultados ·
Funil 6h45, 11h45 e 16h45 (seg–sex; sáb 6h45 e 11h45) → prontas 7h, 12h, 17h · Ligações 6h45, 9h45, 14h45, 17h45 · Avisos 7h45 (espera
até 8h), 9h45, 13h45, 16h45. O Sync extra das 16h45 saiu (entrada `extra` não faz mais nada). **Rodada completa × de hoje** (TI, 30/11/2026: das 9h45 em diante a API do Movere estourou o tempo e tudo caía na 553, ~40 min): o step `hora` dá `rodada` = **completo** às 7h45 (`forcar` também) e **hoje** nas outras horas, inclusive a última do dia (env `RODADA`/`MODO`). **Fechamento** (30/11/2026: à tarde o mês inteiro pela API levou 35 min e atrasaria as 18h): na última do dia (seg–sex 17h45, sáb 11h45) o step dá `fechar=true` e, DEPOIS dos números de hoje prontos, os jobs `fech-televendas`, `fech-varejo` e `fech-atacado` releem o mês inteiro até hoje (~35 min, sem reserva 553: se falhar, fica o de hoje e o mês volta às 7h45). Completo = mês inteiro (de manhã o retrato vai até ONTEM e a página soma o hoje; a partir das 17h, sáb 11h, vai até hoje). Hoje = só as notas de hoje (Televendas `dias_desta_rodada`: **hoje + o dia útil anterior** desde 05/12/2026, TI: ajuste de ontem entra na hora seguinte; Varejo `ler_api`, Atacado `meses=[]`, Venda GM `gravar_gm_hoje`; Descontos 1 dia de API). As páginas somam mês (retrato) + hoje (resultados.html `somarHoje`, atacado.html `somaH`/`somaG`). `ma._get` tenta de novo até 4x (240 s), 5 pedidos ao mesmo tempo; cadastro de pneus de carro guardado 1 dia em `.cache` (actions/cache). **Domingo o despertador não acorda ninguém**
e o `avisos_ligacoes.py` não manda nada. Os crons de cada robô ficam de reserva. Monitor → "⏰ Horários de atualização" (`HORARIOS`).
Robôs: GitHub Actions `sync-televendas.yml` (Movere → Supabase, de hora em hora) e
Google Apps Scripts fora do repositório (planilhas de ligações das lojas; e-mail de
vendas para o televendas; `apps-script/` tem o do painel).

## Como trabalhamos

- Toda mudança: **branch → teste → pull request → merge** (o merge publica no Vercel).
  O TI aprova; quando ele disser "pode publicar", o merge pode ser feito pela API.
- Link de teste da branch: `fox-descontos-git-<branch>-gilcimarfreitass21-5566s-projects.vercel.app`
  (o Vercel encurta nomes longos; o link certo aparece no comentário do Vercel no PR).
  Links de teste pedem login do Vercel e também passam pela trava de IP.
- Esta sessão não acessa Supabase nem Vercel. Testes são feitos imitando as respostas
  do Supabase no navegador (Playwright) e com um Postgres local para os SQL.
- SQL novo vai em `supabase/seguranca/NN_nome.sql`, sempre **idempotente** (pode rodar
  duas vezes) e testado antes; o TI cola no SQL Editor do Supabase e manda print.
- O painel do Supabase às vezes não salva no navegador normal do TI (extensão):
  usar **janela anônima**.

## Decisões já tomadas (não refazer)

- **FOXNET** (`public/foxnet/`): página no estilo Canva — frase do dia (64 frases em
  `frases.js`, troca à meia-noite de Porto Velho, igual para todos), blocos de
  "Explorar sistemas" com filtros, **favoritos sem login** salvos no navegador
  (a barra lateral só aparece com os favoritos), busca que filtra ou pergunta à Fernanda.
  **Sem botão "Entrar"** na intranet. Fundo com vídeo de pneus foi testado e **rejeitado**.
  **Paleta de cores** (🎨 ▾ no topo, `public/foxnet/tema.js`), igual à das Ligações: Claro / Escuro /
  Dispositivo + 15 cores + conta-gotas. Padrão = claro com o roxo do FOXNET, idêntico a antes (conferido
  ponto a ponto). Cores da página em variáveis CSS no `:root`.
- **Paleta ÚNICA para todos os sistemas** (`public/tema-comum.js`, `window.FoxTema`; decisão do TI): quem
  nunca escolheu vê cada tela com a sua cor de sempre; escolheu em qualquer tela, vale em todas (abas
  abertas mudam na hora). Guardado em `localStorage "fox_tema"` {modo, cor, em}. O FOXNET
  (foxnet-intranet) e os sistemas (fox-descontos) são endereços diferentes: ao abrir um sistema pelo FOXNET
  a escolha vai no link (`?tema=modo.COR.hora`, a mais nova vale) e sai do endereço. "Voltar ao padrão" =
  cada tela com a sua cor. **Todas as páginas têm o 🎨**: FOXNET e Ligações (paleta própria) e App de
  descontos (🎨 no canto de cima à direita, faixa `#topo-acoes` do App), Cadastrar, Consulta, Televendas, /admin e Monitor (`public/paleta.js`, carregado depois do
  tema-comum.js com `data-padrao="modo,#cor"` e `data-antes`/`data-dentro` para o lugar do botão).
  Nessas páginas cada cor fixa virou `var(--fx-PAPEL, cor de sempre)` (fundo bg/s1/s2, borda bd, texto
  tx/tx0/tx2/tx3/tx4, destaque ac/ac2/ac3/acbg, faixa hd/hd2 do Televendas e situação okbg/oktx,
  avbg/avtx, inbg/intx, erbg/ertx): sem escolha nenhuma --fx-* existe e a página fica **idêntica** (conferido
  ponto a ponto nas 7 páginas). Padrões: Televendas claro azul-marinho (#0F1F3D); as outras escuras vermelho Fox.
  No App, RED/CARD/TEXT/MUTED/BORDER são variáveis e RED+"22"/"44" viraram RED22/RED44 (color-mix).
  Cor nova escrita no código dessas páginas: use `var(--fx-..., #cor)` para seguir a paleta.
- **Domínio da intranet**: qualquer host que comece com `foxnet` mostra só o FOXNET;
  outros caminhos redirecionam para `https://fox-descontos.vercel.app`.
  `foxnet.vercel.app` é de outra empresa; `foxnet.foxpneu.com.br` foi desistido.
- **Trava por IP**: só abre nas internets das lojas e da casa do TI. Lista na variável
  `FOXNET_IPS_LIBERADOS` (Vercel → Settings → Environments → Production). Lista vazia =
  nada bloqueado. `/meu-ip` sempre mostra o IP público. Após mudar a lista, é preciso
  publicar de novo (um commit vazio em `main` serve).
- **📱 Aparelhos autorizados** (TI, 31/12/2026; SQL **`117_aparelhos_autorizados.sql`**, `aparelhos.js`, usado pelo `middleware.js`; por MAC não dá, o
  site não recebe o MAC): fora das internets liberadas entra também o navegador autorizado. No 🔐 Acessos, na linha da pessoa, **📱 Aparelho** ao lado de
  ✏️ Editar e 🔑 Senha (TI, 31/12/2026; só o admin; mostra os dela; "📱 Todos os aparelhos" em cima da lista mostra todos): qual aparelho, prazo (sem prazo · 30 · 90 dias) → código de 8 letras/números (1 uso, 30 min; 5 erros em 15 min travam aquela internet).
  A pessoa digita na tela de bloqueio ou em **`foxnet-intranet.vercel.app/aparelho`** (abre também na loja). O navegador ganha uma chave (cookie
  `__Host-fox_aparelho`, que as páginas não leem; no banco só o hash). **IP liberado passa antes e nem pergunta ao banco** (banco fora = lojas normais).
  Um código vale nos 5 endereços (`ENDERECOS`; endereço novo: acrescentar lá): sem a chave, o endereço vai à `CENTRAL` (foxnet-intranet), que devolve
  um passe (1 uso, 2 min). Depois do código, volta sempre ao 1º link que a pessoa tentou abrir, mesmo digitando pelo
  link da mensagem (`__Host-fox_link` na CENTRAL, 1 h). Bloquear vale em ~1 min (`GUARDA_MS`). Código novo no mesmo aparelho derruba o navegador antigo. Outro navegador, janela
  anônima, dados apagados ou ícone na Tela de Início do iPhone = outra autorização. Não muda login nem senha. Teste: `node tests/test_aparelhos.mjs`.
- **Sem travessão (—) em nenhum texto da tela** (decisão do TI): usar vírgula, dois-pontos
  ou "·". Campo vazio fica em branco (sem "—"). Registros antigos de concorrência gravados
  com "—" (cba, loja, pgto) aparecem em branco no App e na Consulta.
- **Logo oficial**: raposa vermelha de traços (`public/logo-fox.png`, `public/favicon.png`).
  **Clicar na raposa de qualquer sistema volta para a intranet** (FOXNET), inclusive nas telas de login
  (`tema-comum.js`; em produção vai para foxnet-intranet.vercel.app levando a cor escolhida; nos links de teste, /foxnet/).
  A Fernanda usa a mesma raposa em preto, de propósito.
- **Fernanda**: assistente sem IA externa (palavras-chave). Arquivos (PDF/imagem) nunca saem do computador; o **texto
  digitado no chat** é registrado para o 🩺 Monitor (`feRegistrar` no fernanda.js → `fernanda_registrar`, SQL
  `25_fernanda_conversas.sql`: até 300 letras, números grandes/telefones viram ••••, nome e loja de quem está logado,
  tela, se achou resposta; 90 dias; só o admin lê por `monitor_fernanda(p_dias)`). Seção "🦊 Conversas com a
  Fernanda" no fim do Monitor: hoje / 7 / 30 dias, filtro por loja, quem mais conversou, o que mais perguntaram, o que
  ela não soube responder (para ensinar) e as últimas 150 mensagens.
  `public/fernanda.js` (busca no FOXNET) + `public/fernanda-ajuda.js` (ajuda de cada tela,
  carregado pelo fernanda.js; `feAnswer` chama `window.feAjuda` antes de `feAnswerBase`):
  · **Cadastrar desconto** (`cadastrardescontos.html` e aba Cadastrar do App — campos com
    `data-fe="..."`): entende os dados escritos no chat, lê o **PDF** do orçamento do Movere
    (pdf.js, por posição: valor embaixo do rótulo) ou **imagem** (Tesseract no navegador),
    preenche, pergunta o que falta, põe concorrência e anexo (App) e salva ao ouvir "salvar".
    Vendedor "Fernanda" no orçamento não é preenchido (pede o vendedor responsável).
    **CBA = coluna "Cód."** da tabela de produtos do orçamento; com vários produtos vale o **1º** (decisão do TI).
  · **Painel do televendas · login vencido** (27/11/2026): com a página aberta muito tempo o token vencia e o painel mostrava
    "Erro ao carregar: Supabase 401". `lerTV()` pega a sessão atual antes de cada busca, tenta renovar no 401 e, se não der,
    lê sem login (resumo e metas são abertos); salvar metas/feriados renova o token antes (`renovarTokenTV`).
  · **Nomes das metas do Televendas** (TI, 21/12/2026): **Meta · Super Meta (+10%) · Mega Meta (+20%)** (antes Meta 1/2/3; `META_NOMES` no
    televendas.html); a Fernanda entende "super meta"/"mega meta" (e ainda "meta 2/3").
  · **Painel do televendas**: "sou a Kessya" fica guardado no navegador (`fe_tv_quem`) e ela
    responde só os números dessa pessoa (`window.FE_TV`, exposto no `render()` do mês).
    Não é segurança de verdade (qualquer um pode dizer que é a Kessya) — o painel já é aberto.
  · Contas: porcentagem, desconto, parcelas e contas simples. Botão 📎 no chat.
  · **Plano para a meta** (televendas): "o que preciso fazer para bater a meta?" → previsão no ritmo atual,
    quanto por dia (e % acima da média), vendas pelo ticket médio, chance (aproximação normal), dias que
    bateram o necessário, tendência, melhor dia da semana e até 3 dicas. Só com as vendas da própria pessoa.
  · **Erros de digitação**: Fuse.js 7.1.0 (Apache 2.0) copiado em `public/vendor/` (sem CDN, sem rede).
    Corrige só palavras desconhecidas por uma conhecida com a mesma 1ª letra (`FE_COMUNS` = palavras que
    nunca corrige) e avisa "Acho que você quis dizer…". O ECC (affaan-m/ECC) foi avaliado e **não** usado.
  · **Ligações das lojas** (`public/fernanda-ligacoes.js`, carregado pelo fernanda-ajuda.js só em
    `/ligacoes.html`; lê `window.FE_LIG`, a "ponte" no fim do ligacoes.html, evento `fe-lig`):
    chama a pessoa pelo primeiro nome; **um aviso por período** (manhã: clientes de ontem, agendados de
    hoje com quem agendou: "foi você", outra pessoa ou "o televendas pelo Kommo", atrasados; tarde:
    quanto falta, WhatsApp para quem não atendeu; noite: resumo do dia), guardado por pessoa+dia+período
    no navegador (`fe_lig_aviso_...`) e repetido na virada do período se a página ficar aberta.
    Chat: agendados de hoje/amanhã/atrasados/sem data, por onde começo (maior valor), quantos faltam,
    quem não atende, meu resumo, dicas de abordagem (nunca prometer pneu separado), como fazer.
    Botões "Ver na lista" (destaca a linha), Ligar e WhatsApp (os mesmos links da tela).
  · **Avisos no computador e no celular** (notificação push do navegador, grátis; SQL `17_avisos_push.sql`,
    robô `avisos_ligacoes.py`, workflow `avisos-ligacoes.yml`): **6 por dia** (TI, 06/12/2026; `TURNOS`): **manha1 8h** (bom dia,
    recebeu X) · **manha2 10h** (pendentes) · **manha3 12h** (almoço: a missão da tarde) · **tarde1 14h** (bom almoço, focar) · **tarde2 16h**
    (quase encerrando, reforço) · **fim 17h55** (como foi o dia: recebeu, contato, pendentes, vendas, agendou…); **sábado 8h, 10h e o resumo
    às 11h55**. Acordado pelo Sync 7h45/9h45/11h45/13h45/15h45/17h45 e espera a hora (`esperar_ate`). Pendentes por origem (`origem_pendentes`:
    dos seus orçamentos · ligação não atendida · recebido na divisão); a ligação não atendida conta como recebida no mesmo dia (`recebido_hoje`).
    Aviso de pendentes abre `/ligacoes.html?pendentes=1` (a Fernanda abre com a lista, `feLig.mostrarPendentes`). **Jonathan/admin** (`aviso_rede`):
    8h a divisão por loja · 10h lojas sem contato / abaixo de 30% · 12h resumo da manhã e quem cobrar (com o gerente) · 14h quais lojas estão
    trabalhando e o % · 16h o que mudou desde as 14h (`contatos_de_hoje`, pelo histórico) · 17h55 % por loja, 🏆 3 destaques e ⚠️ 3 que fizeram
    menos, e as ligações não atendidas (quantas retornadas e o tempo médio desde que entraram no sistema). **Ligação não atendida = aviso NA HORA**
    para o responsável (`avisar_ligacoes`, chamado pelo `ligacoes_voip.py` depois da divisão; `?cliente=ID` abre direto o cliente; também na raposa,
    `avisos_fernanda` turno `lig-ID`). Antes eram 4 (8h, 9h45, 13h45, 16h45). Cada pessoa liga no 🔔 do topo das Ligações ou pela Fernanda ("Sim, quero
    receber avisos"); a Fernanda oferece uma vez por aparelho. Vendedor: os números dele; gerente: a loja e
    quem tem mais sem contato; gerente de todas/admin: a rede. **Só números** (nada de cliente). Férias e
    desativado não recebem; sem nada a dizer não manda. Criptografia RFC 8291 + VAPID feita no próprio
    robô com `cryptography` (teste contra o exemplo oficial da RFC). A chave VAPID é criada pelo robô na
    1ª rodada e fica em `push_config` (sem regra de acesso: só a chave de serviço lê). iPhone: precisa
    "Adicionar à Tela de Início" (`ligacoes.webmanifest`, ícones `icone-192/512.png`). Service worker:
    `public/sw-avisos.js`. No /admin, coluna "🔔 Avisos". Tocar no aviso abre as Ligações (passa pela trava de IP).
    **Trava** (decisão do TI, 24/11/2026: vale para **todos**: vendedor, gerente da loja, Jonathan e admin): no
    computador ou no Android só usa as Ligações com os avisos ligados (tela por cima com "🔔 Ligar avisos", logo
    depois de criar a senha; se bloqueou no navegador, mostra o passo a passo e o botão "Já liberei, atualizar a página":
    o Edge/Chrome só aplicam a liberação do cadeado depois de recarregar; com a permissão já dada, liga sozinho; sininho
    riscado 🔕 do Edge = "dispensado", com a dica).
    Não trava: **iPhone** (não cobrar), navegador sem avisos, e enquanto o
    sistema de avisos não estiver pronto (sem SQL 17 ou sem a chave). `conferirTrava()` no ligacoes.html.
    **Fernanda coordenadora** (`montar_aviso` no `avisos_ligacoes.py`, decisão do TI 24/11/2026): **sempre 4 mensagens por
    dia para cada pessoa** (só não manda para quem não tem cliente na lista), 4 turnos
    (manha1 = bom dia às **8h** em ponto: acordado às 7h45 e espera; manha2 9h45, tarde1 13h45, tarde2 = fim do dia 16h45): vendedor (quantos recebeu hoje, o de maior
    valor com valor e nº da cotação, quantos faltam, "mudar a estratégia", até as 17h, resumo do dia); gerente da
    loja (cada vendedor: quem falou com quantos, quem não falou com nenhum, quem não entrou hoje, para cobrar);
    Jonathan/admin (resumo de todas as lojas "falaram com / receberam", lojas sem contato com o nome do gerente,
    abaixo de 30%, resumo da rede).
    **Nunca nome nem telefone de cliente.** A mesma mensagem fica em `avisos_fernanda` (SQL `23_avisos_fernanda.sql`,
    cada um lê só as suas, 15 dias) e a raposa mostra na página (`FE_LIG.avisoRobo`, confere a cada 5 min).
  · **Conhecimento de pneus** (`public/fernanda-pneus.js`, estudo "Pneus" da Fox enviado pelo TI em 24/11/2026; carregado
    pelo fernanda-ajuda.js em todas as telas, `window.fePneus`, chamado antes das contas): segmentos (liso 100% asfalto,
    HT 70/30, AT 50/50, TA 40/60, MUD 20/80, carga: Doblô/Strada/Fiorino) e indicação pelo % de terra; lê a medida
    (largura no costado, altura %, R, aro, índice de carga em kg, velocidade, diâmetro); compara 2 medidas (diferença
    %); alternativas do estudo (175/65R14 → 175/70R14, 175/70R14 → 175/75R14, sempre "o cliente confere na loja");
    medidas com A/T na Fox (175/70R14, 175/75R14, 175/80R14, 205/60R15, 205/65R15, 205/70R15; outras com 1 não têm);
    troca (novo ~8 mm, preventiva 3 mm, obrigatória 1,6 mm, TWI) e "sulco X mm"; validade/garantia 5 anos e "DOT 2324"
    (idade); etiqueta INMETRO; run-flat; válvula/TPMS, balanceamento, torque, alinhamento. No Cadastrar só responde
    se for pergunta (a medida digitada continua indo para o formulário).
  · **Treinadora de vendas** (`public/fernanda-vendas.js`, "Base de Conhecimento Mestre" enviada pelo TI em 24/11/2026;
    todas as telas, `window.feVendas`, chamada ANTES dos pneus): "treinar vendas" abre 3 modos: 🎭 simulação (cliente
    sorteado: 10 produtos × 8 perfis × objeções × WhatsApp/balcão; nota 0–10 por palavras em diagnóstico, consciência
    técnica, armas da Fox e fechamento + resposta modelo), 🔎 auditoria de conversa colada, ⚡ resposta rápida
    ("cliente achou mais barato na internet" → 2 respostas). Playbook com 17 objeções (`OBJ`), filosofia, protocolo e
    diferenciais (**montagem gratuita + checklist preventivo completo gratuito**).
    **Print da conversa** (TI, 25/11/2026): fora do Cadastrar (ex.: Ligações) ou no modo "🔎 Auditar", a imagem colada/📎
    é lida como conversa de WhatsApp (`lerConversa` no fernanda-ajuda.js, Tesseract; balão à direita = vendedor, à esquerda
    = cliente; modo escuro invertido; cabeçalho, horas e chip de data saem). `auditarConversa` (fernanda-vendas.js) mostra
    "Li assim", onde a conversa parou e a **próxima mensagem pronta** (objeção do cliente, sinal de compra, pergunta de
    preço ou cliente sumiu → resgate), ideias de frases e a auditoria. Texto exportado do WhatsApp também é separado. **Perguntas ensinadas** (Monitor "não soube responder", 25/11/2026): "venda" (o que ela sabe de vendas),
    "insistir no contato é ruim para a imagem da Fox" (`INSISTIR`: até 3 ligações, cada contato com algo novo, respeitar o não),
    "quero aprender a vender" (abre o treino), "ok/obrigado" (confirma), "1/2/3" logo depois do menu de treino (`ultimoMenu`) , "faltou algum?" (nas Ligações = quantos faltam; fora dela pergunta o que conferir) e "WhatsApp bloqueado" (`WHATS_BLOQ`: seguir por ligação, na 3ª vez pode perder o número, cadência de 1 a 4 min entre mensagens, personalizar). Respostas modelo ADAPTADAS à regra do
    TI: sem "reservar box", sem "segurar condição 48 h", sem "pronta entrega" (nunca prometer pneu separado nem horário
    reservado); combinar o dia da visita. No Cadastrar só responde se a pessoa pedir ("cliente disse…", "treinar").
    **Módulo 2** (TI, 24/11/2026): roteiro de ligação de resgate (etapas A/B/C; nas Ligações já vem preenchido com o
    cliente de maior valor sem contato, a medida, o dia e a validade do preço), "me manda no WhatsApp" (30 segundos,
    nunca desligar sem tentar um dia), resgate no WhatsApp (visita em 48 h), escada de condições (4x sem juros · 8x
    com 5% para visita em 48 h · 21x · cobrir orçamento com o gerente; regra de ouro: contrapartida = dia da visita),
    cobrir orçamento na mesma ligação. **Regras da Fox**: não faz entrega; **preço garantido pela data da cotação:
    7 dias (cotação do televendas) ou 3 dias (cotação da loja)**; nunca travar box nem separar pneu.
  · **Ensinadas em 06/12/2026** (Monitor "não soube responder", texto do TI): "quero aprender a vender" = o caminho (orçamento feito: mensagem,
    até 3 tentativas, entender o que faltou: negociação, preço, parcelamento ou comprou em outro lugar; vender de primeira: entender o que o cliente
    precisa; aulas do Flávio) + menu do treino · "qual é seu telefone" = não tenho telefone, sou a assistente virtual · "dispensa/folga amanhã" = fale
    com o seu gerente, sempre com o motivo · "não é a Kessya / eu sou o Gilcimar" = esquece `fe_tv_quem` · "insistir é ruim?" começa com "Depende" ·
    **nas Ligações** (`fernanda-ligacoes.js`): "esses 3 somente?" confere e lista as pendências · "já está sendo respondida" = "Tudo bem, perfeito"
    + as pendências · "quantidade de pneus hoje" = medidas das cotações em aberto da pessoa (o relatório 782403 não traz a quantidade de pneus de
    cada cotação, só a medida) · "venda" = as vendas ganhas da pessoa.
  · **"Quantos pneus hoje?"** (Monitor "não soube responder", 27/11/2026): `respostaPneusHoje` no fernanda-ajuda.js (antes da
    treinadora e dos pneus) lê `window.FE_RES` (exposto no `desenharVarejo()` do resultados.html: por loja hoje, pneus de hoje,
    pneus do mês). Fora de /resultados leva até lá.
  · **Nome de quem está logado** em todas as telas (`feNomeLogado()`: perfil das Ligações ou a sessão
    `foxnet-auth` do navegador): "Oi, Felipe! Aqui é a Fernanda…".
- **Informações rápidas** (no FOXNET): lojas, CNPJ, cidades → loja mais próxima, veículos
  com 2 alinhamentos. **Dados bancários/Pix ficam fora** (repositório público).

## Login e níveis (Supabase Auth) — publicado

- Login por e-mail e senha no Supabase Auth; sessão única (`storageKey: "foxnet-auth"`)
  para App, Cadastrar e Televendas. A senha fixa antiga do admin foi removida do código.
- Tabela `perfis` (id = auth.users.id): `nome, email, funcoes[], loja, vendedor_bi, ativo, foto`.
  Níveis: **admin** (tudo, só o TI) · **comercial** (cadastrar, consultar, liberar) ·
  **gerente** (só relatórios/Dashboard) · **televendas** (cadastrar).
  No App, `papelLegado()` em `src/supabase.js` converte para os papéis antigos das telas.
- Cadastro de pessoas: aba Usuários do App (admin). "Confirm email" está **desligado**
  no Supabase (o e-mail gratuito do Supabase não entrega para os funcionários).
  Site URL e Redirect URLs já apontam para `https://fox-descontos.vercel.app`.
- Gatilho `criar_perfil_novo_login`: todo login novo nasce **sem nível**.
- **Senhas sem e-mail** (TI, 02/12/2026; SQL **`43_acessos_senhas.sql`**): o e-mail do Supabase não chega para a equipe. O admin define a
  senha direto: `admin_definir_senha(id, senha, trocar)` (bcrypt em `auth.users`, tira a pessoa dos outros aparelhos, `acessos_log` sem a senha)
  no **/admin → "🔐 Senhas e acessos (todos os sistemas)"** (lista `admin_acessos()` com sistemas, situação, senha própria/provisória e
  último acesso; 🎲 gera senha fácil de ditar; mensagem pronta para copiar) e no App (aba Usuários → 🔑 Senha). Com `trocar` = true a senha é
  **provisória**: em QUALQUER tela de login, `FoxLogin.entrar` (tema-comum.js) mostra a janela "Crie a sua senha" (≥ 8, diferente da provisória
  e do e-mail) → `updateUser` + `senha_trocada()`. Quem já tem senha própria não muda nada.

## 🔐 Acessos · todos os sistemas (TI, 20/12/2026)

- **Único lugar** para criar e mudar o acesso de qualquer pessoa: **`/admin/acessos`** (`public/acessos.html`; no domínio da intranet
  `foxnet-intranet.vercel.app/admin/acessos` e também em fox-descontos; o `middleware.js` libera `/admin/acessos`, `/admin/monitor` e `/paleta.js`
  no domínio foxnet). O botão 🔐 Acessos do FOXNET abre ele; o 🩺 Monitor abre `/admin/monitor`. Só o admin (login próprio por domínio: no
  foxnet-intranet a 1ª vez pede o e-mail e a senha). A aba **Usuários do App de descontos saiu** (e o atalho "🔐 Acessos ↗" também saiu do menu do App em 21/12/2026, TI: acessos só no FOXNET); no **/admin** antigo as
  seções de pessoas ficam escondidas (`#sec-senhas, #sec-cad, #sec-truck, #sec-acl`) e ficam só os ajustes das Ligações (cotações do
  televendas, nomes do Movere, dividir clientes) + o aviso "Abrir 🔐 Acessos".
- **Função** (as MESMAS colunas de sempre do `perfis`): **Vendedor** → pergunta a loja (`papel_ligacoes` vendedor + `loja`), ou "🚛 Só Carteira
  Truck" (sem loja, exige o código) · **Gerente** → pergunta a loja (`papel_ligacoes` gerente + `dash_ligacoes` + `loja`) · **Supervisor** →
  pergunta o(s) sistema(s), pode mais de um: 📞 Ligações e Varejo (= gerente de todas: gerente sem loja; Jonathan) · 🚛 Carteira Truck
  (`gerente_truck`; Belizia) · 📦 Atacado e Venda GM (`gerente_atacado`; Kleber) · Nenhuma. **App de descontos**: os 4 níveis de sempre
  (Admin, Comercial, Gerente, Televendas em `funcoes`). **Carteira Truck · vendedor** (`cod_movere`). Também primeiro nome, "Aqui é o/a",
  nome no Movere e férias com data de volta (`vendedor_ferias`; vendedor que sai da divisão passa os clientes do dia antes; depois
  `distribuir_ligacoes`). Pessoa nova: senha inicial = e-mail e troca no 1º acesso. "Cadastrar várias" (Nome; e-mail; LOJA; função; supervisor
  com "supervisor ligações truck atacado").
- **Criado em · Último uso · 🟢 Online** (SQL **`78_acessos_uso.sql`**: tabela `acessos_uso`, `registrar_uso(p_tela)` e `admin_acessos_uso()`
  só do admin): o `tema-comum.js` (todas as telas) avisa o banco a cada 1 min enquanto a tela está à vista e a pessoa logada (quem, hora e o
  nome da tela; nada de cliente; sem o SQL 78 para sozinho). Online = aviso há menos de 3 min. Sem aviso ainda, mostra o último login
  (`last_sign_in_at`, só muda quando digita a senha). Senha "⚠️ definida por outra pessoa" = nunca entrou e não está obrigada a trocar (use 🔑
  com "pedir para trocar"). Cartões: ativos · online agora · usaram hoje · senha provisória · nunca entrou (clicar filtra).
- **Salvar pela função** (TI, 20/12/2026: "TypeError: Failed to fetch" ao salvar o Alex e o o/a; o navegador do TI barra o PATCH, igual à
  Cotação rápida em 11/12): SQL **`79_acessos_salvar.sql`** `admin_salvar_perfil(p_id, p_dados jsonb)` (só admin, pedido POST; muda só nome,
  apelido, ativo, funcoes, papel_ligacoes, dash_ligacoes, loja, artigo, nome_movere, cod_movere, ferias; recusa função/o-a inválidos; o admin não tira
  o próprio Admin nem se desativa). `salvarPerfil` no acessos.html usa ela; sem o SQL 79 tenta o update e avisa "falta rodar o SQL 79". O aviso de
  uso do `tema-comum.js` saiu do `keepalive` (o Chrome recusa keepalive com esse tipo de pedido; o Online ficava 0).
- **Nome no Movere sem caixa vazia** (TI, 20/12/2026: "já não sabe quem é o pessoal do Movere?"): o robô das Ligações reconhece sozinho todo dia
  (`ligacoes_nomes_movere.perfil_id`); a caixa (`perfis.nome_movere`) só corrige à mão. No ✏️ Editar (`desenharMovInfo`/`movereDe`): "✓ Reconhecido
  sozinho pelo robô: NOME · N cotações · última dd/mm" + "corrigir à mão" (só aí abre a caixa) · "✍️ escolhido à mão" + "trocar" + "↩ Voltar ao
  automático" · "⏳ ainda sem cotação". Na lista, ✓ verde ao lado do nome de quem já está ligado (`movTag`). Salvar sem mexer não muda o nome.
- **Permissões conferidas** (TI, 20/12/2026, análise de cada opção × regras do banco × tela de cada sistema): Vendedor loja → Ligações só os dele ·
  Gerente loja → a loja inteira (`loja_que_gerencio`) · Supervisor Ligações = gerente sem loja → `ve_todas_ligacoes` (todas as lojas, metas do
  Varejo, mercado, preços "todas as lojas"; também metas do Atacado por `edita_metas_atacado`) · Supervisor Truck → `ve_carteira_truck_tudo` ·
  Supervisor Atacado → `edita_metas_atacado` · Vendedor só Truck → `meu_cod_truck` (Ligações recusa "sem loja", de propósito) · Descontos: admin
  tudo, comercial/gerente/televendas no App; **o nível "Gerente" do App também abre o painel do Televendas e o Funil** (`NIVEIS_TV`, `ve_funil`).
  Quem não tem esses níveis abre o Televendas, vê só o painel aberto e continua logado (31/12/2026; antes a página encerrava o login de todos os sistemas).
- **App de descontos · permissões uma a uma** (TI, 20/12/2026: "gerente que só consulta e libera × gerente que cadastra"; SQL
  **`80_descontos_permissoes.sql`**, rodar DEPOIS de publicar): no Acessos, **📝 Cadastrar** (`desc_cadastrar`, aba Cadastrar completa e a página
  Cadastrar desconto) · **🔎 Consultar** (`desc_consultar`, aba Consultar **só ver**, sem editar) · **✅ Liberar** (`desc_liberar`: liberar, editar e
  marcar perdida; marca o Consultar junto) · **📊 Dashboard** (`gerente`) · **📞 Cadastro do televendas** (`televendas`) · **🛡️ Admin**. O antigo
  **Comercial** = as três (o SQL 80 converte quem tinha; `comercial` continua valendo). No App, `papelLegado` (src/supabase.js) vira os papéis das telas
  (`cadastrar_full`, `consultar`, `liberar`); `podeMexer` (liberar ou Comercial) mostra os botões Liberar/Editar e trava `doLiberar`/`doSaveEdit`/`doPerdida`.
  **O banco obedece** (regras da tabela `descontos`): ver = qualquer uma das permissões; cadastrar = Cadastrar/Televendas/Comercial; alterar = só
  Liberar/Comercial. Testado no Postgres local (só consulta não altera nem cadastra; consulta+libera não cadastra; só cadastra não libera).
  **Entrada no App** (TI, 21/12/2026): só entra quem tem alguma permissão do App (`papelLegado` não vazio: 📝 🔎 ✅ 📊 📞 🛡️); antes bastava ter
  qualquer função (ex.: supervisor do Truck/Atacado entrava e não via nada). Os outros: "Seu acesso não inclui o App de descontos. Fale com o TI."
  A página Cadastrar desconto já era só Cadastrar/Televendas/Admin (+ Comercial antigo).
- **🚛 Colar a lista dos vendedores do Truck** (TI, 20/12/2026: "já tem o usuário, é só inserir o e-mail"; no fim do Acessos, `planoTruck`): cada
  linha com o código do vendedor (de `carteira_truck_vendedores`) e o e-mail → **Conferir** mostra o que acontece com cada um (🆕 cria o login com senha
  do 1º acesso = o e-mail e liga à carteira · 🔗 já tem login: só liga o `cod_movere` · ✅ já ligado · ⚠️ código fora da lista, sem e-mail, repetido ou
  já ligado a outra pessoa) → **Criar os acessos** (um por vez, 0,7 s entre logins novos; nome em letra normal, primeiro nome = o apelido do Truck,
  Vendedor · Só Carteira Truck). Os e-mails NÃO ficam no repositório. Testado com a lista do TI (17 códigos, todos no SQL 69, inclusive o 321149).
- **Botões no topo do Acessos** (TI, 20/12/2026; saíram do fim do /admin): **📞 Televendas nas Ligações: Sim/Não** (janela do SQL 45) ·
  **⚠️ Vendedores do Movere não reconhecidos (N)** (janela com "É quem?", "🚫 Não vai para os vendedores" e ↩ Desfazer; verde ✅ quando zera;
  `?abrir=movere` abre direto, usado pela faixa amarela das Ligações) · **✔ Conferir o/a do WhatsApp (N)** · **🔀 Dividir clientes sem responsável**.
  **O /admin antigo acabou**: `/admin` e `/admin.html` redirecionam para `/admin/acessos` (o arquivo `admin.html` ficou só de referência).
- **"Aqui é o / a" sugerido pelo nome** (TI, 20/12/2026, muda a decisão antiga "não adivinha"): `sugerirArtigo` (lista de nomes femininos e
  masculinos + final do nome: -a → a, -o/-son/-el/-or → o, -ane/-ele/-ely → a; nome completo primeiro, depois o primeiro nome cadastrado: "Bel"
  = Belizia); sem saber = ❓. **Nada é gravado sem o TI ver**: a lista mostra "o (sugestão)" e o "✔ Conferir o/a" salva todas de uma vez; na
  pessoa nova e no ✏️ Editar vem pré-escolhido com "sugestão pelo nome: confira". Quem já tem o/a não muda. Conferido com as equipes: só Ideu ❓.

## Consultar (App de descontos)

- Abas (cada desconto em UMA só; decisão do TI): **Todos** · **Válidos** (no prazo, não
  liberado, sem venda no Movere) · **Liberados** (a equipe liberou; o robô não mexe) ·
  **Vencidas** (fora do prazo, não liberado, sem venda no Movere; inclui as `auto_perdida`) ·
  **✅ Venda concluída (Movere)** (não liberado e o robô achou a venda).
  Válidos + Liberados + Vencidas + Venda concluída = Todos. A aba "Pendentes" foi removida.
- A lista mostra 60 por vez ("Mostrar mais") e é memorizada para não travar ao digitar.
- **Concorrentes** (`todasEmpresas` no App): a lista junta as padrão + as adicionadas no navegador +
  **todas as empresas já gravadas nos descontos do banco** (antes a empresa nova ficava só no navegador
  de quem criou e "sumia" nos outros). Sem repetir maiúscula/acento; a busca ignora acento.
- **Dashboard · conversão** (TI, 27/11/2026): abre no **mês atual** (dá para mudar as datas). Os rankings por loja e por vendedor
  contam como as abas do Consultar (`situacaoNeg`/`contarNeg` no App): **Neg.** = todas (menos erro interno) · **Fechou** = Liberados +
  Venda concluída (Movere) · **Perd.** = marcada como perdida pela equipe · **Venc.** = passou da validade (inclui as `auto_perdida`) ·
  **Pend.** = ainda válida · **Conv.** = Fechou ÷ Neg. "Erro interno" fica fora da conta e aparece na coluna **Erros**.
  Antes o `filtered` tirava as perdidas (= todas as vencidas, por causa do `auto_perdida`) e a conversão dava perto de 100%.
  Os 5 cartões do topo usam a mesma conta (`contarNeg(negociadas)`, no período). Quadros com `.scroll-anim` montados de novo ao
  mudar filtros ganham `in-view` na hora (antes ficavam invisíveis e o Ranking de Vendedores "sumia").
- O App busca os descontos **em partes de 1000** (`supa.from().select()` em `src/App.jsx`; o banco entrega
  no máximo 1000 por vez; em 23/11/2026 eram 736). Fotos da galeria numa ida só (`buscarFotos`, 40 por ida).

## Venda concluída (Movere) — branch `venda-movere`

- Robô `conferir_vendas_movere.py` (workflow `conferir-vendas-movere.yml`, seg–sáb 7h50,
  12h50 e 17h50 de Porto Velho): baixa o relatório de vendas do **Analytics Movere**
  (relatório 742591, mesmo login do Apps Script das planilhas) e compara os **últimos 8
  dígitos do telefone** com `descontos.telefone_cliente`. Venda no dia do cadastro ou
  depois → `venda_movere = true` (vale mesmo vencido). Só pelo telefone (decisão do TI).
  **Só descontos PENDENTES de liberação** (decisão do TI): o robô ignora os liberados e as
  telas só mostram "Venda concluída" quando `venda_movere && !liberado` (`vendeuSemLib` no App);
  se a equipe liberar depois, o desconto sai do filtro e fica só em Liberados.
- Segredos no GitHub: `ANALYTICS_LOGIN`, `ANALYTICS_SENHA`, `SUPABASE_SERVICE_KEY`.
  Rodar à mão com "teste" marcado mostra o que faria sem gravar.
- O registro do GitHub Actions é **público**: o robô nunca imprime telefone nem nome.
- `09_venda_movere.sql`: colunas novas + gatilho `proteger_venda_movere` (só o robô
  grava essas colunas) + `consulta_publica` devolve `venda_movere`. Rodar ANTES de publicar.
- Filtros do dashboard 744813 (só operadoras do televendas) ficam **desligados** para
  conferir vendas de todas as lojas (`USAR_FILTRO_DASH=1` liga).
  O TI confirmou que o relatório 742591 traz vendas de **todas as lojas**.
- Testes: `python tests/test_conferir_vendas_movere.py` (rede imitada).
- Registro das rodadas: `11_robo_execucoes.sql` (tabela `robo_execucoes`; grava só o robô,
  lê só o admin; o robô apaga as com mais de 90 dias). No App, aba Consultar, abaixo das abas,
  o admin vê a última rodada: verde (ok), vermelho (falhou + última certa), amarelo (sem rodar
  há mais de 40 h). A "Venda concluída" ainda NÃO entra no Dashboard (ideia futura).

## 🛰️ API oficial do Movere — branch `venda-api`

- Documentação pública no Swagger (`api.moveresoftware.com/swagger/docs/movere-api` e `.../movere-inteligente`; esta sessão
  não alcança o site, os testes rodam no GitHub). Login `POST /api/LoginComAmbiente` {ambiente, usuario, senha} → token
  (vale ~5 dias). **Um login novo NÃO derruba o token anterior** (testado em 25/11/2026; o mesmo usuário é usado por outra IA
  do TI). Segredos: `MOVERE_API_AMBIENTE`, `MOVERE_API_USUARIO`, `MOVERE_API_SENHA` (o `MOVERE_API_TOKEN` fixo estava vencido).
- `NotasFiscaisEmitidas` (por loja e período, 100 por página): nota em `NF` com `Cliente` (fonecelular/fonecom),
  `Comercial` (idorcamento; sem vendedor nem tabela de preço), `Produtos` (descrição com a medida), `descricaoentradaesaida`
  (VENDA / DEVOLUÇÃO DE VENDA / transferência / carcaça). Conferido 24/11: as vendas batem centavo com a 553 (MATRIZ,
  PARINTINS, C.AUTO PVH líquido, ARIQUEMES varejo+atacado). **Sem tabela de preço**: Varejo/Atacado continuam pela 553.
  `ConsultaOrcamentos`: cotações (cotação pura vem sem cliente/telefone: a lista das Ligações continua pelo Analytics).
- `movere_api.py`: vendas na hora por telefone e por nº do orçamento (só VENDA; últimos `DIAS_API` = 10 dias, o Analytics
  cobre os mais antigos). Usado em `conferir_vendas_movere.py` (descontos: 1º pelo NÚMERO, 2º pelo telefone; `venda_movere_por`). **Nos descontos,
  "Orçamento" = nº da COTAÇÃO e "O.S." = nº da ordem de serviço** (TI, 25/11/2026). Na API: nota `Comercial.idorcamento` = nº da
  O.S.; `ConsultaOrcamentos` (status 2) liga `idcotacao` → `idorcamento` (conferido com 2 exemplos do TI) e em `ligacoes_lojas.py` (comprou → venda televendas). Se a API falhar, segue só com o Analytics.
  Testes: `python tests/test_movere_api.py`. **Monitor**: seção "🛰️ API do Movere" (a última rodada dos descontos e das Ligações
  grava `movere_api.ESTADO` em `robo_execucoes.detalhes`: respondeu / falhou / não configurada). Horários = os dos dois robôs.

- **Televendas e Atacado pela API** (TI, 29/11/2026; diagnósticos `diag_api_varejo*.py`, workflow `diag-api-varejo.yml`, só leitura):
  o campo `Comercial.tipopreco` da nota é o **Tipo de Preço (rotina 440)**: 1 e 11 VAREJO · 2 SUPERMERCADO · 3 LICITAÇÃO · 4 ATACADO ·
  5 FROTA · 6/12 FROTISTA · 7 INTERNO · 8 B2 FLEET · 13 PROJETO SISTEMA. NÃO é a Tabela de Preço (rotina 119: 2 ATACADO, 5 ATACADO PREMIUM),
  que a API não traz (`/api/TabelasDePrecos` só devolve VAREJO; `/api/EstruturasDeItens` só 5 famílias: provável permissão do usuário da API).
  · **Televendas** (`televendas_api.py`): nota de venda → `Comercial.idorcamento` (O.S.) → `ConsultaOrcamentos` status 2
    `comercial.idoperador` (= "Operador Telemarketing", desde a cotação). Nov/2026: setor −0,04% da 553 (operadores −1,2% a +1,5%).
    Grava igual ao sync (`vendas_televendas` + `vendas_televendas_clientes`, troca os itens do dia/operador). De hora em hora só os
    últimos 7 dias; janela toda às 6h e 17h (PVH) ou `completo`. No `sync-televendas.yml` roda primeiro; se falhar, o sync pela 553
    (`forcar_553` força). Operadores em `televendas_config.py`.
    **O nº da O.S. repete entre lojas** (30/11/2026: 504 números iguais em lojas diferentes): a ligação nota → O.S. é por **(loja, nº)**
    (`chave_os`; `buscar_paralelo` marca `_loja`). Antes, vendas de XAPURI/ARIQUEMES iam para a operadora errada (Kessya +R$ 38 mil). Conferido
    com a 553 do TI (nov/2026): Ana Clara e Graziele batem no centavo; Kessya +R$ 605 e Sabrina −R$ 680 (1 O.S. de ARIQUEMES). As O.S. são
    lidas desde 30 dias antes da janela (aberta antes, faturada depois). O nº **repete só entre ARIQUEMES × ATACADO e XAPURI × JI-PARANA**; o nº da **cotação não repete** (Funil está certo). **Descontos**: `vendas_por_orcamento` = {(loja, O.S.)}, `cotacoes_para_os` = cotação → (loja, O.S.), `por_numero` devolve listas por loja e `cruzar` usa a loja do desconto (`lojas_do_desconto`) quando o nº existe em 2 lojas (sem loja conhecida, só pelo telefone). Ligações, Varejo, Atacado e Venda GM não ligam pelo nº da O.S.
    **Pneu de caminhão fora do Televendas** (TI, 20/12/2026: nota 83514 de JI-PARANA, item 70943 "II E IPI EM GM", R$ 3.678, contava para a
    operadora e o BI não tem): `tirar_fora_do_varejo` (televendas_api.py) tira os mesmos itens do Varejo (`varejo_filtros.fora_do_varejo`: pneu pela
    medida ou nome estranho FORA do cadastro de pneus de carro, famílias 30/32/33/34/36); nota só com eles sai, nota com parte fica com o valor
    proporcional. Pneu de PASSEIO com nome estranho que está no cadastro CONTINUA contando (o TI pediu cuidado). Vale no painel e na conferência com o
    BI; o cadastro vem do `.cache` (actions/cache nos jobs sync e fech-televendas). Conferido: dez (01–19) 4 notas (83514, 29016 ARIQUEMES, 69907 e 69931
    Rio Branco), nov 1 (83543 CACOAL 235/75R17.5), TODAS fora do BI e confirmadas pelo TI como caminhão; nenhuma venda que o BI conta foi tirada.
    **No Kommo a venda continua indo como VENDA GANHA** (TI) com a anotação **"🚛 Venda com pneu de caminhão · nota · O.S. · dia"** no cartão
    (`anotar_caminhao` no kommo_venda_ganha.py, POST `/leads/notes`, uma vez só, quando a data da venda entra; `caminhao` vem de `com_caminhao` das
    notas no validacao_televendas.py). Testes: `t_sem_pneu_de_caminhao` (televendas_api) e `t_caminhao_anota` (kommo_venda_ganha).
    **Venda em dia SEM expediente conta** (TI, 21/12/2026: "o televendas faz o orçamento e o cliente vai à loja"; sábado 19/12 marcado em
    vermelho teve R$ 15.553 e o painel não mostrava o dia): o `televendas_api.py` lê TODOS os dias (`janela` e `dias_desta_rodada`: domingo e
    feriado também; antes pulava e a venda nem entrava no total do mês; na rodada "hoje" de segunda lê sábado + domingo + segunda). Nas telas
    (Televendas, Atacado e Venda GM) o dia sem expediente (domingo, feriado/folga marcado) que TEVE venda aparece como coluna "DD/MM · sem
    expediente" (`semExp`/`comSemExpediente`, `thDia`, título "Últimos 5 dias úteis + N sem expediente"); não conta como dia útil (meta por dia
    e % desejado iguais). O robô do Atacado também lê esses dias (`dias_a_ler`). O `sync_televendas.py` (reserva 553) ainda pula domingo.
  · **Atacado** (`ler_api` no `resultados_atacado.py`): todas as vendas da equipe (`apelido`), qualquer tipo de preço (até 29/11 só o 4 ATACADO), código da 553 em `CODIGO_553`
    (as metas usam). Nov/2026: equipe +0,9% (Rafaela +8,4%: provável venda tipo ATACADO em tabela fora da 2/5). Pneus = itens com medida
    no nome (sem câmara). Se a API falhar, segue pela 553 (`FORCAR_553=1` força).
  · **Remessa de venda para entrega futura NUNCA conta** (TI, 21/12/2026): nota "VENDA P/ ENTREGA FUTURA - REMESSA FÍSICA DA MERCADORIA" é só a
    saída física de uma venda já faturada (a nota de faturamento conta no dia dela) → `ma.tipo_nota` = "outra" quando a descrição tem REMESSA.
    Vale para todos os painéis. Achado: nota 16071 de GM (11/12, R$ 100.000, 80 pneus 235/75R17.5, ref. venda 15852 de 25/11) contava para a
    Niorrana na região Cacoal. Conferido (diag 94, 01–19/12): Cacoal Niorrana R$ 404.398,20 e Natchely R$ 14.274,14, Vilhena Niorrana
    R$ 141.807,18 = BI do Kleber no centavo.
  · **Busca em paralelo** (`ma.buscar_paralelo`, 29/11/2026): a API leva alguns segundos por página; o período é dividido em pedaços de
    3 dias × loja, pedidos 8 ao mesmo tempo (o mês inteiro de 13 lojas levava ~12 min, uma loja de cada vez). Usada no Televendas e no
    Atacado pela API. Teste: `python tests/test_movere_api_paralelo.py`.
  · **Nota cancelada não conta** (`ma.cancelada`: bloco `Cancelamento.dtacancelamento` ou `NFe.dtacancelamentonfe`; a API devolve as
    canceladas e o `tipo_nota` passou a chamá-las de "outra"). Provável causa da Rafaela +8,4%.
  · **Varejo pela API** (TI, 29/11/2026; `ler_api`/`montar_varejo` no `resultados_varejo.py`, regra em `varejo_filtros.py`): 8 lojas
    (`LOJAS_VAREJO`; Guajará-Mirim fica fora: só revenda/caminhão), tipo de preço 1/11, sem os itens `fora_do_varejo` (caminhão pela
    medida; nome estranho "II E IPI…/COD FAB ANTIGO…" fora do cadastro de pneus de carro da API). Valor = nota × parte dos itens do
    varejo. Regra (`fora_do_varejo`, ajustada 29/11): sai só o PNEU (medida no nome) ou item de nome estranho FORA do cadastro de pneus
    de carro da API; LT 17,5 da Passeio Bridgestone fica (está no cadastro); peças, serviços e lubrificantes ficam. Pneus = itens do cadastro. Lê o mês inteiro em toda rodada (grava mês e hoje).
    Conferido em nov/2026: rede −0,35% da 553, lojas de −2,2% a +2,9%. Se a API falhar, a 553 (`FORCAR_553=1` força).
    **Equipe do Atacado fora do Varejo** (TI, 04/12/2026: Camila Ramos Brilhante vendeu R$ 924 tipo VAREJO em XAPURI e aparecia no ranking):
    `vendedor_do_atacado` (varejo_filtros.py, usa `EQUIPE_ATACADO`) tira essas notas do `montar_varejo` e do `notas_varejo` da conferência;
    elas contam só no Resultado Atacado. Confere pelo **nome e pelo código** do vendedor (`idvendedor` da API = código da 553 = `CODIGO_553`);
    o registro do robô mostra "equipe do Atacado fora do Varejo: N nota(s)". Diagnóstico (nov até 03/12): só a Camila Ramos, 4 notas em XAPURI
    (R$ 3.168 em nov, R$ 924 em dez), nenhuma no BI do Varejo (1111480): o BI já tirava; a causa era a regra da API (loja + tipo de preço, sem
    olhar o vendedor) e o Atacado conta todos os tipos de preço da equipe, então a mesma venda entrava nos dois. Vendedor novo no Atacado:
    pôr em `EQUIPE_ATACADO` e `CODIGO_553` (resultados_atacado.py) e o Varejo já tira.
    **Na conferência do Varejo** (TI, 05/12/2026) essas vendas aparecem como motivo informativo **"Venda da equipe do Atacado (não conta no
    Varejo)"** (diferença 0; `notas_varejo(..., so_atacado=True)` + `motivos_atacado_no_varejo`), com o **operador do televendas da O.S.** quando
    tiver (`operadores_das_os`, ConsultaOrcamentos status 2 só das lojas dessas notas; a tela mostra "📞 operador do televendas na O.S."). Ex.: nota
    69751 (Camila Ramos, XAPURI, R$ 924, 02/12): O.S. 85289 sem operador, não conta no Televendas. Teste sem gravar: diag-api-varejo parte 26.
    **R1210 → Itens Participantes / Preços e Descontos: NÃO mexer** (é o que a IA das cotações usa, TI 29/11/2026).
    **Cadastro de pneus de carro pelas FAMÍLIAS** (TI, 14/12/2026; diag parte 74): desde 01/12 o `/api/Itens` devolve o cadastro inteiro (~50 mil
    itens) e o robô usava a lista congelada de 01/12 (`varejo_cadastro_carro.json`, 3.123). Agora `pelo_cadastro` (resultados_varejo.py) fica com os
    itens das famílias de pneu de carro `FAMILIAS_CARRO` = 30, 32, 33, 34, 36 (`codigoFamiliaDeItens`; as 3.123 da lista estão todas nelas) + a lista
    guardada; caminhão/agrícola = famílias 31, 35 e 17. Sem a família → a lista guardada, como antes. Conferido 01–13/12: os 31 pneus vendidos fora da
    lista eram todos de caminhão/agrícola, rodas e câmaras (R$ 156 mil, certo ficarem fora); 6 pneus de carro novos (famílias 32/33) passam a entrar.
    **Tentar de novo** (TI, 14/12/2026): `ligacoes_lojas.rodar` repete a rodada (até 3x, 1 min) quando a conexão cai (`httpx.TransportError`); o
    `lancar_348` tenta abrir o Movere até 3x (1 min) e, se não abrir, deixa as vendas para a 2ª volta (antes a rodada parava). O `varejo-extra.yml`
    de domingo acorda o `ligacoes-lojas.yml` (job `ligacoes-domingo`): o agendado do GitHub pulou o domingo 13/12 inteiro.
  · **Conferência API × BI com os motivos** (TI, 29/11/2026; SQL **`36_conferencia_bi.sql`**, tabela `conferencia_bi`, só login ativo lê;
    `conferencia_bi.py`; tela `public/conferencia-bi.js` "🔎 Por que a API não bate com o BI?" no fim da página): sempre do dia 1º até
    **ontem** (o BI só tem até ontem; no dia 1º o mês anterior inteiro), cliente × dia. Motivos: Cancelada no Movere e ainda no BI · Venda no
    Movere que não foi para o BI · No BI e não na API · Frete · Valor diferente, com cliente, nota, O.S., API, BI. **Televendas** feito
    (relatório 742591 + painel 744813; roda na rodada das 6h, com COMPLETO ou a entrada `conferir`; se o BI falhar não derruba o painel).
    O BI do Televendas (742591) não separa por operadora: usa o atributo **NomeOperador (410825)** e casa pelo nome inteiro
    (`casar_nome`: a outra Sabrina não entra); o dia na forma yyyy-mm-dd (a 1ª forma do atributo é mm/dd). Motivos extras: No BI com outro
    operador · No BI sem operador. 1ª conferência (nov até 28/11): operadoras de −0,60% a +1,96%.
    **Varejo** (`conferir_varejo`, BI 1111480 por loja, rodada `completo` do resultados_varejo ou `CONFERIR=1`): motivos extras Cliente REVENDA
    (o BI tira o segmento) e "Loja fora do Varejo" (ex.: Guajará-Mirim no BI, mostrado à parte, não conta). Substituiu a seta vermelha
    antiga no /resultados. **Atacado** (`conferir_atacado`, na rodada das 18h do resultados_atacado ou `conferir`): BI = "Faturamento LOJAS" (1186672) do painel do Kleber (1186670; os outros 7 relatórios são "Vendas Guajará Região …"), por Vendedor (1669) filtrado nos 7 da equipe; o BI soma TODOS os tipos de preço. 1ª conferência: −2,51% a +0,83% (Camila Silva: 9 vendas com outro tipo). **Desde 29/11/2026 o Atacado pela API conta TODOS os tipos de preço da equipe** (TI: "pode contar") e cada venda que não é 4 ATACADO aparece na conferência como motivo informativo "Outro tipo de preço (conta)" (diferença 0, com cliente, nota e o tipo usado, para corrigir no Movere se errado). **Devolução emitida pelo cliente** (TI, 30/11/2026: notas 7480 −R$ 4.152 e 10040 −R$ 572 da Alyssandra em JI-PARANA): cliente empresa devolve com a nota DELE (nota de entrada de terceiros); a API só tem `NotasFiscaisEmitidas` (sem rota de notas de entrada, conferido no Swagger), então só o BI tem. `cb.devolucoes_do_cliente` pega as linhas NEGATIVAS do BI do Kleber cuja nota não é da API e vira nota de devolução (`_devolucao_do_cliente`); o `ler_api` do Atacado soma nas rodadas completas (até ontem) e a conferência mostra o motivo informativo "Devolução emitida pelo cliente (desconta)". Varejo, Televendas e Venda GM ainda não têm isso.
  · **Vendido ontem no Varejo** (TI, 05/12/2026; SQL **`48_varejo_ontem.sql`**: período `'ontem'` em `varejo_lojas`/`varejo_vendedores`):
    a rodada completa (6h40, pronta às 7h) grava o **dia útil anterior** (`dia_util_anterior`: segunda → sábado; no dia 1º lê também o último
    dia do mês anterior), com vendido, vendas e pneus por loja e vendedor (loja sem venda = zero). As rodadas de hora em hora não mexem.
    Página: faixa "📅 Vendido ontem" embaixo dos 4 cartões (ao lado do "Pneus no mês"; Vendido, Pneus, Ticket médio, Melhor loja) e colunas
    no ranking na ordem **Ontem · Hoje · Pneus ontem · Pneus hoje** (TI: pneus de ontem e de hoje lado a lado, no lugar que ele marcou; lojas, vendedores, total); as colunas de ontem em **vermelho clarinho** (`th.on`/`td.on`, rgba(239,68,68,.09)), as de pneus de hoje/mês em verde claro.
    No **Atacado** a coluna "Pneus hoje" fica logo depois do dia de hoje (último dos 5 dias úteis), antes do "Faturamento do mês". Sem o SQL 48 o robô avisa e segue sem o ontem; a página fica como antes.
    **Tabelas FROTAS LEVE (17), FROTAS TICKET LOG (14) e RECAPAGEM DIFERENCIADA (10)** (diagnóstico 05/12/2026, branch `diag-tabelas-varejo`):
    estão no filtro do BI do Jonathan (1111480) e no Varejo pela API (vêm com tipo de preço 1 VAREJO). Nov/2026 no BI: R$ 172.708 · R$ 109.417 ·
    R$ 6.017. Fora do Varejo nas 8 lojas só Licitação, B2 FLEET (Felipe) e notinhas tipo ATACADO (TI: deixar como está).
  · **Varejo pela 553 (antes)**: tipo 1/11 sem pneu de caminhão (pela medida) bate em 5 lojas (−2,2% a +2,0%), mas JI-PARANA, CACOAL e
    ARIQUEMES dão +14% a +18% (itens com nome que não diz o produto, "II E IPI EM GM", "COD FAB ANTIGO…", e sem família na API).

## Número repetido — branch `cadastro-sem-duplicado`

- `10_sem_numero_repetido.sql`: guarda cópia dos repetidos em `descontos_duplicados_apagados`
  (coluna `dados` jsonb, só admin pelo SQL Editor), apaga os repetidos (fica o liberado; senão
  o 1º cadastrado) e cria o índice único `descontos_numero_tipo_unico`
  (`lower(btrim(numero))` + tipo; `conc` fica de fora). Orçamento e O.S. com o mesmo nº podem.
- `cadastrardescontos.html` confere antes de salvar e mostra quem cadastrou e quando;
  App e página tratam o erro 23505 com aviso amigável.
- ⚠️ No App, "Excluir" apaga por número + tipo (apagaria os dois repetidos).

## Ligações das lojas — branch `ligacoes-lojas` + `ligacoes-vendedores`

- **Quem liga são os VENDEDORES DAS LOJAS** (não o televendas). Página `/ligacoes.html`
  (bloco "Ligações das lojas" do FOXNET).
- **Funções** (`perfis.papel_ligacoes`, SQL `15_ligacoes_vendedores.sql`), decisão do TI:
  · **Vendedor da loja**: vê SÓ os clientes dele (`ligacoes.responsavel_id`); só liga e preenche
    status, O.S., data do agendamento, motivo da perda e anotação. Sem Dashboard, sem histórico.
  · **Gerente da loja** (ex.: Wagner, MATRIZ): vê todos da loja, Dashboard e histórico; troca o
    responsável (`trocar_responsavel`, fica no histórico); põe vendedor de **férias** / volta
    (`vendedor_ferias`: os clientes em aberto dele vão para os outros; não recebe novos).
  · **Gerente de todas as lojas** (Jonathan, sem loja): vê tudo e **muda tudo** em todas as lojas (status, anotação, nome, nº do orçamento,
    responsável, férias). **Quem muda o cliente** (TI, 04/12/2026; SQL **`47_status_so_vendedor.sql`**, `mexe_no_cliente`): o **vendedor
    responsável**, o Jonathan e o admin. O **gerente da loja NÃO muda** status/anotação/nome/orçamento dos clientes dos vendedores (só acompanha,
    troca o responsável e põe de férias). `podeEditar`/`podeGerir` no ligacoes.html; `gerencia_loja` agora inclui o gerente de todas.
  · **Admin**: tudo; botão **👥 Usuários** (abre `/admin`) e aviso do robô no topo.
- **Férias com data de volta** (SQL `16_ferias_data_volta.sql`, `perfis.ferias_ate`): ao clicar em
  "Colocar de férias" o gerente escolhe o dia da volta (ou "Ainda não sei"). Na hora os clientes em
  aberto passam para os outros vendedores ativos e ele não recebe novos; no dia da volta
  `voltar_das_ferias()` (chamada pela divisão, o robô das 7h) o reativa sozinho. "Voltou: ativar" ativa antes.
  **Só os clientes DO DIA vão para os colegas** (TI, 15/12/2026; SQL **`67_ferias_so_clientes_do_dia.sql`**): antes as férias tiravam todos os
  clientes em aberto e a divisão só repassava os dos últimos 7 dias, então os antigos ficavam SEM DONO (CACOAL 12/12: 4 do Matheus, devolvidos pelo
  SQL 66). Agora só sai a lista do dia (cotações do dia útil anterior em diante; na segunda, sábado e domingo); os mais antigos ficam com o vendedor e
  estão lá quando ele voltar. **Folga de 1–2 dias: não usar "Colocar de férias"** (TI).
- **Robô nunca dá ponto ao vendedor**: o que o robô muda (venda achada no Movere, agendado no Kommo)
  aparece como "🤖 Sistema (Movere)" / "🤖 Sistema (Kommo)", é atualizado na própria linha (não exclui),
  e no Dashboard fica na coluna "🤖 Venda pelo sistema" (fora das "Vendas ganhas" do vendedor).
  **Dashboard só conta trabalho de pessoas com o cliente** (`ehSistema` no ligacoes.html): ficam fora
  do "Trabalhados", "Sem contato", tentativas e ranking os registros dos robôs (Movere/Analytics, Kommo),
  a "Divisão automática", a troca de responsável e as férias (decisão do TI). Não é preciso apagar dados.
- **Dias da cotação em ordem crescente** (19/11, 20/11, 21/11, "Os N dias"), decisão do TI.
- **Divisão automática** (`distribuir_ligacoes`): clientes sem responsável são divididos por igual
  entre os vendedores ativos (não férias) da loja, maiores valores primeiro; a sobra roda
  (`ligacoes_rodizio`: 29/3 → 10,10,9 e quem ficou com 9 recebe o extra da próxima vez).
  O robô chama depois de importar. Loja sem vendedor ativo: fica sem responsável (gerente vê).
- Colunas **Cotou** (primeiro nome de quem cotou no televendas; nomes iguais ganham a inicial:
  "Sabrina R", "Sabrina D") e **Responsável** (`perfis.apelido`, primeiro nome; só gerente/admin muda).
- **Primeiro acesso**: login = e-mail, senha inicial = o próprio e-mail (minúsculas);
  `perfis.trocar_senha` obriga a criar senha nova (≥ 8, diferente do e-mail) → `senha_trocada()`.
- Lista por **dia da cotação** (abre no mais recente com pendentes), abas Pendentes / Já liguei /
  Agendou / Venda ganha (loja) / Venda televendas / Todas, busca, filtro por quem cotou e por
  responsável, botões Ligar e WhatsApp (iguais aos de antes, com a mensagem pronta; não mudar, decisão do TI), histórico.
  Status pela função `marcar_ligacao` (registra quem e quando; vendedor só nos clientes dele).
  **"Venda ganha" só salva com o status E o nº da O.S.** (os dois; decisão do TI).
  `ligacoes.tentativas` conta os "Não atendeu" (o vendedor não lê o histórico).
- **"Venda ganha televendas"** (só o robô): o cliente comprou e a loja NÃO marcou "Venda ganha"
  (mesmo que tenha ligado) — decisão do TI.
- **Agendou** exige a **data do agendamento** (`ligacoes.agendado_para`); o agendado do Kommo
  (robô) fica sem data. Na aba Agendou a lista é pela data do agendamento (Atrasados / Hoje /
  Amanhã / Próximos 7 dias / Sem data / Todos + calendário), não pelo dia da cotação.
  **Venda perdida** exige **motivo** (`motivo_perda`, lista fixa + "Outro motivo" com obs).
  Perdida que depois compra → "Venda ganha televendas". SQL: `13_ligacoes_agenda_perda.sql`.
- **Formato planilha** (computador ≥ 900 px): tabela com as colunas da planilha do TI. Salva sozinho
  ao mudar a célula, com "↶ Desfazer" por 8 s. **Regras automáticas**: data → Agendou; motivo →
  Venda perdida; "Outro motivo" exige a Anotação; O.S. sozinha fica anotada até escolher "Venda ganha".
  Tentativas "Não atendeu (2x)"; da 2ª em diante o WhatsApp fica em destaque. Nova tentativa: opção "📞 Liguei de novo,
  não atendeu" no Status. **Máximo de 3 tentativas por ligação** (`MAX_TENT`, decisão do TI): depois o 📞 fica apagado e
  só vale o WhatsApp. **Anotação não conta como ligação** (`anotar_ligacao`, SQL `19_anotacao_sem_tentativa.sql`, que
  também corrigiu as tentativas a mais gravadas antes; cópia em `ligacoes_historico_ajuste_19`). Botão WA com o símbolo do WhatsApp.
  Status **"Aguardando retorno WhatsApp"** (`aguardando_wa`, SQL `20_aguardando_whatsapp.sql`): em aberto como "Retornar
  depois" (aba Já liguei, divisão, férias, Monitor, robôs). O SQL 20 acrescenta o status nas funções que já estão no banco.
  **Status livre** (decisão do TI): o vendedor muda qualquer status a qualquer hora, inclusive sair de "Venda ganha",
  "Venda perdida" e "Agendou" (salva sozinho, como planilha). Só o que o robô marcou (Venda televendas) fica travado.
  Ao sair de um status, o dado dele sai junto (O.S., data do agendamento, motivo): `marcar_ligacao` do SQL `22_status_livre.sql`.
  Pendentes ordenados pelo maior valor + total em aberto. Celular (< 900 px): cartões.
  **WhatsApp em 2 mensagens** (texto do TI, 24/11/2026): botão WA = mensagem 1 ("Olá, {cliente}! Aqui é {vendedor},
  da Fox Pneus {loja}. Vi que você fez um orçamento ontem/antes de ontem/no dia X do pneu {medida}… o que faltou para
  fecharmos…"; "Aqui é **o** Gilcimar / **a** Sabrina" pela coluna "Aqui é" do /admin, `perfis.artigo`, SQL `24_artigo_o_a.sql`;
  sem escolha fica sem artigo; desde 20/12/2026 o 🔐 Acessos SUGERE pelo primeiro nome e o TI confere em "✔ Conferir o/a"); botão (ícone do WhatsApp + alfinete de localização, meio a meio) = mensagem 2 com endereço e link do mapa da loja (`ENDERECO_LOJA`; PARINTINS = Manaus,
  XAPURI = Rio Branco, C.AUTO VLH = Vilhena), pisca depois da 1ª. O link do WhatsApp só leva 1 mensagem e
  precisa do clique em enviar (o botão WA é só o símbolo do WhatsApp; links por `api.whatsapp.com/send`, porque o `wa.me` estragava os emojis 📍 👇🏼): envio automático só com a API oficial do WhatsApp Business (paga) ou pelo Kommo.
  **Nunca prometer pneu separado nem horário reservado** (o estoque pode acabar; decisão do TI). Mensagens curtas.
- **Data do agendamento pelo Kommo**: o robô lê o campo **"Data da visita"** do lead e grava em
  `agendado_para` quando a lista está sem data ou com data mais antiga.
  **Medida do pneu** (`ligacoes.medida`, SQL `14_ligacoes_medida.sql`).
- **Nome do cliente** aparece sem o telefone que às vezes vem junto do Movere (`nomeCli`: tira
  sequências com 8+ dígitos; só na tela, o dado no banco não muda).
  **Corrigir o nome** pela tela: ✏️ ao lado do nome (vendedor responsável, gerente da loja, admin),
  `renomear_cliente` (SQL `21_editar_nome_cliente.sql`); fica no histórico como "Nome corrigido" e não conta
  como trabalho no Dashboard. O robô não sobrescreve (só insere clientes novos).
- **Histórico** na tela: só **admin** e **gerente da loja** (o gerente de todas as lojas não vê a
  coluna; o histórico só alimenta o Dashboard dele). Decisão do TI.
- **Paleta de cores** (🎨 ▾ no topo das Ligações): Claro / Escuro / Dispositivo + 15 cores + conta-gotas
  (cor própria). Guardada no navegador (`localStorage "lig_tema"`), sem login. Padrão = escuro com o
  vermelho Fox (igual a antes). As cores da página são variáveis CSS (`--bg`, `--s1`, `--ac`, `--th`...).
- **Na lista só ficam os 5 dias de cotação mais recentes** (`DIAS_NA_LISTA`), menos os **agendados**.
  O **Dashboard usa tudo** (decisão do TI) e tem a "Divisão por vendedor". Períodos: **1 dia** (a lista que
  entrou hoje = último dia de cotação), 7, 15, 30 dias e Este mês; botão "↻ Atualizar" com a hora da última busca.
- **Visão no Dashboard das Ligações** (TI, 09/12/2026; **embaixo de tudo**, no lugar das "Análises": regra do TI = melhoria nova do Dashboard vai lá embaixo, o que já existia fica em cima; `visaoLoja`/`visaoRede` no
  ligacoes.html): **Jonathan/admin com "Todas as lojas" = 🌐 Visão da rede** (nota de disciplina 0–100 por loja = trabalhou 35 + 1º contato no
  prazo 30 + ligações não atendidas retornadas 20 + registrou a venda 15, sem dado a parte sai e os pesos se ajustam; ranking com 🟢🟡🔴 do prazo;
  previsão = clientes dos últimos 7 dias em aberto × conversão real da loja em 30 dias (10+ fechados), faixa de 95% e valor pelo valor médio;
  semana × semana passada com ▲▼; alertas: loja < 30%, ligação sem retorno > 1 h, vendedor com 10+ em aberto) · **gerente da loja, ou uma loja
  escolhida = 🏪 minha loja hoje** (entraram hoje, ritmo × esperado 0% às 8h → 100% às 17h, 1º contato no prazo, vendas, previsão; ação agora:
  ligações sem retorno > 1 h, agendados de hoje, atrasados, maiores valores sem contato, 3ª tentativa → WhatsApp; por vendedor: fila, parados
  +24 h, 1º contato, no prazo, conversão, registrou hoje; 7 dias de % trabalhado e % que virou venda; motivos de perda; vendas não registradas).
  **Previsão separada** (TI, 09/12/2026; `previsao`): **orçamentos em aberto** (cotação da loja sem venda/O.S. e não perdida) e **ligações não
  atendidas em aberto**, cada grupo com a SUA conversão de 30 dias (10+ fechados); valor provável = Σ valor dos orçamentos em aberto × conversão;
  na rede: colunas Orçamentos em aberto · Valor · Conversão · Ligações em aberto · Conversão · Vendas prováveis · Valor provável, números clicáveis.
  **Prazo do 1º contato** (`PRAZO_H`): ligação não atendida 1 h, cotação 24 h, contado de `criado_em`. Cada visão tem "ℹ️ Como é calculado".
  **Clicar para entender o ocorrido** (TI, 09/12/2026): nome do cliente (`a.cli`) → se ainda está nos 5 dias da lista (`naLista`) abre na Lista
  (`FE_LIG.abrirCliente`); se já saiu, abre a **ficha** (`fichaCliente`: loja, responsável, origem, cotação, valor, entrou, situação, 1º contato no
  prazo e o histórico inteiro lido na hora). Vendedor (`a.vnd`) → lista dos clientes dele no período; loja (`a.lj`) → a visão "minha loja" daquela
  loja; alerta de ligações sem retorno → a lista delas. **Data início e data fim** no topo do Dashboard (`periodo = "faixa"`, `faixa.de/ate`,
  `fimPeriodo()`; mínimo 01/12/2026): o Dashboard é o histórico geral (não só os 5 dias da lista); se a faixa começa antes do que foi carregado,
  `DIAS` (agora `let`) cresce e a página busca de novo. **Datas só aplicam no botão "Ver"** (TI, 09/12/2026: digitar o ano aplicava no meio, "0020") e são conferidas (entre 01/12/2026 e hoje); atalhos **Ontem · Esta semana · Semana passada**.
- **Dashboard com todas as lojas e todos os vendedores** (TI, 09/12/2026): o quadro "Lojas" mostra as 8 lojas (`ENDERECO_LOJA`) mesmo sem
  cliente no período ("sem clientes no período", no fim) para quem vê todas; a "Divisão por vendedor" mostra todos os vendedores ativos de
  `vendedores_da_loja` (🏖️ de férias; "não recebeu cliente no período"), respeitando o filtro de loja.
- **Ligações mais rápidas** (TI, 09/12/2026: lista e Dashboard ficavam em "Carregando…"; SQL **`54_ligacoes_rapidas.sql`**): a regra de quem vê
  chamava `eh_gerente_da_loja(loja)` linha por linha; agora `(select ve_todas_ligacoes()) or responsavel_id = (select auth.uid()) or loja =
  (select loja_que_gerencio())` (o banco pergunta 1 vez por consulta), histórico igual, + índices `ligacoes_data_cotacao_idx` e
  `ligacoes_responsavel_idx`. Quem vê o quê não mudou (testado no Postgres local). Na página, `buscarTudo` pede o total na 1ª parte e as outras
  partes de 1000 vêm de 4 em 4 ao mesmo tempo.
- **`/admin`** (`public/admin.html`, só admin): cadastrar pessoa com função (vendedor / gerente da
  loja / gerente de todas), primeiro nome e loja; lote "Nome; e-mail; LOJA; função" com botão que
  preenche a equipe da Matriz + Jonathan; tabela para mudar função, primeiro nome, loja, férias e
  ativo (vendedor que sai da divisão passa os clientes para os outros); "Dividir clientes agora".
  Esquecer a senha: o admin manda o e-mail de recuperação pelo Supabase (Authentication → Users).
- Lojas = nomes do Estabelecimento no Movere: MATRIZ, C.AUTO PVH, ARIQUEMES, JI-PARANA,
  CACOAL, C.AUTO VLH, PARINTINS, XAPURI (= Rio Branco, Acre; Vilhena = C.AUTO VLH).
  As equipes de todas as lojas (vendedores e gerentes, 22/11/2026) estão em `EQUIPES` no `admin.html`
  (botão "Preencher com as equipes de todas as lojas").
- Robô `ligacoes_lojas.py` (workflow `ligacoes-lojas.yml`): **todo dia, inclusive sábado e domingo,
  7h, 10h, 15h e 18h** de Porto Velho (decisão do TI). Importa os dias ainda não importados
  (cotações de ontem: sábado → lista de domingo etc.; relatório 782403 com os filtros do dashboard
  782276), tira quem comprou no dia da cotação ou depois (vendas 742591), quem está nas 2 colunas
  de agendados do Kommo (etapas 6 e 7, com ou sem data) e telefone repetido; divide entre os
  vendedores; o dia D só entra **a partir das 6h de D+1** e só se tiver cotações (a data existe no
  calendário do Analytics mesmo sem dados; em 21/11 à 1h30 o 20/11 entrou com só 3 clientes);
  **confere de novo os últimos 5 dias** (`dias_para_revisar`, `DIAS_REVISAR`: cotações que chegaram
  atrasadas no Analytics ou dias que ficaram de fora entram depois, sem repetir); reconfere os últimos 30 dias (comprou → "venda_televendas"; pendente que aparece no
  Kommo → "agendou", a data vem depois).
  **Aviso de erro**: se na rodada das 18h algum dia ainda não chegou, a rodada termina com ERRO →
  o GitHub manda e-mail ao dono do repositório (só em erro) e o admin vê o aviso vermelho no topo
  das Ligações (`robo_execucoes`). Começa nas cotações de 17/11/2026 (`INICIO`; os 5 dias antes de 22/11, decisão do TI).
  Segredos: `ANALYTICS_LOGIN`, `ANALYTICS_SENHA`, `SUPABASE_SERVICE_KEY`, `KOMMO_TOKEN`.
- **Cotações dos VENDEDORES DAS LOJAS** (decisão do TI, 25/11/2026; SQL **`31_ligacoes_cotacoes_loja.sql`**): além das do
  televendas, entram as cotações feitas nas **8 lojas** (FOX-GM, MANAUS, RECAP-PVH, RECAP-VLH e ATACADO ficam fora), **todas**,
  desde `INICIO_LOJA` (24/11/2026). O robô roda o relatório 782403 também SEM o filtro do dashboard 782276; nas cotações da
  loja o "NomeOperador" vem "Não informado" e quem cotou vem na coluna **"Vendedor"** (nome completo do Movere).
  **Quem cotou é o responsável** (Cotou: Edileia · Responsável: Edileia), sem divisão. Cotação do **gerente**, de vendedor de
  férias/desativado ou de nome **não reconhecido** → divisão automática. Reconhecer: `casar_vendedor` (1º `perfis.nome_movere`,
  escolhido no /admin; senão todas as palavras do nome cadastrado estão no nome do Movere e só 1 pessoa da loja bate).
  Mesmo telefone nas duas: fica a da loja. `ligacoes.origem` ('televendas' | 'loja'): coluna **Origem** e filtro
  "Origem: Loja / Origem: Televendas" na lista e no Dashboard (cartão "Origem das cotações" com as duas separadas). Venda achada
  pelo robô numa cotação da loja aparece como "Venda pelo sistema (Movere)". Preço garantido: **loja 3 dias, televendas 7 dias**
  (roteiro da Fernanda). Nomes vistos ficam em `ligacoes_nomes_movere` (só admin lê): o **/admin** mostra "⚠️ Vendedores do
  Movere que o sistema não reconheceu" com "É quem?", a coluna "Nome no Movere", e as Ligações do admin mostram uma faixa amarela.
  Sem o SQL 31 o robô segue só com o televendas.
  **Só a equipe da loja** (TI, 03/12/2026; `quem_cotou` no `ligacoes_lojas.py`): cotação do **vendedor da loja** → ele; do **gerente da loja**
  (Wagner, Elaine, Luciana, Márcia, Jorge, Beatriz, Raimundo/XAPURI, Alex/PARINTINS) ou de vendedor de férias/desativado → divisão; de **quem não é
  vendedor nem gerente da loja** (atacado, televendas, outro setor, nome não reconhecido) → **não entra**, e o que já estava na lista sai
  (`fora_controle`, histórico "Cotação de quem não é vendedor nem gerente da loja"). Loja sem ninguém cadastrado → divisão (não perde).
  No /admin, "É quem?" liga o nome do Movere à pessoa: as cotações dos últimos 5 dias entram na rodada seguinte.
  **"🚫 Não vai para os vendedores"** (SQL **44**, `ligacoes_nomes_movere.ignorar`): opção no "É quem?" do /admin; o nome sai do aviso amarelo
  (Ligações e /admin) e fica em "Marcados como não vai" com ↩ Desfazer. Escolher uma pessoa depois → as próximas cotações vão para ela.
- **Sem cotações do televendas desde 01/12/2026** (decisão do TI): `SEM_TELEVENDAS_DESDE`/`entra_na_lista` no `ligacoes_lojas.py`: rodadas a partir de 01/12 só importam as cotações das LOJAS (`origem='loja'`). As do televendas que já estavam na lista continuam (reconferência de venda e Kommo). O relatório do televendas ainda é lido (separa as das lojas e completa a medida).
  **Interruptor no /admin** (TI, 03/12/2026; SQL **`45_televendas_nas_ligacoes.sql`**, tabela `ligacoes_config`, RPC `admin_televendas_ligacoes`):
  "📞 Cotações do televendas vão para as Ligações? Sim / Não" (padrão Não). Cotação do televendas = Operador Telemarketing preenchido. Com Sim
  (`televendas_desde` no robô) entram as do televendas de ONTEM (dia em que ligou − 1) em diante, divididas entre os vendedores; as que já saíram
  não voltam. A origem "Televendas" volta ao filtro das Ligações quando há alguma na lista. Sem o SQL 45 o quadro não aparece e fica Não.
  **SQL 39** (rodado 01/12: saíram 422) tirou as do televendas de 30/11 sem trabalho de pessoa (cópia em `ligacoes_removidas_39`). **SQL 40** `ligacoes.fora_controle`: as 52 já trabalhadas saem da LISTA (`naLista`, Fernanda `meus()`, avisos) mas o trabalho continua no Dashboard.
- **📞 Ligações NÃO ATENDIDAS das lojas** (TI, 02/12/2026; SQL **`42_ligacoes_nao_atendidas.sql`**, robô **`ligacoes_voip.py`**,
  job `voip` do `sync-televendas.yml`, toda rodada de resultados): o telefone das lojas é da Brasil Digital (painel newave,
  `brasildigital.newave.cloud`), que **não responde fora do Brasil**: quem busca é a **Edge Function `ligacoes-voip` do Supabase**
  (São Paulo; código em `supabase/functions/ligacoes-voip/index.ts`, colado pelo TI no painel do Supabase; segredos
  `NEWAVE_USUARIO`/`NEWAVE_SENHA` nas Edge Function Secrets; só responde à chave de serviço). Login `POST /api/v1/login`
  {username, password}; relatório `POST /api/v1/cdrs/3/incoming?startsin=…&endsin=…` (data como o navegador escreve, GMT-0300;
  GET dá 404). Campos: `source` (quem ligou), `disposition` (ANSWERED · NO ANSWER · IVR = "Retida na URA"), `cdrTrunk.name`,
  `callDate` (hora local com "Z" no fim). Entra **NO ANSWER e IVR** dos troncos MATRIZ, CENTRO_AUTO_PVH, CENTRO_AUTO_VLH, JIPARANA,
  CACOAL e ARIQUEMES (`TRONCO_LOJA`); **RECAPAGEM fica fora**; Xapuri e Parintins/Manaus depois. Número atendido depois no mesmo dia não
  entra (e, se já estava na lista sem ninguém mexer, sai: `fora_controle`); várias perdidas do mesmo número = 1 (hora da última);
  número já em aberto na lista não entra. `origem='ligacao'`, cotacao `LIG-AAAAMMDD-<8 dígitos>`, cliente "Cliente", divisão um a um
  (`distribuir_ligacoes`). Dias: hoje e 2 antes, desde 01/12/2026. Na tela: embaixo do nome "📞 Ligação não atendida 14:04" ou
  "☎️ Retido na URA 07:39"; Cotação e Cotou "S/C" (✏️ escreve o nº do orçamento: `informar_orcamento`, histórico "Orçamento: S/C → N",
  não conta como trabalho); WhatsApp com o texto do TI ("Oi! Aqui é…, da Fox Pneus 🦊 Vi sua ligação…") já com o endereço da loja
  (TI 02/12/2026: igual aos orçamentos, em 2 mensagens: o texto termina em "📍 Segue o endereço da nossa loja:" e o botão 📍 manda o endereço). Coluna Motivo da perda com largura fixa e "Escolher motivo…". **Ligação sem ação pisca em vermelho** (`piscaLig`: status Pendente e sem anotação; a linha inteira, ou o cartão no celular, até o vendedor mudar o status ou anotar). Origens: **"Cotação loja"** e **"Ligação não atendida"** (a opção Televendas saiu). O SQL 42 tirou da lista
  (`fora_controle`, cópia em `ligacoes_fora_42`) todas as cotações do televendas, menos as **agendadas por alguém da loja**
  (agendado pelo robô do Kommo também saiu). **Dashboard só desde 01/12/2026** (`DASH_DESDE`), datas "1/12". Conferido 01/12: 63
  recebidas, 10 entram (MATRIZ 6, C.AUTO PVH 2, CACOAL 2 com 1 da URA), igual ao CSV do painel. Testes: `python tests/test_ligacoes_voip.py`.
  **Ligações sempre EM CIMA** na lista (TI, 02/12/2026; `ordLig`: a mais antiga primeiro), depois as cotações da loja (Pendentes pelo maior
  valor). Domingo e sábado à tarde (o robô não roda): a rodada de segunda 7h45 lê os 2 dias antes e as ligações entram no dia em que o
  cliente ligou (ex.: chip "dom"), inclusive as da URA. Senha do painel trocada pelo TI em 02/12/2026 (só `NEWAVE_SENHA` no Supabase;
  o GitHub não tem a senha do painel).
- **📞 Rio Branco (XAPURI) nas ligações não atendidas** (TI, 05/12/2026; `ligacoes_voip.py`, sem SQL novo): Rio Branco é da **Directcall**
  (painel.directcallsoft.com, conta XAPURI PNEUS). API documentada em docs.api.directcall.com.br (Confluence público; diagnósticos
  `diag_directcall_docs.py`/`diag_directcall_api.py` na branch `diag-tabelas-varejo`): `POST api.directcallsoft.com/request_token`
  {client_id, client_secret} = usuário/senha "Directcall APP/API/Gestor" (usuário **Robô Ligações**, administrador; segredos
  `DIRECTCALL_USUARIO`/`DIRECTCALL_SENHA`) → access_token de 1 h. `/extrato/list` `tipoFiltro=3` (não atendidas) responde "contratar com
  posvendas", MAS o **HELPER do painel** (`/consumivel/relatorio/ligacoes-recebidas-nao-atendidas/access_token/<tok>/dataInicio/AAAA-MM-DD_00-00-00/
  dataFim/…/qtd_por_pagina/1000`, documentado em "Histórico de Telefonia na sua aplicação - HELPER") entrega a tabela; `ler_relatorio_dc`
  lê as colunas Origem Número e Data Inicio. "Destino não atendeu" e "Destino indisponível" = não atendida; as atendidas (`ligacoes-recebidas`)
  servem para "atendida depois". Cada telefonia é decidida sozinha (`escolher` por fonte). Tronco interno `DIRECTCALL_XAPURI` → loja XAPURI.
  Sem os segredos, Rio Branco fica de fora sem erro. **Desde 09/12/2026 pela API oficial** (o TI contratou o recurso "ligações perdidas" na Directcall, R$ 19,90): `/extrato/list` tipoFiltro=3 (não atendidas) e 2 (atendidas), `buscar_extrato_dc` (data_inicio na hora de Brasília, −2 h); se a API falhar, o robô usa o relatório do HELPER de reserva e o registro mostra "Rio Branco: N dia(s) pela API oficial, N pelo relatório do painel". Teste sem gravar: diag-api-varejo.yml parte **24**. 1º teste (02 a 04/12): 9/15/14
  recebidas não atendidas → 3/5/3 entram. Hora: o painel mostra Brasília; o robô tira 2 h (`DC_FUSO`, hora de Rio Branco, TI 05/12/2026) e pede o dia de Rio Branco (02:00 a 01:59 de Brasília). Falta Parintins/Manaus.
- **Mesma venda + cotação atrasada** (TI, 20/12/2026; SQL **`77_ligacoes_mesma_venda.sql`**: status `mesma_venda` + coluna `mesma_venda_de`):
  as lojas achavam pendências "voltando" em dias já zerados (14/12, 15/12). Diagnóstico (08–18/12): 128 de 1.509 cotações da loja entraram 2+ dias
  depois; 104 do BI parado em 09–10/12, 16 do MESMO cliente (a cotação irmã só entrava depois que a outra virava venda) e 8 atrasos pequenos do BI.
  A lista vem do BI 782403 porque a cotação aberta na API não traz nome/telefone (só ~19%). **Cliente com várias cotações que comprou = 1 venda só**
  (`juntar_mesma_venda`, `venda_da_irma`, `mapa_vendidos` no `ligacoes_lojas.py`): o robô deixa "Venda ganha televendas" só na cotação que virou a
  O.S. (ou a mais nova) e as outras do mesmo telefone **e da MESMA medida** (TI, 20/12/2026: cotou 175/70R14 3 vezes e comprou 175/70R14 → junta;
  medida diferente = outra necessidade e CONTINUA PENDENTE: o robô não marca "Venda televendas" nela, nem quando chega atrasada,
  `outra_medida_comprada`; sem medida = como antes; `mesma_medida`. Ex. do TI: 1 175/75R14 · 2 265/65R18 · 3 265/65R18 comprou → 3 venda,
  2 "✅ Venda realizada no orçamento 3 · O.S. X" (a O.S. quando a loja marcou), 1 pendente) feitas ATÉ o dia da venda viram "✅ Mesma venda da cotação N" (também quando a LOJA marcou
  "Venda ganha"); cotação atrasada desse cliente já entra fechada (`escolher_novas(..., tel_vendidos)`, motivo `mesma_venda`); cotação feita DEPOIS
  da compra é negociação nova e fica aberta. Só o robô marca; travada na tela (`travadoSt`); fora do Dashboard (`ehMesma`) e em `FECHADOS`.
  **Cotação atrasada no dia de hoje** (`marcarDiaLista`/`diaL`/`chegouTxt` no ligacoes.html): o normal é o dia D entrar no D+1 (sábado entra no
  domingo, normal); a que entrou 2+ dias depois aparece no chip do dia em que ENTROU com "🆕 chegou hoje · cotação de DD/MM" (+ "preço vencido,
  cotar de novo" se passou do prazo: loja 3 dias, televendas 7). A data da cotação não muda (WhatsApp, Dashboard). Ligação não atendida fica no dia
  da ligação. Sem o SQL 77 o robô segue como antes. Testes: `test_mesma_venda_*` em `tests/test_ligacoes_lojas.py`.
- **Agendamento do Kommo só vale para o televendas** (TI, 11/12/2026; `usa_kommo` no `ligacoes_lojas.py`): cotação da loja e ligação não
  atendida NÃO saem da lista nem viram "Agendou" pelo Kommo (nem a data da visita); só o "Agendou" que o próprio vendedor marcar. As que o robô
  do Kommo já tinha marcado voltam para Pendente (passo 1a, `status_por` "Robô (Kommo)" → "Robô (Sistema)", histórico; 7 em 11/12/2026).
- **🅱️ Plano B quando o BI não atualiza** (TI, 11/12/2026: o BI 782403 parou e as cotações de 09 e 10/12 não entraram; `cotacoes_movere.py`,
  chamado pelo `ligacoes_lojas.py`, sem SQL novo): nos dias fechados (D+1 6h) de seg–sáb em que o BI trouxe menos de 400 cotações das lojas
  (`LIMIAR_BI`), o robô conta as cotações na **API do Movere** (`ConsultaOrcamentos` **status 5 = cotação**, as 8 lojas); se a API tiver mais
  que 125% do BI + 20 (`dias_incompletos`), as cotações que faltam vêm do Movere: nº, loja, dia, vendedor (`comercial.nomevendedor` = a coluna
  "Vendedor" do BI), valor e medida pela API; **telefone e nome pela Rotina 11** (Relatório de Ordens de Serviços, Exibir = Cotação: POST
  `/foxpneus/rot.mvc/RelatorioDeOrdensDeServicosDoFastCheckup/Emitir` com `ConsiderarOrdensDeServicos: "cotacao"` e GET `.../Baixar` = PDF, lido
  pela posição das colunas com pdfplumber; o telefone digitado na cotação vem junto do nome) e, se o cliente tem cadastro (vem o código no
  lugar), o telefone do cadastro na API. Sem telefone fica fora. Depois segue igual ao BI (quem cotou, divisão, comprou, Kommo). Conferido em
  08/12/2026: 761 cotações das 8 lojas na API = Rotina 11; das 714 também no BI, telefone igual em 618 + 88 pelo cadastro, vendedor igual em 711.
  Se a API ou a Rotina 11 falharem, segue só com o BI. O navegador só é instalado quando o plano B precisa. Monitor: `detalhes.plano_b`.
  **Cotação do televendas fica FORA do plano B** (TI, 14/12/2026: em 09–10/12 a Fernanda, IA do televendas, e as operadoras apareceram no /admin
  como "vendedores não reconhecidos"): na API as cotações do televendas vêm junto com as das lojas; `do_televendas` (cotacoes_movere.py) tira a
  que tem `comercial.idoperador`, ou vendedor "FERNANDA" (IA) ou operadora de `televendas_config.OPERADORES` (todas as palavras do nome). Cotação
  do televendas só vai para as Ligações pelo botão "Sim" do /admin. SQL **`65_nomes_movere_sem_televendas.sql`** tirou esses nomes da lista e criou
  `admin_nome_nao_vai(loja, nome, valor)` (só admin): o "🚫 Não vai para os vendedores" do /admin salva por ela (sem ela, update direto como antes).
  Testes: `python tests/test_cotacoes_movere.py`.
- **Aviso amarelo "o robô das ligações não roda há N h"** (`avisoRobo`): só aparece se faltou uma rodada que já devia ter acontecido
  (≈ 7h, 10h, 15h, 18h de Porto Velho, 1 h de folga). Antes, com 7 h sem rodar, aparecia toda noite e de manhã cedo sem problema.
- **As planilhas do Google (Apps Script) continuam funcionando** — decisão do TI.
- SQL: `12_ligacoes.sql` (tabelas, `minha_loja()`, `ve_todas_ligacoes()`, `marcar_ligacao()`,
  `senha_trocada()`), 13, 14 e **`15_ligacoes_vendedores.sql`** (funções, responsável, férias, divisão).
- Testes: `python tests/test_ligacoes_lojas.py` e `python tests/test_avisos_ligacoes.py`.
- `sb_get` busca em partes de 1000 (o banco entrega no máximo 1000 linhas por vez).

## 🏆 Resultados Fox Pneus — branch `resultados-fox`

- Página **`/resultados`** (`public/resultados.html`, rewrite no `middleware.js`; bloco "Resultados Fox Pneus" no FOXNET).
  Pede o login (o mesmo das Ligações e do App; qualquer perfil **ativo** lê; decisão: o repositório é público, sem
  login qualquer um leria os números com a chave anon). Abas: **Resultado Televendas** (abre `/televendas.html`),
  **Resultado Varejo · Geral**, **Resultado Atacado** (`/atacado`) e **Truck** ("em breve").
  **Barra de abas única** (`public/resultados-abas.js`, pedido do TI 25/11/2026): a mesma em /resultados, /atacado e no
  Televendas (só quando veio de Resultados: `?resultados=1`, guardado na aba), presa no topo. Aba nova: só mexer na lista `ABAS`.
- **Símbolos 3D no início** (TI, 22/12/2026: imagens dele, "só os símbolos sem fundo, parecendo algo surreal"): `public/img/res-televendas|varejo|
  atacado|truck.webp` (fundo tirado, ~25 KB cada) nos cartões do início do /resultados, flutuando devagar (`ic-flutua`, cada um num tempo), com brilho na cor
  de destaque e sombra que respira; no mouse sobe e cresce; o Truck (em breve) fica apagado; parado para quem pede menos movimento. O `middleware.js`
  libera `/img/` no endereço fox-resultados. Os cartões do início mostram só o símbolo e o nome (TI, 22/12/2026: sem o texto explicativo).
- **Meninas do Televendas no cartão do início** (TI, 22/12/2026): a ilustração da equipe (fundo e o texto "TELEVENDAS FOX PNEUS" tirados) virou o `res-televendas.webp` do cartão "Resultado Televendas" (no lugar do fone); e também ao lado do título da página do Televendas, **animada como um GIF** (TI, 22/12/2026: as 3 em pé pulam uma depois da outra, a sentada digita): cada menina é uma imagem `public/img/tv-base|m2|m3|m4|maos.webp` (~43 KB no total; um WebP animado dava 470 KB) e o CSS `.tv-equipe` faz o movimento. Calendário, 📈 Estatísticas e ✅ Validação continuam sempre à direita (`.tv-cab` com `flex:1 1 0`; no celular < 700 px o título ocupa a linha).
- **Varejo** (decisão do TI: base = **rotina 553**, com o dia de hoje): Vendido hoje, no mês, meta, falta (e por dia,
  contando seg–sáb), ticket médio; **ranking das lojas** (hoje, clientes, mês, meta, %, falta, clientes, ticket, itens);
  clicar na loja mostra os **vendedores** (a soma bate com a loja: ✅). **Metas**: admin e **gerente de todas as lojas** (Jonathan;
  SQL `29_metas_varejo_jonathan.sql`, `edita_metas_varejo()` = `ve_todas_ligacoes()`; decisão do TI 25/11/2026), botão ✏️ Metas na página
  (`varejo_metas`). Sem metas, mostra "sem meta". **Dias úteis** igual ao Televendas: no ✏️ Metas, calendário do mês;
  clicar no dia marca feriado (domingo nunca conta). Feriados gravados em `varejo_metas` com `loja = 'feriado_DD'`.
  **% desejado do dia** (regra única do TI, 25/11/2026, vale para Televendas, Varejo e Atacado) = dias úteis **já fechados**
  (até ontem) ÷ dias úteis do mês; ex.: 23 dias úteis, em 24/11 fecharam 17 → 17/23 = 73,9%; mês fechado = 100%.
  % meta **verde** se ≥ desejado, **vermelho** abaixo.
  Ícone de pneu em SVG (`PNEU`; o emoji 🛞 não aparece no Windows). Em cima só "Atualizado em…"; as explicações
  ficam em "🔻 Mais informações sobre atualização", lá embaixo (pedido do TI, 25/11/2026). Página até 1700 px de largura.
- **Seta vermelha lá embaixo** (pedido do TI): a 553 até ontem (mês − hoje) comparada com o Analytics
  "Jonathan - Faturamento Varejo" (1111480), por loja, com os motivos: **REVENDA** (o Analytics tira, a 553 não tem o
  filtro) com o código do cliente, nota, dia e vendedor; o que sobrar vira "Diferença sem explicação automática".
  Tudo batendo: "✅ Conferido com o Analytics".
- Robô **`resultados_varejo.py`** (workflow `resultados-varejo.yml`). **Horários (decisão do TI, 25/11/2026)**: de dia, acordado
  **depois** do sync-televendas (Televendas primeiro, TI 27/11/2026) das **7h45, 10h45, 13h45, 15h45 e na rodada das 18h** (seg–sáb,
  ≈ 3 a 12 min, pronto ≈ :15 a :25 e ≈ 17h45), lê o **"hoje" + os pneus de hoje** das 8 lojas (modo `hoje`;
  `pneus_hoje`, TI 27/11/2026: "os pneus sobem durante o dia"; sem pneus de hoje a linha fica vazia, nunca o número de outro dia);
  **depois do Sync das 17h45 (≈ 18h10) o completo** (`acordar-robos` com `modo=completo`): mês + pneus + conferência com o Analytics. O cron das
  **19h10** fica de reserva (o GitHub atrasa: em 26/11 rodou à 0h58 e pulou os pneus). `decidir_modo`: 18h ou mais, sem retrato do mês ou
  retrato mais velho que o dia útil anterior → completo. À mão: entrada "modo". A página soma **mês (retrato) + hoje** quando o
  retrato é de antes de hoje (`somarHoje` no resultados.html, pneus também; a seta vermelha muda 1x por dia). Cada loja é **gravada
  assim que chega** (`gravar_loja`); "hoje" sem relatório **não vira zero** (fica o último número; `sem_hoje`). `situacao`: até 2
  problemas = ok com aviso (🟡), mais = erro; "hoje" sem relatório antes das 10h não conta. Gera a 553 **loja por loja**
  (no completo). **Rodada do dia rápida** (TI, 28/11/2026): cada relatório leva ≈ 45 s só para marcar os filtros (o Movere responde em
  2–7 s), então o modo `hoje` gera **1 relatório com as 8 lojas** + 1 dos pneus (`separar_por_loja`: total pelo "Resumo por
  Estabelecimento", vendedores ligados à loja pelo retrato do mês, `mapa_vendedores`); loja cuja soma dos vendedores não bate (ou sem
  venda ainda) é lida sozinha como antes (`juntas` nos detalhes). **API do Movere NÃO serve para o Varejo** (conferido 28/11/2026, nov até
  27/11): a nota traz vendedor e `tipopreco` (tipo de preço: 1 e 11 = VAREJO), mas não a tabela de preço (Atacado = 2 ATACADO e 5 ATACADO
  PREMIUM) nem a família; MATRIZ, C.AUTO PVH, C.AUTO VLH e PARINTINS batem (99,5–99,9%), JI-PARANA, CACOAL, ARIQUEMES e XAPURI dão 130–159%.
  Página: **sem ticket médio** e **sem itens** (pedidos do TI), "Clientes" virou **"Vendas"** (hoje e mês) e **pneus de hoje** em 3 lugares
  (TI, 28/11/2026): cartão "Vendido hoje" ("N vendas · N pneus"), cartão "Pneus no mês" ("Hoje: N pneus") e coluna **"Pneus hoje"** no ranking
  (loja, vendedor e total). Ranking enxuto (TI, 28/11/2026): **Loja · Hoje · Pneus hoje · Mês · Meta · % meta · Falta** (saíram "Vendas hoje",
  "Vendas mês" e a coluna Pneus do mês com barrinha/selos; os pneus do mês ficam no cartão "Pneus no mês"), números centralizados e letra maior.
  Filtros em `varejo_filtros.py`: 8 lojas, 13 tabelas de preço (`TABELAS_VAREJO`; ATACADO, ATACADO PREMIUM, AMAGGI e
  GK fora), 11 famílias, **"Frete compõe valores totais"** marcado (assim bate com o Analytics). O Movere lembra os
  filtros do login: o `sync_televendas.py` limpa lojas/tabelas/famílias/frete antes de cada relatório (não afetar o
  televendas). Registro público só com contagens. `DRY_RUN=1` testa sem gravar.
- **Movere lento** (26/11/2026): os relatórios que falham variam a cada rodada ("respostas: 0", o Movere não devolve).
  Varejo e Atacado esperam até **120 s** (o "hoje"/dia, 60 s), dão **20 s de pausa** antes da 2ª tentativa e, no fim,
  fazem uma **2ª volta** só com o que falhou, com login novo após 1 min. `PYTHONUNBUFFERED=1` deixa a hora real no
  registro ("respostas: N em Xs"). Tempo-limite: Varejo 60 min, Atacado 45 min.
- **🛞 Pneus** (pedido do TI, 24/11/2026; coluna ao lado de "Clientes mês", na loja e no vendedor): mais uma 553 por loja
  só com as famílias de pneu (`FAMILIAS_PNEUS`: DUNLOP, FAMÍLIA PASSEIO PIRELLI, MULTIMARCAS CAR, PASSEIO BRIDGESTONE,
  PNEUS IMPORTADOS CAR) → pneus vendidos no mês (`pneus`) e em quantas vendas (`pneus_vendas`). Conferido em 25/11/2026 com a regra do TI
  ("pneu = item com medida no nome", ex.: 175/75R14, 185/65R15, 205/60R17, LT265/70R16, 31X10.50R15) no Analytics, item por
  item: **igual nas 8 lojas** (nenhum item de pneu fora dessas famílias e nenhum item dessas famílias sem medida). O filtro
  de aros da 553 NÃO serve (deu números negativos). A rodada passa a
  levar ≈ 20 min. SQL **`27_varejo_pneus_metas.sql`**: colunas de pneus + metas de nov/2026 (total R$ 4.500.000;
  MATRIZ 800 mil, C.AUTO PVH 680, JI-PARANA 680, CACOAL 620, PARINTINS 530, XAPURI 480, ARIQUEMES 410, C.AUTO VLH 300).
  Sem o SQL 27 o robô grava sem os pneus (não quebra).
  **Metas de pneus** (TI, 25/11/2026; SQL **`28_varejo_metas_pneus.sql`**: `varejo_metas.meta_pneus/super_pneus/mega_pneus`;
  nov/2026: total Meta 7.840 · Super 8.970 · Mega 9.720): na coluna Pneus "vendidos / Meta", % (verde no ritmo do dia,
  vermelho abaixo), barrinha com 3 marcas, "faltam N p/ Meta|Super|Mega" e selo da faixa (✅ Meta · ⭐ Super · 🏆 Mega);
  mouse em cima: vendas e projeção "no ritmo de hoje". Cartão "Pneus no mês" com o total da rede. Lançadas no ✏️ Metas
  (3 caixinhas por loja). Vendedor: só o número (sem meta por vendedor).
- SQL **`26_resultados_varejo.sql`**: `varejo_lojas`, `varejo_vendedores` (periodo `mes`/`hoje`), `varejo_conferencia`,
  `varejo_metas`, `perfil_ativo()`. Testes: `python tests/test_resultados_varejo.py`.
- Conferido em 24/11/2026 (01 a 21/11): 6 lojas batem no centavo com o Analytics; a diferença das outras é REVENDA
  (devoluções/vendas de clientes com segmento REVENDA). Segmento REVENDA não existe como filtro na 553 (procurado nas 21 listas).

- **Ranking com cores** (TI, 18/12/2026): colunas **Loja · Hoje (faturamento) · Mês (venda) · Meta (vendas) · Hoje (pneus) · Mês (pneus) · Meta (pneus)**
  (saíram Ontem, Pneus ontem, % meta e Falta; o ontem fica na faixa "📅 Vendido ontem"). A **letra** do Mês (venda e pneus) tem a cor pelo ritmo do dia
  (`nivel`): vermelho abaixo do desejado · verde no ritmo da Meta · azul no ritmo da Super · roxo no ritmo da Mega (valor ÷ alvo ≥ % desejado). Venda:
  Super = Meta + 10%, Mega = Meta + 20% (como o Televendas); pneus: Meta/Super/Mega do ✏️ Metas. Mouse no número mostra o % e as metas. Na faixa do
  ontem, "Ticket médio" e "Melhor loja" viraram **🏆 Melhor faturamento loja** e **Melhor loja venda de pneus** (mais pneus ontem).
- **Sem a Fernanda nos Resultados** (TI, 23/12/2026: "quando precisar novamente"): o `fernanda.js` não é carregado no `resultados.html` (Início, Varejo e Rede; linha comentada no fim, para voltar é só descomentar). Televendas e Atacado continuam com ela.
- **Mega em rosa choque, pulsando como as Ligações** (TI, 23/12/2026): no ritmo da Mega o número do Mês fica **rosa choque #FF1493 fixo** e só a **célula do ranking** no ritmo da Mega (TI, 23/12/2026: "no quadrado"; venda e/ou pneus; `.rank td:has(.nv.rx)`, sem barra) e os **cartões** "Vendido no mês"/"Pneus no mês" (`.k:has(.nv.rx)`, `.k:has(.pc-num.rx)`) pulsam com o fundo rosa choque (cartões com a barra rosa à esquerda; `@keyframes pulsaMega`, 1,2 s, igual ao `piscaLig` das ligações não atendidas); parado para quem pede menos movimento; antes roxo. Vermelho, verde e azul iguais.
- **Super em azul claro pulsando** (TI, 23/12/2026): igual à Mega, no ritmo da Super a célula do ranking (venda e/ou pneus; `.rank td:has(.nv.az)`) e os cartões "Vendido no mês"/"Pneus no mês" (`.k:has(.nv.az)`, `.k:has(.pc-num.az)`, barra azul à esquerda) pulsam com o fundo azul claro (`@keyframes pulsaSuper`, 1,2 s; rgba(56,152,255) de .10 a .38, barra #3898FF; o TI testou um azul mais forte no mesmo dia e voltou para o claro); o número fica azul fixo. Vermelho e verde sem pulsar.
- **Sem pisca-pisca no Varejo** (TI, 29/12/2026, muda os 2 itens acima): no ritmo da Super e da Mega fica SÓ a cor da letra (azul #2563EB / rosa
  choque #FF1493); a célula do ranking e os cartões "Vendido no mês"/"Pneus no mês" não pulsam mais nem ganham fundo ou barra (`pulsaMega`/`pulsaSuper` saíram).
- **Super e Mega do faturamento opcionais** (TI, 21/12/2026; SQL **`81_varejo_super_mega_venda.sql`**: `varejo_metas.super_venda`/`mega_venda`):
  no ✏️ Metas, embaixo da meta de cada loja, 2 caixinhas "Faturamento: Super · Mega" (o vazio mostra o padrão como dica). Vazio = como antes
  (Super = Meta + 10%, Mega = Meta + 20%); Mega vazia nunca fica abaixo da Super escolhida (`megV` = maior entre Meta + 20% e Super + 10% da Meta).
  A cor do Mês (ranking, total e cartão "Vendido no mês") e o "passe o mouse" usam esses valores (`supV`/`megV`, `T.sup`/`T.mega`). Sem o SQL 81
  salva a meta e avisa que falta rodar o 81.
- **Etiquetas ✅ Meta · ⭐ Super · 🏆 Mega maiores** (TI, 23/12/2026; `pneus-card.js` `.pc-faixas span` 13 px; etiquetas e a linha "Faltam…" em negrito forte, 900, e as etiquetas com a MESMA cor da linha "Faltam…": `color:inherit`, antes pegavam o cinza do `.k span`): do mesmo tamanho da linha "Faltam N pneus para a Meta" no cartão "Pneus no mês" do Varejo.
- **Selo do cartão "Pneus no mês"** (TI, 18/12/2026; `pneus-card.js`): antes da Meta batida mostra "67% da Meta · desejado 63%", **verde** no ritmo
  (% ≥ desejado) e vermelho abaixo (antes ficava sempre vermelho e parecia erro). As contas não mudaram.
- **Linha entre as colunas do ranking** (TI, 18/12/2026): `.rank th/td:nth-child(n+3)` com borda à esquerda (da coluna Hoje em diante, lojas e vendedores).
  **Letra maior em tela cheia** (mesmo dia): no computador (≥ 1200 px) o ranking usa `clamp(18px,1.25vw,22px)` nos números e nas lojas (vendedores 14–17 px), cabeçalho 14 px; celular igual a antes.
- **Cartões do mês com a cor do ritmo** (TI, 18/12/2026): "Vendido no mês" e "Pneus no mês" com o número na cor do `nivel` (vermelho/verde/azul/roxo, as mesmas regras do ranking) e a linha "● no ritmo da …"; `cartaoPneus` aceita `nivel`/`nivelTxt`. Os 3 quadrinhos do cartão de pneus (Hoje · Por dia útil · No ritmo de hoje) com número de 24 px no computador.
- **Faixa "Vendido ontem" maior** (TI, 18/12/2026): no computador (≥ 1000 px) os números da faixa usam `clamp(20px,1.3vw,24px)`, rótulos 11,5 px e a linha de baixo 12,5 px, como os cartões de cima.
- **Linhas de baixo dos cartões de cima maiores** (TI, 18/12/2026): no computador (≥ 1000 px) `.kpis>.k>small` 13,5 px (% atingido, desejado hoje, por dia, dias úteis restantes, vendas e pneus) e o título 12,5 px.
- **Horários a mais só do Varejo** (TI, 08/12/2026; workflow **`varejo-extra.yml`**: seg–sex chamado pelo `acordar-robos` do Sync das 15h45/16h45/17h45 com a entrada `esperar=HH:25` (espera a hora; o TI não precisa mexer no serviço externo); domingo 6h40 só pelo cron; crons de seg–sex de reserva):
  seg–sex **16h25, 17h25 e 18h25** (prontos 16h30, 17h30, 18h30; só o hoje) e, depois da das 18h25, o **fechamento** (mês inteiro até hoje);
  **domingo 6h40** rodada completa (mês até ontem, "ontem" = sábado, hoje e conferência com o BI), pronta às 7h. O Sync continua atualizando o
  Varejo nas horas dele; o fechamento do Varejo de seg–sex saiu do Sync (`fech-varejo` só no sábado, saída `dia`). `status-rodada.js`:
  `prontas(dow, sistema)` com 16h30/17h30/18h30 e domingo 7h no Varejo; `rotulo` :20–:29 → "h30".
- **Situação da atualização nas telas** (TI, 02/12/2026; SQL **`41_robo_status.sql`**, tabela `robo_status`, uma linha por sistema:
  televendas · varejo · atacado; só horários, leitura aberta, só o robô grava): o `sync-televendas.yml` marca "rodando" no começo de cada
  job (sync, varejo, atacado) e "ok"/"erro" no fim (`if: always()`, ok = API ou a reserva 553 deu certo) com `status_rodada.py`.
  `public/status-rodada.js` (`<div id="status-rodada" data-sistema="…">`, confere a cada 1 min) mostra embaixo do título do Televendas e do
  Atacado e no canto de cima à direita do Varejo: 🔄 **Atualizando agora** · ✅ **Atualizado às 15h52 · aguardando a das 16h45** · 🔴
  **Atualização das 17h45 com erro · números de 15h52**. "Rodando" há mais de 45 min = erro (travou). Próxima: seg–sex 7h45…17h45, sáb
  7h45…11h45 (`proxima()`; mudou horário dos robôs: mudar lá também). Sem o SQL 41 não aparece nada.
  **Varejo · coluna "Pneus mês"** de volta, só o número (TI, 02/12/2026), ao lado do "Mês" (loja, vendedor e total).

## 🌐 Resultado Geral Rede Fox Pneus + endereço fox-resultados — branch `resultado-rede`

- Pedido do TI (21/12/2026, a planilha "FATURAMENTO MÊS DEZEMBRO/26"): aba **"🌐 Resultado Geral Rede Fox Pneus"** nos Resultados, por
  ESTABELECIMENTO (não por vendedor): Ranking · Estabelecimento · **Loja** · **Guajará-Mirim** · Acumulado · Objetivo · % · Dias úteis restantes ·
  Venda diária necessária (= (Objetivo − Acumulado) ÷ dias úteis restantes) + TOTAL e 4 cartões. **Sem metas de pneus**, só faturamento. % arredondado
  PARA CIMA como a planilha, verde se ≥ desejado do dia (dias úteis fechados até ontem ÷ dias úteis do mês), vermelho abaixo; ordem pelo %.
  **Quem vê**: admin e supervisores (Ligações/Varejo, Atacado, Truck) · **objetivos e dias úteis**: só o admin (✏️ Objetivos, calendário igual ao Varejo).
- **Números pela API do Movere ATÉ HOJE; o BI só confere** (TI, 21/12/2026: "o painel real com todas as vendas" tinha as de hoje; "ATÉ HOJE VENDI
  100 MIL NO BI, NO MEU SISTEMA TEM QUE BATER ATÉ ONTEM; se diferente, lá embaixo o porquê, venda, nota"). Robô **`rede_fox.py`** (~11 min):
  **Loja** = notas de venda − devoluções do estabelecimento (`somar_api`/`conta_nota`: canceladas, remessa, transferência e tipo de preço **7 INTERNO**
  fora; o "Faturamento LOJAS" do BI tem o filtro NOT "Segmento Venda" = INTERNO) · **Guajará-Mirim** = notas da FOX-GM pelas regiões (`gm_por_loja` =
  `montar_regioes` da Venda GM: vendedor + cidade do cliente). `ate` = hoje. **Conferência até ontem** (`conferir`): API × BI cliente × dia × nota,
  LOJA POR LOJA (o mesmo cliente compra em 2 lojas no mesmo dia), + a diferença do Guajará-Mirim pelo total das regiões; motivos informativos
  "Venda INTERNO (não conta)"; grava `conferencia_bi` sistema **'rede'** (SQL **`83_conferencia_rede.sql`**: libera 'rede' e só `ve_rede()` lê). Tela:
  quadro "🔎 Conferência com o BI do Kleber" no fim (clicar no estabelecimento mostra as notas). 1º teste (01–20/12): 11 de 12 batem no centavo,
  XAPURI R$ 462 "No BI e não na API". O texto abaixo era a versão 1 (tudo pelo BI até ontem):
- (versão 1) **Números = BI do Kleber até ontem** (robô **`rede_fox.py`**, workflow `rede-fox.yml`, acordado pelo Sync em toda rodada de resultados + cron de
  reserva 7h50; ~1 min): **Loja** = relatório **"Faturamento LOJAS" (1186672)** por Nome Estabelecimento (o relatório já tem um filtro NOT no atributo
  1539); **Guajará-Mirim** = soma de cada relatório "Vendas Guajará Região …" do painel 1186670, ligado à loja por `loja_da_regiao` (Cacoal, Ji Paraná,
  Ariquemes, Porto Velho - Atacado → ATACADO, Porto Velho - Recap - PVH → RECAP-PVH, Vilhena - Auto Center VLH → C.AUTO VLH, Vilhena - Recap. VLH →
  RECAP-VLH). FOX-GM não é linha da tabela. No dia 1º lê o mês anterior inteiro. Conferido 21/12/2026 (01–20/12): igual à planilha do TI no centavo
  (lojas R$ 6.555.775,16 · GM R$ 1.727.259,32). SQL **`82_resultado_rede.sql`**: `rede_resultado` (mes, loja, loja_valor, gm_valor, ate), `rede_metas`
  (objetivo; `feriado_DD`), `ve_rede()`; objetivos de dez/2026 da planilha e dias que não contam 19/12 e 25/12. Testes: `python tests/test_rede_fox.py`.
- **Venda do dia · Loja Hoje e GM Hoje** (TI, 29/12/2026; SQL **`106_rede_dias.sql`**, tabela `rede_dias` dia × estabelecimento, `ve_rede()` lê):
  botão **+ verde** ao lado do título "🌐 Faturamento …" abre as colunas **Loja Hoje** (do lado de Loja) e **GM Hoje** (do lado de Guajará-Mirim),
  fundo verde clarinho, com o total; vira **− vermelho** e fecha. Fechado = a tabela de sempre (não fica guardado). **Filtro 📅 Hoje ▾** acima do
  quadro (igual ao do Televendas: botão "Hoje", calendário, 1 clique = o dia, 2 cliques = o período, ✕ volta para hoje): escolher a data abre as
  colunas sozinho e elas mostram a venda do dia/período escolhido. **Jeito 2** (escolha do TI): a tabela INTEIRA volta para o fim do dia escolhido
  (o último dia do período): Loja, GM e Acumulado = soma de `rede_dias` do dia 1º até a data, %, desejado, dias úteis restantes e venda diária contados
  como se o dia estivesse fechado (`ATE`, `ATE_DIA`; "Como estava no fim do dia DD/MM"; os cartões do topo seguem). O calendário só tem os dias do mês da
  tabela. O título das colunas é sempre "Loja Hoje" / "GM Hoje" (a data fica só no botão do filtro).
  `por_dia` no rede_fox.py grava cada dia do mês (no dia 1º também o mês anterior), mesmas regras do mês. Sem o SQL 106 o + e o filtro não aparecem.
  Teste: `t_por_dia`.
  **Visão do dia no +** (TI, 29/12/2026, muda o + acima): clicando no **+** a tabela mostra SÓ o dia: **Ranking · Estabelecimento · Loja Hoje · GM Hoje ·
  Objetivo do dia · % do dia · Dias úteis restantes · Venda diária necessária** (some Loja, GM, Acumulado, Objetivo e % do mês; o − volta para a tabela
  do mês). **Objetivo do dia** = (Objetivo do mês − vendido até o dia anterior, por `rede_dias`) ÷ dias úteis que faltam contando o dia (período: × os
  dias úteis do período; dia que não conta = "não é dia útil") (`objDia`, `ANTES`, `trDia`). **% do dia** = (Loja Hoje + GM Hoje) ÷ objetivo do dia,
  arredondado para cima, verde quando ≥ 100% (`corDia`). Dias úteis restantes e venda diária necessária = as do mês; o **ranking é o do mês** (escolha do TI).
  **Acumulado no lugar de Dias úteis/Venda diária** (TI, 29/12/2026): na visão do dia as colunas ficam **Ranking · Estabelecimento · Loja Hoje · GM Hoje ·
  Acumulado (= Loja Hoje + GM Hoje) · Objetivo do dia · % do dia** (saíram Dias úteis restantes e Venda diária necessária; a tabela do mês não muda).
- **📤 Imagem do dia para os vendedores** (TI, 31/12/2026, pedido e modelo do Kleber; `public/rede-imagem.js`): na visão do dia, botão **📤** ao lado do −
  abre a imagem "FATURAMENTO DIA REDE FOX" (canvas 980 px em 2x; Copiar · Baixar · Enviar no celular). Os MESMOS números da tabela do dia (`R.imagem`; segue o
  filtro de data; a meta da rede é o TOTAL do objetivo do dia, nada é digitado). Ordem: meta do mês batida → % do dia → sem meta. Pílula: verde ≥ 100%, amarelo
  50 a 99%, vermelho abaixo. Fonte Poppins copiada em `public/vendor/` (OFL). Logo = a raposa (o logo "é + que pneu" do modelo não está no repositório).
- **Endereço próprio** (TI, 21/12/2026): **https://fox-resultados.vercel.app** (domínio criado pelo TI no Vercel): `/` início · `/varejo` · `/atacado` ·
  `/truck` (em construção) · `/redefoxpneus` · `/televendas` · `/mercado` (`middleware.js`: `ehDominioResultados`, `PAGINAS_RESULTADOS`, `ehDosResultados`;
  o resto vai para fox-descontos). No FOXNET `/resultados` leva para lá. `fox-descontos.vercel.app/resultados` (com `#varejo`, `#rede`, `#truck`) continua.
  `resultados.html` lê a página pelo caminho (`PELO_CAMINHO`) ou pelo #; `resultados-abas.js` usa os caminhos no domínio novo (`CAMINHO`) e mostra a aba
  da Rede só com a marca `fox_rede` (posta pelo /resultados para quem pode ver e, desde 31/12/2026, por `FoxAbas.perfil(p)` no /atacado e no Televendas,
  para quem entra direto neles; a regra é a mesma do `ve_rede`).

## 🏷️ Preços e estoque — branch `precos-estoque`

- Pedido do TI (09/12/2026, Movere fora do ar): página **`/precos`** (`public/precos.html`, rewrite no `middleware.js`, bloco "Preços e estoque"
  no FOXNET; pede login ATIVO): digita a medida (185/65R15, 185 65 15, 1856515, "pirelli 185/65") e aparecem os pneus de cada loja com o
  **estoque** e o **preço da tabela VAREJO** (a da equipe do Jonathan e do televendas). Filtro por loja (abre na loja da pessoa) e "Só com
  estoque" (padrão; a página carrega só os ~2 mil com estoque; sem estoque busca a medida no banco). Mostra a hora da cópia; mais de 3 h = aviso
  amarelo "o Movere pode estar fora" (**só o admin geral vê**, TI 11/12/2026: as lojas não veem esse aviso nem o "Cópia mais antiga em").
- Robô **`precos_estoque.py`** (workflow `precos-estoque.yml`, acordado pelo Sync **em toda rodada de resultados**, de hora em hora desde 11/12/2026 (antes 6h40 e as :45 de 9/11/13/15/17h); ~2 min com a API normal, ~7 min no 1º do dia com as marcas): API Movere
  Inteligente **`/api/ProdutosConsultaAvancada`** (codigoLoja + descricaoItem obrigatórios; ~1 min por pedido, qualquer tamanho; a busca "PNEU"
  NÃO serve, só 34 de 425 itens tinham medida) por aro **R13 … R22** × 8 lojas (`LOJAS_VAREJO`), 4 pedidos ao mesmo tempo; fica com os itens com
  medida no nome. Campos: codigoItem, descricao, estoque ("4,000"), precosVendaPorTabela (tabela 1 = VAREJO). **O preço de custo (`precoCusto`)
  vem na API e NUNCA é guardado nem impresso.** Loja com pedido que falhou fica com a cópia anterior. 1º teste (09/12): ~3.570 pneus por loja,
  186 a 313 com estoque, ~300 sem preço de Varejo. Com o Movere fora (09/12 à tarde) a API respondia só login e listas simples: as consultas de
  produto/estoque/preço ficavam sem resposta. SQL **`55_precos_estoque.sql`** (tabela `precos_estoque`, chave loja_cod + codigo_item, lê quem tem
  `perfil_ativo()`). Testes: `python tests/test_precos_estoque.py`. A API tem também `/api/EstoquesDeItens` e `/api/PrecosDeItensPorEstabelecimentos`
  (paginadas; não responderam em 4 min) e `/api/TabelasDePrecos` agora traz as 16 tabelas.
- **Todos os produtos** (TI, 10/12/2026: "todos os produtos que a API consegue", com descrição, CBA, estoque e o **valor bruto** = preço de venda
  da tabela VAREJO, o cadastrado na rotina 427, sem desconto; o custo NÃO): `descricaoItem="%"` devolve o cadastro inteiro da loja (~47 mil itens,
  20 mil por página, ~30 s a 4 min por página); o robô guarda só o que tem estoque OU preço de Varejo (~25 mil por loja, ~200 mil linhas, ~15 min a
  rodada; 3 tentativas de 600 s por pedido, C.AUTO PVH passou de 400 s no teste). Pneu ganha `medida`; os outros ficam com medida vazia. Página:
  busca pela medida, pelo nome (palavras, sem acento) ou pelo CBA (só números); carrega na hora só os com estoque (~12 mil, 4 partes ao mesmo
  tempo) e, com "Só com estoque" desmarcado, busca no banco (`buscarServidor`: medida, codigo_item ou ilike na descrição). Pneus agrupados pela
  medida; outros produtos um quadro por produto (nome + CBA). SQL 55 ganhou os índices `precos_estoque_codigo_idx` e `precos_estoque_com_estoque_idx`.
- **Em teste: só o admin** (TI, 10/12/2026; SQL 55 rodado; SQL **`56_precos_so_admin.sql`**: regra `eh_admin()`; na página `SO_ADMIN = true`
  mostra "Esta página ainda está em teste" para os outros). Para liberar a todos com login ativo: `SO_ADMIN = false` e a regra do SQL 55 de novo.
  Decisão do TI: **login de cada pessoa** (não login por loja nem página aberta: a trava de IP protege a página, mas não o banco).
  1ª cópia (10/12/2026, 18 min): 206.086 produtos nas 8 lojas (~25 mil por loja, 1.000 a 2.400 com estoque).
- **Tabela igual à da cotação do Movere** (TI, 10/12/2026, print da tela de cotação): **Cód · Descrição · Marca · Cód. Fabricação · Estoque ·
  Qtd. (− +) · Preço Unit. · %Desc. · Preço Total** (+ coluna Loja com "Todas as lojas"); Qtd. e %Desc. recalculam o total só na tela (`recalcular`),
  nada é gravado; até 300 linhas. Marca e código de fabricação vêm de **`/api/Itens`** (campos `marca` e `codigoDeFabricacao`; também `medidaPneu`,
  `ativo`; 100 por página, ~9 s; `catalogo()` lê 1x por dia, 8 páginas ao mesmo tempo, guardado em `.cache/catalogo_itens.json` no actions/cache
  do precos-estoque.yml). SQL **`57_precos_marca.sql`** (colunas `marca`, `cod_fabricacao`); sem ele o robô grava sem as 2 colunas e a página usa
  `CAMPOS_BASE`.
- **🧾 Orçamento na tela** (TI, 10/12/2026: "somar os produtos certinho", NÃO cria orçamento no Movere): botão **"+ Orçamento"** em cada linha soma o
  produto (com a Qtd. e o %Desc. da linha) no quadro `#orc` acima do resultado: Loja · Cód · Descrição · Marca · Qtd. · Preço Unit. · %Desc. · Total, ✕
  para tirar, total bruto, descontos, total à vista e **parcelamento no cartão** (`ACRESC`: 1x a 4x sem acréscimo; 5x 5,5% e +1,5% a cada parcela até
  21x 29,5%, tabela do TI; aplicado em cada produto, arredondado por produto) + "Ver todas as parcelas" e 📋 Copiar (texto para o WhatsApp). Guardado
  no navegador (`localStorage precos_orc`); aviso "⚠️ de N lojas diferentes". **Saiu em 11/12/2026** (TI: "o certo é essa parte nem existir"): sem o quadro e sem o botão "+ Orçamento"; no lugar fica só a linha amarela da cotação (embaixo da faixa "🧾 Cotação"), e a cotação é montada no /cotacao. Lojas com nome curto: **Cauto Pvh** e **Cauto Vlh** (`nomeLoja`).
  **Serviços** (ex.: 9885/8193 TROCA JUNTA HOMOCINETICA, marca DIVERSOS): vêm na API com estoque 0 e preço de Varejo e ficam no banco; a busca por
  nome/CBA vai sempre ao banco (`buscarServidor`) e o que não tem estoque em NENHUMA loja aparece mesmo com "Só com estoque".

## 🧾 Cotação rápida — branch `claude/project-thread-xc1oq1`

- Pedido do TI (11/12/2026, prints da cotação do Movere): página **`/cotacao`** (`public/cotacao.html`, rewrite no `middleware.js`, bloco
  "Cotação rápida" no FOXNET; pede login; **em teste só o admin**, `SO_ADMIN = true`, como o /precos, porque lê a `precos_estoque`).
  Tela inicial com o botão **Nova** → janela com **nome e telefone do cliente** (obrigatórios; sem isso não vê preço) → cotação aberta:
  cliente com ✏️ Editar (edita, não apaga), data/hora da criação, **vendedor = `perfis.nome` de quem está logado**, **loja = nome completo**
  (`LOJA_INFO`, os mesmos nomes/CNPJ das Informações rápidas do FOXNET; sem loja no cadastro, admin escolhe). Sem veículo, alinhador,
  balanceador nem nº do Movere. Nada vai para o Movere.
  **Guardada no banco** (TI, 11/12/2026; SQL **`58_cotacoes_rapidas.sql`**, tabela `cotacoes_rapidas`, `numero` bigserial = nº único da cotação):
  **a cotação é da LOJA** (TI, 11/12/2026; SQL **`59_cotacoes_da_loja.sql`**, antes do 59 cada vendedor via só as suas): todos da loja
  (`loja = minha_loja()`) acham, abrem e continuam qualquer cotação da loja, independente de quem criou; admin e gerente de todas
  (`ve_todas_ligacoes()`) veem todas; apagar só quem criou (ou admin/gerente de todas). O número, quem criou (`vendedor_id`, `vendedor_nome`)
  e a data de criação não mudam (gatilho); `atualizado_por` = quem mexeu por último. A busca mostra a coluna "Criada por" e o Vendedor
  da cotação (tela e PDF) continua sendo quem criou. Salva sozinha
  0,7 s depois de cada mudança (`agendarBanco`/`salvarBanco`, em fila; "✔ Salva" e "Cotação nº N" no topo); a cotação aberta também fica no
  navegador (`localStorage cotacao_rapida_<id>`). Sem o SQL 58: "Guardada só neste navegador", como antes. Tela inicial: **Nova** + **🔎 Buscar
  cotação já feita** (nome, telefone ou nº; as 30 mais recentes; clicar abre); botão "🔎 Minhas cotações" na cotação aberta. `?nova=1` abre a
  janela do cliente, `?buscar=texto` abre a busca (usados pela página de Preços).
  **Na página /precos** (mesmo dia): faixa **"🧾 Cotação · Nova cotação · Buscar cotação já feita"** antes da busca de produtos, e o seletor de
  loja com "Todas as lojas" **só para o admin e o gerente de todas (Jonathan, `ve_todas_ligacoes()`)**; os outros veem só a própria loja
  (seletor travado). **"🧾 Orçamentos abertos" no /precos** (TI, 11/12/2026: logo abaixo da busca de produtos, `#cot-abertos`): as 10 cotações mais recentes que a pessoa vê (a da loja; admin/gerente de todas, todas), a aberta neste navegador primeiro, uma linha amarela cada com o botão "Abrir cotação ➜". Antes: **Última cotação no /precos** (TI, 11/12/2026): o quadro "🧾 Orçamento" (e a faixa da Cotação, quando o orçamento está vazio) mostra nome, telefone e nº da cotação aberta neste navegador (`cotacao_rapida_<id>`; sem ela, a última que a pessoa criou/mexeu no banco) com o botão "Abrir cotação ➜" (`/cotacao?abrir=N`); a linha mostra só data e hora da criação, nome e telefone do cliente e a medida dos pneus cotados (TI, 11/12/2026); a lista "Buscar cotação já feita" do /cotacao também: Data/Hora · Cliente · Telefone · Medida · botão "Abrir cotação ➜". Hoje a página é só do admin (SQL 56): quando abrir para os vendedores, a regra do banco por loja ainda precisa ser feita
  (a cotação rápida mostra o estoque das outras lojas de Rondônia, então o banco precisa liberar essas lojas para quem é de Rondônia).
- **+ Itens**: janela no MEIO da tela **só quando a Fernanda abre pelo print colado dos produtos** (TI, 11/12/2026: classe `centro`, `.fundo.centro>.janela{margin:auto 0}`, posta no `FE_COT.buscar`; pelo botão "+ Itens" fica em cima, como antes; maior que a tela, rola), busca com lupa/Enter, **Exibir Todos** × **Apenas Com Estoque** (padrão), até 50 itens. O termo vira partes e TODAS precisam
  bater (`partesDaBusca`/`aplicarPartes`): medida inteira (175/70R14, 1757014) · "70 R14" = perfil+aro de qualquer largura · "175/70" ·
  "R14" · "175" (começo da medida, ou o código 175) · "pneu" (tem medida) · palavras no nome, marca, cód. fabricação ou código. Ordem: com
  estoque na loja → com estoque em outra loja → sem estoque (só no Exibir Todos, inclui serviços). Colunas: Item, Marca + cód. fabricação,
  Qtd, Preço p/ Venda (tabela VAREJO da loja da cotação), **ESTOQUE LOJA** (amarelo) e as outras lojas de **Rondônia** (ARIQ, C.A. PVH,
  C.A. VLH, CAC, JIPA, MAT, ATAC; sem Recapagens). **Rio Branco e Manaus veem só o próprio estoque** (estoques diferentes). A coluna ATAC só
  aparece quando o robô copiar o estoque do Atacado (hoje copia só as 8 lojas do varejo). Sem a coluna cartão 12x (TI).
- Grade: Cód · Descrição · Marca · Cód. Fabricação · Qtd. · Preço Unit. · %Desc.Unit · Preço Total, produtos e serviços juntos, Valor Total.
  **Pagamento** (uma lista só, sem bandeira; valor final ao lado muda com as parcelas): DINHEIRO · PIX · CARTAO DEBITO · BOLETO (1x) · CARTAO CREDITO (1x a 4x sem acréscimo; 5x 5,5% e +1,5% por parcela
  até 21x, a mesma `ACRESC` do /precos, confere com o Movere: R$ 532,92 → 5x 112,45, 6x 95,04) · BOLETO (1x).
  **Com acréscimo (5x+) a grade e o PDF mostram o preço unitário JÁ com o acréscimo** (TI, 11/12/2026, print do Movere: 436,67 em 10x → 493,43
  (cortado nos centavos), com 10% de desconto 444,09; `itemNaForma`); embaixo aparece "à vista: R$ …". Botão vermelho **"✔ Gerar cotação rápida"** ao lado do pagamento (no Movere é "Gerar O.S Aberta"): gera o PDF (`#bt-gerar`).
- **🦊 Fernanda monta a cotação pelos prints** (TI, 11/12/2026; `public/fernanda-cotacao.js`, carregado pelo fernanda-ajuda.js só em /cotacao;
  ponte `window.FE_COT` no cotacao.html; evento `fe-cot` {tipo: cliente | itens}): ao abrir a **Nova** ela abre o chat e pede o print do cliente.
  **Print do cliente** (cartão do Kommo): nome = a linha que aparece 2 vezes (em cima e no contato) ou a 1ª linha; telefone do DDD em diante, sem o +55
  ("+55 61 98100-723" → 6198100723; `telefonesDoTexto`, ignora o "#nº do cartão"); preenche a janela e a pessoa clica em Continuar (ou chip).
  **Loja e nome "Cliente" pelo print** (TI, 11/12/2026): a janela da Nova tem o campo **Loja** (`#f-loja`; vendedor = a loja do cadastro, travada); a Fernanda lê a loja do cartão (campo "Lojas"/etiqueta "Ji-Paraná - RO", `lojaDoTexto`: Porto Velho = MATRIZ, Cauto Pvh, Vilhena, Rio Branco = XAPURI, Manaus = PARINTINS) e escolhe; se a loja do vendedor for outra, avisa. Cartão com nome de uma palavra só na 1ª linha ("Cliente") vale como nome (`umaPalavra`). O telefone é lido de novo só no pedaço dele, ampliado e só com números (`telefoneDeNovo`; o sublinhado do Kommo fazia 92074 virar 97074).
  **Print do produto** (mensagem da IA do Kommo "⦿ 235/60R16 LISO MISTO H/T DESTINATION LE2 100V - FIRESTONE → de ~R$ 1.200,00~ por *R$ 1.062,00*"):
  um item por medida no print (vários prints ou vários pneus no mesmo print = vários itens); busca medida + marca → só medida → Exibir Todos;
  escolhe pela nota (palavras do print no nome/marca/cód. fabricação; +3 se tabela − 10% = preço do print); com dúvida mostra até 4 opções (chips ➕).
  **Desconto: sempre 10%** (TI: o preço do print é a tabela com 10%); se tabela − 10% não der o preço do print (tabela da loja diferente), põe o
  desconto que bate no centavo (até 4 casas) e avisa, com o chip "Deixar 10% no CÓD". Preço do print maior que a tabela: sem desconto + aviso.
  Leitura no navegador (Tesseract, amplia, cinza, inverte tela escura; 2ª tentativa em preto e branco). Colar o print em qualquer lugar da tela
  também vai para ela. Digitar "Maria Souza 69 99999-9999" ou "185/70r14" no chat também funciona. Pagamento e parcelas: a pessoa.
- **📷 Fotos do produto** (TI, 11/12/2026): coluna **Foto** depois do Preço Total (e ao lado do item na busca) com **[IMG]** vermelho só quando o
  CBA tem foto; clicar abre a janela com as miniaturas à esquerda e a foto grande ao lado (como no Movere). Fonte: planilha do TI **"Fotos Movere -
  Fox Pneus"** (`FOTOS_PLAN`, aba Fotos: codigo, qtd_fotos, foto_1…foto_N; Apps Script dele atualiza todo dia às 19h; ~7.900 produtos com foto),
  lida pelo navegador no endpoint gviz CSV (a planilha precisa estar "qualquer pessoa com o link: leitor"): a lista codigo/qtd 1x e guardada 6 h
  (`localStorage cot_fotos`), as fotos do código na hora do clique; só aceita endereços de `foxpneus.moveresoftware.com/.../Imagens/Itens/` e,
  se a planilha não responder, monta pelo padrão `…/Itens/CÓD/O/0.jpg, 1.jpg…`. Sem a planilha, o [IMG] não aparece (nada quebra).
- **Pagamento maior e explicado** (TI, 11/12/2026): forma em botões grandes (💵 Dinheiro · ⚡ Pix · 💳 Cartão de crédito · 💳 Cartão de débito · 🧾 Boleto),
  "Em quantas vezes no cartão?" (só no crédito, sem percentual: "5x de R$ 82,46"), 4 quadros (Preço de tabela à vista · Desconto · **À vista** verde ·
  **No cartão em Nx** vermelho com o total e "R$ X a mais que à vista") e o Valor da cotação grande com o botão "✔ Gerar cotação rápida (PDF)".
  Qtd. e %Desc. são campos de texto (aceitam vírgula: "10,5"); **"−" com 1 unidade tira o item**. Cotação já criada grava por **POST (upsert no nº)**, não PATCH (no navegador do TI o PATCH dava "TypeError: Failed to fetch"; testado no Postgres: a regra da loja vale igual). **Salvar no banco não perde nada**: se der erro, tenta de novo sozinho (5 s, 15 s,
  30 s, depois a cada 1 min; renova o login se venceu), mostra o código do erro e guarda a cópia neste computador (`cotacao_pendente_<id>`); ao
  abrir a mesma cotação pela busca vale a cópia que ainda não chegou ao banco. Admin/gerente de todas começam com a última loja escolhida
  (`cotacao_loja_escolhida`); o vendedor já vem com a loja do cadastro. **Fotos sem a planilha**: se a planilha não abrir (ela precisa estar
  "qualquer pessoa com o link: leitor"), a página tenta a foto `…/Itens/CÓD/O/0.jpg` direto no Movere e mostra o [IMG] se abrir (guardado 1 dia, `cot_fotos_sonda`).
- **Botão WhatsApp** (TI, 11/12/2026; verde, depois do "+ Itens"): abre `api.whatsapp.com/send` com o telefone do cliente (55 + DDD) e o texto pronto (`textoWhats`, **modelo do TI**: "Olá {1º nome}, segue seu orçamento Fox Pneus:", cada produto "⦿ {Top de Linha | Custo-Benefício | Melhor Preço}: descrição - MARCA → de ~unit. cheio~ por *unit. com desconto*" (rótulos pelo preço, do maior ao menor; com 1 item sem rótulo), garantia 5 anos, montagem gratuita, até 21x, validade *7 dias*, "⚠ Os valores são unitários e já incluem 10% de desconto e o desconto da campanha *SEU USADO VALE DINHEIRO*…" (sem desconto, só "Os valores são unitários"; **à vista/até 4x**: "…à vista ou em até *4x* no cartão. Aproveite a melhor condição!"; **cartão 5x a 21x** (TI): cada valor JÁ no parcelamento escolhido (`itemNaForma`) com "(14x de R$ X)" e "Valores para pagamento no cartão em *14x*.") e "Qual opção você prefere: Marca, Marca A/T ou Marca?" (1 marca: "Qual o melhor dia para você passar na loja?")).
- **📄 → "Imprimir cotação (PDF)"** (jsPDF 2.5.2 MIT copiado em `public/vendor/`, sem CDN): modelo da cotação do Movere: logo, loja, CNPJ,
  endereço, fone, "Cotação" (sem número), Data/Hora da Criação e Válido até (+3 dias: cotação da loja), Cliente, Telefone, Vendedor (sem
  código), Canal de Venda INTRANET, Campanha NÃO INFORMADO, Condição Pagamento/Parcelas/Total, itens com o preço unitário CHEIO, o desconto
  em R$ e o total, e o Valor Total (com acréscimo do cartão, quando tiver, e a linha "À vista: R$ X · Parcelado em 5x de R$ Y"; TI 11/12/2026: o PDF NÃO mostra o percentual de acréscimo).

## 📊 Análise de mercado — branch `conversao-cotacoes`

- Pedido do TI (14/12/2026): aba **"📊 Análise de mercado"** nos Resultados (só aparece para o **Jonathan** (gerente de todas) e o **admin**: marca
  `localStorage fox_mercado` posta pelo /resultados e pelo /mercado; o banco também só responde a eles). Página **`/mercado`** (`public/mercado.html`,
  rewrite no `middleware.js`) com **blocos**; bloco novo no futuro: acrescentar em `BLOCOS`. Hoje o Jonathan usa o BI.
- **Dentro do Varejo** (TI, 22/12/2026: "é sobre o varejo", igual às Estatísticas do Televendas): a aba "📊 Análise de mercado" SAIU da barra
  (`resultados-abas.js`; /mercado marca a aba Varejo). No Resultado Varejo, embaixo da pílula de atualização, o botão **"📊 Análise mercado Varejo"**
  (só `podeMetas`: Jonathan e admin) abre **`/mercado#conv` numa ABA NOVA** (`abrirMercado`; TI, 22/12/2026: "abrir uma nova página" em vez de ir
  para baixo). O modo `?embutido=1` do mercado.html (sem topo/abas, cores do Varejo) ficou pronto, mas não é usado.
- **Estatísticas e Validação do Televendas em página própria** (TI, 22/12/2026, nova aba): os botões "📈 Estatísticas ↗" e "✅ Validação ↗" abrem
  `televendas.html?painel=estatisticas` / `?painel=validacao` numa aba nova; nessa página o painel abre sozinho (quando o admin é conferido) e o resto
  do Televendas fica escondido (`html.so-painel`, script no começo do `.container`). O link pode ser guardado nos favoritos.
- **1º bloco: 🔄 Conversão por Cotação criada / O.S. / Venda / Medidas** (`#conv`): substitui o BI "Itens Cotações Pneus Kaio" (que conta os PRODUTOS
  e dá aproveitamento acima de 100%). Regra do TI: **cada cotação conta 1** (é um cliente); na tabela por medida conta 1 vez em cada medida que tem.
  **Cotação que virou O.S. (aberta ou com nota) = venda**; pendentes continuam contando. Conversão = viraram ÷ criadas. Filtros: **data** (abre em
  **Este mês**, já marcado (TI, 14/12/2026); Hoje, Ontem, 7 dias, Mês passado; o atalho escolhido fica vermelho; aplica no "Ver"), **lojas** (várias: pedido do Jonathan 14/12/2026, "+ Adicionar loja…" e cada uma vira um chip vermelho com ✕; nenhuma = todas; clicar na linha da tabela Por loja inclui/tira; `F.lojas`), **grupo** (padrão = os 2 do BI: 1-MULTIMARCAS CAR 20084 e 1-PNEUS
  IMPORTADOS CAR 20088; os outros grupos de carro e "Todos" à escolha), **segmento** (LISO, MISTO A/T, MISTO T/A, MUD, CARGA…) e **medida** (uma ou mais,
  pela lista ou procurando; clicar na linha da tabela também filtra). Quadros por medida, por loja e por dia.
  **Medidas cotadas** (TI, 14/12/2026; no lugar de "Pneus cotados"): em cada cotação cada MEDIDA diferente conta 1 (5 opções da mesma medida = 1;
  175/75R14 + 175/70R14 = 2). Conversão sempre por cliente (cotação): 1 cotação e 1 O.S. = 100%; 2 cotações e 1 O.S. = 50%.
  **🧾 Vendidos no período** (TI, 15/12/2026, aprovado pela prévia; em verde): cartão no topo + coluna nas tabelas Por medida e Por loja = vendas
  **com nota** (`situacao = 'venda'`) pela **data da venda** (`dia_venda`), como o BI, mesmo de cotação de antes do período (ex.: cliente 237504 cotou
  em 30/11 e comprou em 01/12 → conta em dezembro; "Viraram venda" e a conversão continuam pela data da cotação). A página faz 2 buscas (`tudo()`:
  cotações pelo `dia` e vendas pelo `dia_venda`); `VEND` segue os mesmos filtros. Só os últimos 62 dias de cotações estão na tabela.
- Robô **`conversao_cotacoes.py`** (workflow `conversao-cotacoes.yml`, acordado pelo Sync em toda rodada de resultados; modo `hoje` = ontem e hoje,
  `completo` = últimos 62 dias e apaga o que sumiu, na rodada das 6h40 e na ÚLTIMA do dia, seg–sex 18h55 / sáb 12h55 = "fechamento", TI 14/12/2026: a cotação antiga que virou O.S. no dia entra como venda no fim do dia; ~3 min): API `ConsultaOrcamentos` **status 5 = cotação ainda aberta** (some dali quando vira
  O.S.) e **status 2/1 com `idcotacao`** = virou O.S. (com `dtcriacaocotacao`, tipo de preço e operador). Entram as 8 lojas do Varejo, cotação da loja
  OU do televendas (TI), sem a equipe do Atacado, e a O.S. só com tipo de preço VAREJO 1/11 (a cotação aberta NÃO traz o tipo de preço: diag 75).
  Só pneus de carro (famílias 30/32/33/34/36, grupo pelo `/api/Itens` `codigoGrupoDeItens`, lido 1x por dia em `.cache`). Medida e segmento pelo nome
  do produto (`medida_segmento`); na O.S. valem os pneus da O.S. SQL **`68_conversao_cotacoes.sql`** (tabela `conversao_cotacoes`, só o admin e
  `ve_todas_ligacoes()` leem). 1º teste sem gravar (13/10 a 14/12/2026): 35.902 cotações com pneu de carro, 7.166 viraram O.S./venda (~20%).
  **Filtro por marca e código** (TI, 16/12/2026: 71081 FUZION e 71828 DAYTON, os dois 175/70R14 LISO no mesmo grupo "Bridgestone PS 14",
  apareciam somados): cada item de `itens` ganhou `b` (marca do `/api/Itens`) e `c` (código do item); o cadastro guardado passou a
  `.cache/conversao_itens2.json` ({código: {g, b}}). Na tela, linhas **Marca** (chips) e **Código** (digita, vários com vírgula) e o quadro
  **🏷️ Por marca**; escolher marca ou código põe o Grupo em "Todos". Cotação gravada antes (sem `c`) fica fora do filtro até a releitura
  completa (aviso amarelo). A contagem continua 1 por cotação. Sem SQL novo (itens é jsonb).
  **Item com quantidade 0 não conta** (TI, 16/12/2026: O.S. 105836 de PARINTINS apareceu como venda do FUZION 71081; a nota 398580 tem o MIRAGE
  69196): o produto tirado da cotação/O.S. continua na lista da API com quantidade 0; `itens_de` agora pula `quantidade <= 0`.
  **Regra da venda** (TI, 17/12/2026): cotação que virou venda conta só o pneu vendido (as outras medidas/marcas da cotação deixam de existir,
  nem cotação nem pendência). O.S. que ficou SEM pneu (todos com quantidade 0) = situação **`sem_pneu`** ("Virou O.S. sem o pneu"): conta como
  criada e não fechada nas medidas cotadas (`itens_de(..., zerados=True)`). Diag (diag-api-varejo parte 83, 16/10–17/12): 170 vendas tinham pneu
  com quantidade 0 contado errado; 38 não levaram pneu nenhum.
  **⬇ Exportar para Excel** (TI, 16/12/2026; botão cinza escuro com a seta verde, acima dos cartões): SheetJS 0.18.5 (Apache 2.0) copiado em
  `public/vendor/xlsx.mini.min.js`, carregado só no clique (`exportar`, usa `ULT` guardado no `desenhar`). Abas: Filtros e resumo · Por medida ·
  Por marca · Por loja · Por dia · Cotações (uma por linha: loja, dia, vendedor, situação, O.S., dia da venda, valor, pneus, medidas, segmentos,
  marcas, códigos). Segue os filtros da tela. Nada de cliente.
  Testes: `python tests/test_conversao_cotacoes.py`.

## 🚛 Carteira Ativa Truck — branch `carteira-truck`

- Pedido do TI (17/12/2026): página **`/carteira-truck`** (`public/carteira-truck.html`, rewrite no `middleware.js`, bloco "Carteira Ativa Truck"
  no FOXNET; pede login). Ideia das Ligações das lojas, sistema novo. **Carteira = clientes com um dos 17 vendedores do Truck no "Vendedor 1"**
  (rotina 43 → Complementares; na API `/api/Clientes` = `vendedorResponsavel`). Os 17 (prints do TI, a Rafaela NÃO entra) estão em
  `carteira_truck_vendedores` (SQL 69). A rotina 718 (Carteira de Clientes) não existe na API e não faz falta.
- **Quem vê**: vendedor do Truck (`perfis.cod_movere` = código dele no Movere) só os clientes dele · **gerente do Truck** (`'gerente_truck'` em
  `perfis.funcoes`; a **Bel**, Belizia, não é vendedora) e admin: tudo, com filtro por vendedor e coluna Vendedor · Loja. Acessos no **/admin →
  "🚛 Carteira Ativa Truck: acessos"** (e-mail de cada vendedor → Criar acesso, senha inicial = e-mail; quem já tem login só é ligado; "Dar acesso
  de gerente"). Mudança só por `carteira_truck_marcar(cod, status, agendado, anotação)`, que grava no histórico.
- Colunas: Cód. · Cliente (fantasia, razão social, **💳 Limite disponível** em vermelho embaixo, 📝 última anotação) · Pot. · Celular · Cont. (meses
  sem compra, meta 0) · Cidade · Status · Orçamento não fechado · ações (📞, **WhatsApp** com mensagem pronta pelo status e gatilhos mentais,
  editável antes de abrir; **WhatsApp + 📍** abre a escolha da loja: as 2 **Recapagem e Truck Center** (Porto Velho: Rua da Beira, 9400, Aeroclube;
  Vilhena: Av. Marechal Rondon, 7940, Setor Industrial) primeiro, depois as outras lojas; ✏️ anotação; 📜 histórico). Status: Pendente de contato
  (quem entra na lista) · Orçamento enviado · Cliente não tem interesse agora · Aguardando retorno do WhatsApp · Retornar depois · Não consegui
  contato · Agendou (exige a data) · Comprou. Dia da lista: os 5 últimos dias de distribuição, "Os 5 dias" e "Toda a carteira".
  **Só pisca o agendado do dia** (no topo até o vendedor dar o retorno; atrasado também); quem entrou hoje e ninguém mexeu: fundo amarelo fixo.
  Clicar no nome = **histórico** (filtro pelas datas com movimentação); (o "📋 Resumo do dia" saiu, ver abaixo)
- Robô **`carteira_truck.py`** (workflow `carteira-truck.yml`, de hora em hora seg–sáb + à mão): a API entrega ~10 clientes/s e não filtra por
  vendedor, então lê o cadastro inteiro (`somenteModificados=false`; sem ele a API só devolve os alterados) **em partes de 45 min**, continuando da
  página guardada em `carteira_truck_estado`; na 1ª leitura o workflow se chama de novo até terminar. Depois recomeça (pega Vendedor 1 que mudou:
  histórico "Vendedor 1 mudou" / "Saiu da carteira"). **Distribuição** (seg–sex, 1x por dia, só depois da 1ª leitura completa): cada vendedor recebe
  carteira ÷ dias úteis do mês (seg–sex; feriado conta), os há mais tempo sem contato primeiro; fora quem já recebeu ou foi trabalhado neste mês e
  o agendado para frente; status volta a Pendente e o histórico ganha "📥 Entrou na lista de DD/MM/AAAA". Registro público só com contagens.
  Testes: `python tests/test_carteira_truck.py`. O potencial vem do BI (ver abaixo).
- **Etapa 2** (TI, 17/12/2026; SQL **`70_carteira_truck_etapa2.sql`**, rodar depois do 69): o robô (só depois da 1ª leitura completa do cadastro)
  lê as **compras** (NotasFiscaisEmitidas de TODAS as lojas, só VENDA não cancelada, pelo `NF.Cliente.idclifor`; `carteira_truck_compras`, itens com
  código, descrição, medida, qtd. e total; em toda rodada os últimos dias e 1 mês para trás por rodada até 12 meses, estado `compras`) e os
  **orçamentos** (ConsultaOrcamentos status 5 = cotação aberta, TODAS as lojas, `cliente.idclifor`; `carteira_truck_orcamentos`; 1x por dia os
  últimos 90 dias e o que sumiu vira "fechado"; nas outras rodadas 2 dias + O.S. novas com `idcotacao`; marca pelo código em `precos_estoque`;
  **custo nunca guardado**; a cotação aberta NÃO traz condição de pagamento nem parcelas: a imagem mostra "não informada na cotação").
  `carteira_truck_recalcular` (só a chave de serviço): última compra, **Cont.** (meses sem compra; sem compra em 12 meses = 12), orçamento não
  fechado (o último aberto, qualquer loja), orçamento/compra do mês = movimentação (sai da roleta) e "Comprou" se comprou depois de entrar na lista.
  Tela: histórico junta movimentações + 🛒 compras + 🧾 orçamentos, com "🧾 Orçamentos deste mês" e os produtos em cima; clicar no orçamento
  (no histórico ou no valor da coluna) abre a **imagem do orçamento** (canvas: logo, loja, nº, cliente, vendedor, itens com preço unit., desconto,
  total, valor total de mercadorias, VALOR TOTAL DO ORÇAMENTO; "⬇ Baixar imagem"). **🛞 Medidas** (`carteira_truck_medidas` /
  `carteira_truck_por_medida`, só medidas de caminhão): quem comprou a medida em 12 meses e parou há 60+ dias, com WhatsApp pronto.
  **Retorno obrigatório** (vendedor; a gerente não trava): agendado de ontem para trás sem retorno abre uma janela que não fecha até responder
  Comprou / Fechou em outro local / Não compareceu / Mudou a data (nova data) / Ainda negociando + texto (`carteira_truck_retorno`, histórico).
  **📊 Dashboard** (admin e a Bel): por vendedor no dia: carteira, por dia, recebeu, trabalhou, sem movimentação, orçamentos, compras, agendados, sem retorno.
  **Potencial pela rotina 718** (TI, 18/12/2026: "todos os clientes têm potencial", a 718 mostra a coluna Pot.): 1x por dia o robô gera a rotina
  **718 · Carteira de Clientes** em **Excel** para cada vendedor do Truck (`_rotina718`: Playwright, `/foxpneus/Rotinas/007/Rotina718.aspx`, digita o
  código no campo Vendedor e escolhe a sugestão "CÓD: NOME", formato "Microsoft Open Excel", botão `Ferramentas_b0`; ~3 s por vendedor; diag 92:
  Natchely 326 clientes = igual ao banco) e lê Cód. + Pot. (`_pot_do_excel`, acha pelo título). Se a 718 falhar, o BI fica de reserva. Estado
  `potencial` {dia, fonte}. **Faturamento dos 3 meses continua pela API** (notas de venda de todas as lojas), não pela 718 (TI). Diag 91 (18/12):
  no banco todos estavam "sem" (o robô ainda não tinha rodado com o potencial).
  **Meses sem compra (Cont.) com base na 718** (TI, 18/12/2026: "não tem condições de pegar as notas muito antigas"; SQL **`74_carteira_truck_cont_718.sql`**,
  coluna `cont_base_mes`): a API só lê 12 meses de notas (quem não comprava há mais ficava 12). O robô lê também a coluna **Cont.** do Excel da 718
  (`_ler_718`) e grava **uma vez só** por cliente o mês da última compra = mês de hoje − Cont. (`mes_base`, `gravar_base_cont`, só onde
  `cont_base_mes` está vazio). O `carteira_truck_recalcular` calcula o Cont. pela base (32 → 33 → 34… por mês sozinho) enquanto a API não achar
  compra mais nova; comprou → vale a compra da API (volta a 0). Sem base, fica como antes (12 = 12 meses ou mais). Na tela, Cont. > 12 mostra o número.
  **Potencial (Pot.)** (TI, 17/12/2026: "pelo BI por enquanto"; calcular pelas compras talvez depois): a "Classificação de Potencial"
  P/M/G/AT da rotina 43 **não vem na API**; vem do BI (Analytics), atributo **"Potencial" 4576** do dataset TD_CLIENTE com **"Cód cliente" 1513**
  (`ler_potenciais`, lista ad hoc de ~325 mil clientes em ~3 s; "Não Atribuído" = em branco), em toda rodada do robô, mudando só quem está
  diferente (`gravar_potencial`). Segredos ANALYTICS_* no carteira-truck.yml. Diag (17/12): carteira do Truck 3.323 · P 2.170 · M 621 · G 427 ·
  sem 105. Na tela, selo colorido (AT roxo, G verde, M amarelo, P cinza).
  **Visual** (TI, 17/12/2026): linhas mais marcadas entre os clientes (borda + fundo alternado), botões 📞/WhatsApp/📍 numa linha só, e o selo
  azul **"📥 distribuído hoje"** em quem entrou na lista hoje (além do "agendado hoje" e "sem movimentação").
  **Da busca 🛞 Medidas para a lista de hoje** (TI, 17/12/2026; SQL **`71_carteira_truck_trazer_hoje.sql`**): clicar no nome do cliente ou em
  "✏️ Anotar" chama `carteira_truck_trazer_hoje(cod)` (dist_dia = hoje de Porto Velho; agendado continua agendado, os outros voltam a Pendente;
  histórico "📥 Entrou na lista de DD/MM/AAAA pela busca 🛞 Medidas"; só o vendedor do cliente, a gerente e o admin) e a tela abre no dia de hoje
  com a linha destacada (`irHoje`); no "Anotar" já abre a anotação. 📜 continua abrindo o histórico.
  **Lista colada no /admin** (TI, 17/12/2026): "📋 Colar a lista de e-mails" na seção do Truck lê cada linha (código do vendedor + e-mail),
  preenche e "Criar acesso de todos os preenchidos" (`truckCriar`, um por vez); linha sem e-mail é avisada. Os e-mails NÃO ficam no repositório.
  **Quadros no topo** (TI, 17/12/2026, acima dos dias da lista): 💰 Faturamento no mês (soma das compras do mês dos clientes da carteira, de
  qualquer loja, `carteira_truck_compras`) · ✅ Positivados (clientes que compraram no mês) · 💤 Inativos (Cont. ≥ 4) · 👥 Total de clientes. O
  vendedor vê os dele; a gerente/admin vê todos e, com o filtro de vendedor, os daquele vendedor. O botão 📜 da linha saiu e o "📋 Resumo do dia" também (TI): clicar no nome do cliente abre só o histórico normal, por data.
  Botões no fim da linha só com o símbolo: 📞 (verde) · WhatsApp · WhatsApp + 📍. Nas Ligações das lojas o botão de ligar também ficou verde. O ✏️ da linha saiu (TI, 18/12/2026): escrever no histórico é pela janela que abre ao clicar no nome do cliente.
  **Demanda do dia + Orçamentos 3 dias** (TI, 18/12/2026; SQL **`72_carteira_truck_demanda.sql`**, rodar depois do 69/70/71): ordem da tela =
  quadros · dias da lista · **busca** (código, nome ou parte do nome sem acento, "alo" acha CAVALO; só no botão Buscar/Enter; é só para olhar, não muda
  a lista; "✕ Fechar a busca" volta) · quadro **📋 Demanda do dia** (seção "📅 Agendados · prioridade" em cima, piscando com barra vermelha; agendado de
  outro dia = barra azul; depois "📥 Clientes distribuídos" com a etiqueta do motivo, ex. "distribuído hoje · 4 meses sem comprar"; "✅ Venda ganha" =
  comprou depois de entrar na lista) · quadro **🧾 Orçamentos 3 dias** (blocos **Atual · 1 dia · 2 dias** com o nome à esquerda; domingo não conta;
  o 3º dia some sozinho; só orçamentos de cliente DA CARTEIRA, feitos por qualquer pessoa em qualquer loja: vão para o dono da carteira; colunas Cód. ·
  Empresa (feito por, loja, hora) · Nº (abre os produtos) · Status (o mesmo do cliente) · Valor; ✅ Venda ganha se comprou no dia do orçamento ou depois).
  Colunas da demanda: Cód. · Cliente · Pot. · Celular · Cont. · Cidade · **🛞** · Status · **Orç. 30 dias** (soma de todos os orçamentos de 30 dias; clicar
  lista um embaixo do outro) · [Vendedor · Loja] · **faturamento do mês atual e dos 2 anteriores** ("10/2026 · 11/2026 · 12/2026", o atual à direita, sem centavos) ·
  ações. Números por `carteira_truck_resumo(p_hoje)` (security invoker: o vendedor só recebe os dele). **Venda perdida** (status `perdido`) pede o
  motivo (`MOTIVOS`; "Outro motivo" pede a anotação; `carteira_truck_marcar` ganhou `p_motivo`, coluna `motivo_perda`). **Histórico** só acrescenta:
  "✍️ Escrever no histórico" dentro da janela (o ✏️ da linha abre ela), data e hora sozinhas no **horário da cidade do cliente** (`fuso`: AC = Rio
  Branco, AM = Manaus, o resto Porto Velho). **🛞 Pneu do cliente** (`carteira_truck_pneus`, até 10 medidas; `carteira_truck_pneu` põe/tira e grava no
  histórico; sugestão = as medidas que ele mais comprou em 12 meses): no futuro o Caio manda a planilha e o admin cola em 🛞 Medidas → "📋 Colar a
  planilha do Caio" (`carteira_truck_pneus_importar`, "código; medida, medida"). O 🛞 Medidas lá em cima abre em **⭐ Pneu do cliente (potencial)**
  (clientes que têm a medida cadastrada) e tem a aba "📉 Comprava e parou" (a de antes). Sem o SQL 72 a página funciona como antes (colunas novas em branco).
  **📝 Cotação avulsa** (TI, 18/12/2026; SQL **`73_carteira_truck_avulsas.sql`**): orçamento aberto por um vendedor do Truck SEM o cadastro da empresa
  (cliente sem código, código 0/1 ou "consumidor final"; vendedor pelo `comercial.idvendedor` ou pelo nome) vira só uma contagem em
  `carteira_truck_avulsas` (nº, vendedor, loja, dia, valor; nada de cliente; o robô apaga as com mais de 40 dias; `avulsa_de`/`gravar_avulsas`).
  Vendedor: linha embaixo dos Orçamentos 3 dias "📝 Orçamentos abertos hoje sem o cadastro da empresa (cotação avulsa) … N" (só de hoje). Bel e admin:
  a mesma linha com todos e a coluna "Cotação avulsa" no **📊 Dashboard** (que agora abre também para a Bel) com Hoje · 3 dias · 30 dias.
  Conferir no 1º registro do robô a linha "📝 Cotações avulsas": se der 0 sempre, ver como o Movere manda o cliente da cotação sem cadastro.
  **Modo claro e colunas de valores** (TI, 18/12/2026): cabeçalho em 2 linhas ("Orçamentos · 30 dias" e "💰 Faturamento do cliente" em cima dos
  3 meses), cada mês numa coluna com divisória, números alinhados à direita, mês atual com fundo verde bem claro, mês sem compra = "R$ 0" apagado.
  No claro (`.fx-claro`, posto pelo paleta.js) as cores ficam firmes: cartões verde/azul/vermelho escuros, botões 📞/WhatsApp verdes cheios, "sem
  movimentação" amarelo clarinho (antes virava marrom), Cont. em tons claros. O escuro ficou igual.
  Selo comprido (ex.: "comprou este mês: manter o relacionamento") quebra dentro da célula do cliente (antes passava por cima de Pot. e Celular);
  cliente sem potencial no BI mostra "sem" pontilhado.
  **Filtro 🛞 na Demanda do dia** (TI, 18/12/2026, "no lado direito"): na linha dos status (Pendente · Agendou · … · Todos), à direita, "🛞 Pneu do
  cliente" com as medidas cadastradas dos clientes da lista (com quantos clientes) e ✕ para tirar (`PN_F`). Vale para o dia escolhido, "Os 5 dias"
  e "Toda a carteira"; os números dos status seguem o filtro. O botão "🛞 Medidas" do topo continua.
  **Filtro da Cidade** (TI, 22/12/2026: "um filtro do lado lá em cima da opção Cidade"): ícone de filtro no cabeçalho da coluna Cidade (`#fcid`,
  `ICONE_FILTRO`) abre a lista das cidades dos clientes da lista com quantos clientes (`#cid-pop`, "Todas as cidades" tira); a cidade escolhida aparece
  embaixo do título da coluna (`CID_F`, `cidDe`: mesma cidade exata, sem diferença de maiúscula/espaço); vale para o dia escolhido e "Toda a carteira",
  junto com o filtro do pneu; na busca não aparece.
  **Meses do faturamento do mais antigo para o atual** (TI, 18/12/2026): 10/2026 · 11/2026 · 12/2026 (o atual à direita, com o fundo verde),
  tudo centralizado, assim como "Orçamentos · 30 dias".
  **Demanda do dia sem os orçamentos** (TI, 18/12/2026; desfaz o "Orçamentos no Dia da lista" do mesmo dia): os chips do Dia da lista e o
  "📥 Clientes distribuídos" têm SÓ os agendados do dia e a distribuição de cada vendedor; orçamento fica só no quadro "🧾 Orçamentos 3 dias"
  (Atual = hoje, 1 dia = ontem, 2 dias = antes de ontem).
  **Dia da lista = 3 dias** (TI, 18/12/2026): os chips são sempre os 3 dias do quadro dos orçamentos (`dias3()`: hoje e os 2 dias antes, sem
  domingo; ex.: 16/12 · 17/12 · Hoje 18/12), "Os 3 dias" e "Toda a carteira"; a página abre (e ao trocar o vendedor volta) no dia de HOJE.
  **Orçamentos · 30 dias em tabela** (TI, 18/12/2026): a janela que abre ao clicar no valor da coluna mostra em cima "N orçamentos · total R$ X" e uma
  tabela tipo Excel, uma linha por produto: Data da cotação · CBA · Descrição · Marca · Qtd. · Valor enviado · Orçamento (só o código; clicar abre a imagem do orçamento).
  **Colunas centralizadas e selo só com o dia** (TI, 18/12/2026): Cód., Cliente, Pot., Celular, Cont., Cidade, Status, Orçamentos 30 dias e
  Vendedor · Loja centralizados; o selo azul mostra só "📥 distribuído DD/MM" (os meses sem comprar já estão na coluna Cont.).
  **Agendado piscando mais forte** (TI, 18/12/2026: no modo claro o rosa clarinho quase não aparecia): pisca do dia do agendamento até o status
  mudar; linha vermelho forte ↔ branco (claro) e vermelho escuro ↔ fundo (escuro), e o selo "📅 agendado hoje" pisca junto.
  **Robô acordado pelo Sync** (TI, 18/12/2026: o cron de hora em hora do GitHub pulou a manhã de 18/12 e a distribuição não saiu): o
  `acordar-robos` do `sync-televendas.yml` acorda o `carteira-truck.yml` em toda rodada de resultados (6h40 → distribuição do dia, pronta ≈ 7h);
  o cron fica de reserva. Distribuição só existe a partir de 17/12/2026 (1º dia do sistema; 16/12 fica vazio).
  **Roleta perfeita** (TI, 18/12/2026: "30 clientes: hoje 10, amanhã 10, depois 10, independente se aconteceu compra ou não"): `escolher`
  pega por dia carteira ÷ dias úteis do mês, quem nunca foi distribuído primeiro e depois quem foi distribuído há mais tempo; todos passam uma vez
  antes de alguém repetir, e a fila continua de um mês para o outro. Compra, orçamento, anotação ou agendamento NÃO tiram o cliente da vez (antes
  "trabalhado neste mês" e o agendado para frente ficavam fora). O agendado que entra na vez continua com o status e a data dele.
  **Orçamentos primeiro** (TI, 18/12/2026: "era para estar atualizado às 10h, 11h, 12h"): na rodada, a ordem é distribuição → orçamentos
  (segundos) → compras (os últimos dias + 1 mês antigo, até 1/3 do tempo) → recálculo → potencial 718 (1x por dia) → releitura do cadastro.
  Antes as compras dos meses antigos (~12 min cada) e a 718 vinham antes e os orçamentos de hoje só apareciam ~25 min depois do começo.
  **Demanda do dia enxuta + metas** (TI, 18/12/2026; SQL **`75_carteira_truck_metas.sql`**, rodar depois do 69/70/73): saíram os botões de status
  (Pendente · Não consegui contato · … · Todos; fica só o filtro 🛞), o chip "Os 3 dias" (fica 16/12 · 17/12 · Hoje 18/12 · Toda a carteira) e as
  colunas **Pot.** e **Vendedor · Loja**. O número de cada dia = clientes daquele dia ainda em **Pendente de contato**; o título mostra o total do
  dia e quantos pendentes. Na lista: **Pendente de contato em cima com fundo creme** (anotação não muda nada); **mudou o status → branco e vai para
  baixo** (`tr.pend`). Etiquetas "📥 distribuído" e "sem movimentação" saíram: só **💤 Inativo** (Cont. ≥ 4), além de agendado e Venda ganha.
  **Orçamentos 3 dias = só os que o próprio vendedor fez** para cliente da carteira dele (`feitoPeloDono`: `vendedor_cod` do orçamento, coluna nova
  do SQL 75 que o robô preenche com `comercial.idvendedor`; orçamento gravado antes, pelo nome). **Cotação avulsa** saiu de baixo dos orçamentos e
  virou o 5º quadro do topo **"⚠️ Orç. sem cadastro 30D"** = cotações sem o cadastro da empresa, ainda **abertas**, dos últimos 30 dias (vendedor:
  as dele; Bel/admin: todos ou o vendedor do filtro). `carteira_truck_avulsas.aberta` (SQL 75): o robô marca false a que virou O.S. (rodada curta)
  ou sumiu da lista de abertas de 90 dias (rodada completa, 1x por dia). **💰 Faturamento no mês com meta e barra**: meta por vendedor e mês em
  `carteira_truck_metas` (mes 'AAAA-MM'); sem meta = a do último mês cadastrado, senão **R$ 250.000**; "Todos os vendedores" = soma das metas dos
  vendedores ativos. **✏️ Editar metas** no topo só para a Bel e o admin (RLS: `ve_carteira_truck_tudo()` muda; o vendedor só lê a dele). Busca: exemplo
  "Batalhão acha 12 BATALHAO DE SUPRIMENTO".
  **Reler os orçamentos agora** (TI, 18/12/2026): entrada `orc_completo` do `carteira-truck.yml` (env `ORC_COMPLETO`) força a rodada completa
  dos orçamentos (90 dias: fecha os que viraram O.S., preenche `vendedor_cod` e marca as avulsas fechadas) fora das 6h40.
  **Amarelo forte e só o Nome** (TI, 18/12/2026): Pendente de contato = fundo **amarelo forte** (#fff8da no claro, amarelo bem claro escolhido pelo TI; a coluna do mês atual também fica amarela nessa linha); as linhas não têm mais
  listras (a listra das linhas pares cobria o amarelo e parecia intercalar); mudou o status = branco, embaixo. O nome do cliente em todo o
  controle é só o **Nome** do cadastro do Movere (razão social, `nome`), sem o Nome Fantasia/Apelido (a busca ainda acha pelos dois). A
  anotação não aparece mais na linha: só no histórico, clicando no nome do cliente.
  **Cor da linha pendente** (TI, 22/12/2026): a cor de antes do mouse em cima (#fff1bd no claro) virou a cor FIXA do Pendente de contato; com o mouse em cima fica um pouco mais forte (#ffe79a) e a linha INTEIRA muda junto (o mês atual e os botões também; antes o mês atual ficava no amarelo clarinho). Agendado (vermelho) não muda. **Não mexer em cor nenhuma sem o TI pedir.** **Mês atual sem cor própria** (TI, 22/12/2026): a coluna do mês atual (cabeçalho e linhas) perdeu o verde clarinho e segue a cor da linha, inclusive com o mouse em cima (antes ficava mais fraca no agendado).
  **Busca com amarelo** (TI, 18/12/2026): na 🔎 busca, o cliente em Pendente de contato que já entrou na distribuição (os 5%: hoje ou
  antes, `dist_dia` preenchido) também fica amarelo; quem nunca foi distribuído fica branco.
  **Orçamentos 4 dias** (TI, 18/12/2026): o quadro dos orçamentos tem 4 blocos, **Atual · 1 dia · 2 dias · 3 dias** (ex.: 18/12 · 17/12 ·
  16/12 · 15/12; domingo não conta; `dias3(4)`; o bloco "3 dias" em vermelho claro com a letra preta); o Dia da lista em cima continua com 3 dias (16/12 · 17/12 · Hoje 18/12).
  **Agendado sem piscar + dias úteis nas metas** (TI, 18/12/2026; SQL **`76_carteira_truck_dias_uteis.sql`**, rodar depois do 75): o agendado de hoje/atrasado
  fica só no topo com fundo **vermelho claro fixo** (#fee2e2 no claro), sem piscar. No **✏️ Editar metas** há o calendário do mês (igual ao Televendas):
  domingo já vem vermelho; clicar no dia marca/desmarca o que NÃO conta (gravado em `carteira_truck_metas` com `vendedor_cod` = 'feriado_DD', meta 0;
  o SQL 76 deixa todo vendedor ler essas linhas). O cartão 💰 mostra o **% desejado do dia** = dias úteis fechados (até ontem) ÷ dias úteis do mês
  (`duMeta`), o % da meta em verde (no ritmo) ou vermelho, e a marca do desejado na barra. A distribuição do robô continua com seg–sex.
  **Mais rápido** (TI, 20/12/2026: lentidão ao logar/abrir e ao clicar no orçamento; a tela NÃO mudou, conferido pixel a pixel): `carregar` pede
  tudo ao mesmo tempo e mostra a lista assim que os clientes chegam (faturamento, orçamentos, pneus e quadros se completam depois; `undefined` =
  carregando); `emPartes` lê as partes de 1000 juntas (o faturamento `carteira_truck_resumo` uma de cada vez: o banco calcula tudo a cada parte).
  Orçamento: a janela abre no clique ("Carregando orçamento…") e os do quadro 4 dias já ficam guardados (`guardarOrcs4`). Atualização de 5 em 5 min
  por trás (`atualizar`/`carregar(true)`): não apaga a lista nem mexe na rolagem; espera se tem janela aberta, um status/campo em uso ou a aba
  escondida. **⏱ Medidor só do admin** no fim da página ("carregou em X s: faturamento… · clientes…", `TEMPOS`): se o faturamento for o mais
  lento, o próximo passo é um SQL que acelere o `carteira_truck_resumo`. Teste com carteira inventada: lista em ~1,5 s (antes 4,5 s vendedor, 7,5 s
  gerente), janela do orçamento em ~0,1 s (antes ~1,4 s).
  **5 melhorias do TI (22/12/2026; SQL **`85_carteira_truck_grupos_retirada.sql`**, rodar ANTES de publicar; sem ele a página e o robô ficam como antes):**
  (1) Status sem "Aguardando retorno do WhatsApp" e "Retornar depois" (quem já está com um deles mostra "(status antigo)" até mudar; no retorno do
  agendamento "Não compareceu" vira Pendente de contato). (2) Botão WhatsApp da linha = link direto `api.whatsapp.com/send?phone=55…` SEM texto e sem
  janela (`waDireto`); o WhatsApp + 📍 continua igual. (3) **Distribuição nova** (`escolher_dia` no carteira_truck.py): só nos dias úteis do calendário do
  ✏️ Editar metas (domingo e dia marcado não contam; **sábado conta se não for marcado**); volta = o MÊS: quantidade do dia = clientes que ainda não
  passaram no mês ÷ dias úteis que faltam (com hoje); 2 = **Desafio do dia** (maior Cont.; `dist_tipo` 'desafio') e o resto de baixo para cima (menor
  Cont.; empate = comprou mais recente); **pausa de 25 dias** depois da compra (dia da compra = 1º; compra 01/12 → volta 26/12). **Feriado nacional não distribui** (`feriados_nacionais`: fixos + Carnaval e Sexta-feira Santa pela Páscoa; o Editar metas só mostra o mês atual, então 01/01 não dá para marcar antes). **Dezembro/2026 sem aumentar a quantidade** (TI, 22/12/2026): até `VOLTA_MES_DESDE` = 01/01/2027 o dia tem no máximo a quantidade de antes (carteira ÷ dias úteis de seg a sex), com a ordem e a pausa novas; a volta completa pelo mês começa em janeiro. Tela: seções
  **Agendados · Desafio do dia · Distribuição do dia** e etiquetas só de texto ("Agendado hoje", "Desafio do dia"). (4) **Grupos Truck** (botão no topo):
  o grupo é uma linha da carteira com **código negativo** (status, agendamento, histórico, retorno e distribuição funcionam igual); as empresas têm
  `grupo_cod` e somem da lista; uma empresa só em 1 grupo, só da carteira do mesmo vendedor (Bel/admin: qualquer vendedor). Linha do grupo: Cód. "Grupo ·
  N cadastros", Cont./última compra/telefone/cidade da empresa que comprou mais recente (`carteira_truck_grupo_calc`, chamado também no
  `carteira_truck_recalcular`), na linha só o nome do grupo (TI, 22/12/2026: a lista das empresas saiu da linha; aparece ao clicar no nome), faturamento e orçamentos somados na tela (`resuDe`), pneus juntos (`pnDe`), sem limite. Empresa que sai da carteira,
  muda de vendedor ou é tirada sai do grupo sozinha. (5) **Tirar da carteira** (botão no topo; tabela `carteira_truck_retiradas`): vendedor pede com
  motivo escrito (obrigatório) → a gerente do Truck conclui (já tirou no Movere: `retirado_de` = vendedor, sai da lista na hora) ou recusa com motivo →
  o vendedor vê a resposta (bolinha vermelha no botão + aviso no canto; `carteira_truck_retirar_visto`) → o robô confere no cadastro (`conferir_retiradas`:
  saiu = "conferido no Movere"; lido de novo e ainda com o vendedor = aviso vermelho para a Bel). Testes: `t_regra_nova`, `t_distribuir`.
  **Só sai quando o Movere confirmar** (TI, 22/12/2026; SQL **`88_truck_retirar_so_pelo_movere.sql`**): o Concluir da Bel NÃO esconde mais o cliente
  (nem tira do grupo); só registra a resposta. O cliente sai da Carteira Truck pela leitura do cadastro do Movere (outro Vendedor 1 → sai da lista; o
  recálculo tira do grupo), que dá a volta inteira a cada 3 a 4 horas de rodadas. O SQL 88 devolveu à lista quem já tinha sido escondido (`retirado_de`).
  **Pedido pelo STATUS** (TI, 22/12/2026; SQL **`91_truck_retirar_pelo_status.sql`**): o botão "Tirar da carteira" do topo é só da Bel e do admin
  (com a notificação); o vendedor escolhe **"Tirar da carteira"** no status do cliente → janela "Motivo do pedido obrigatório." + **Salvar pedido**
  (`pedirRetirar`, `carteira_truck_retirar_pedir`). Com pedido em andamento o status fica travado em "Tirar da carteira" com "aguardando a gerente" /
  "aguardando o Movere" embaixo (`pedidoAtivo`; nada é gravado no status do cliente). A Bel: **Confirmar pedido** (não tira da carteira; ela tira no
  Movere) ou **Recusar** com motivo (o cliente volta ao status de antes, porque o status nunca mudou). Confirmado e, **2 dias** depois
  (`PRAZO_RETIRAR`, contados da confirmação ou do último "Continuar", `prazo_desde`), o cadastro lido de novo ainda com o vendedor → aviso para a Bel:
  **Continuar** (avisa de novo em mais 2 dias) ou **Desistir** (situação `desistido`, o cliente fica) (`carteira_truck_retirar_decidir`). Pedido,
  resposta e decisão ficam no histórico do cliente.
  **Sem as linhas separadoras** (TI, 22/12/2026): a lista não tem mais as linhas "Agendados (N)", "Desafio do dia (N)", "Distribuição do dia (N)"; a
  ordem continua (agendados, desafio, distribuição; o Desafio do dia fica em cima só enquanto está Pendente de contato: mudou o status, desce como os outros, TI 22/12/2026) e as etiquetas "Agendado hoje"/"Desafio do dia" ficam na linha do cliente.
  **Orçamento que virou venda** (TI, 22/12/2026; SQL **`89_truck_orcamento_venda.sql`**: `carteira_truck_orcamentos.venda_os`/`venda_em`): em toda
  rodada o robô lê as O.S. COM NOTA dos últimos 7 dias (ConsultaOrcamentos status 2) e liga cada uma ao orçamento (`idcotacao`; `venda_do_orcamento`:
  hora da emissão da nota `dataemissaonf`, sem hora a da O.S. `datacricaoos`). Na 1ª vez (`vendas_dos_orcamentos`): grava a O.S. e a hora, fecha o
  orçamento e o status do cliente (ou do grupo dele) vira **Comprou**, com "✅ Comprou: o orçamento nº N virou venda · Venda confirmada: Sistema Movere"
  no histórico. No quadro "Orçamentos 4 dias" o orçamento continua no dia em que foi CRIADO, com "✅ Venda ganha" SÓ no que virou a venda (antes: qualquer
  compra do cliente no dia ou depois) e "Venda confirmada: Sistema Movere 22/12/2026 às 10:25" (TI, 22/12/2026: sempre a data e a hora; o status continua se chamando "Comprou"). **Mesma medida = mesma venda** (TI, 22/12/2026;
  SQL **`90_truck_mesma_venda.sql`**: `venda_de`): outro orçamento do MESMO cliente, feito até o dia da venda (até 30 dias antes), que tem uma das medidas que
  o cliente LEVOU na O.S. (`medidas_vendidas`: pneus com quantidade > 0) também mostra "✅ Venda ganha" com "Mesma venda do orçamento nº N (mesma medida)",
  ganha `venda_de` = nº do orçamento que virou a venda (na conta vale um só) e é fechado (`mesma_venda`). Medida diferente continua aberto. Sem o SQL 89, como antes.
  **Ícone do pneu desenhado** (TI, 22/12/2026: em alguns navegadores o emoji 🛞 aparecia como um quadradinho): a carteira usa o mesmo desenho
  de pneu do /resultados (`PNEU`, classe `.pneu-ic`) no botão da linha, no cabeçalho, no filtro, no botão Medidas e nas janelas; nos avisos de texto o emoji saiu. O botão do pneu na linha ficou sem a caixinha em volta (TI, 22/12/2026: "a borda branca ficou estranha"), o desenho maior (1,6×) e cresce um pouco com o mouse. O pneu do cabeçalho da coluna tem o mesmo tamanho do da linha (24 px, `th.thpn`).
  **⏱ Relógio da pausa de 25 dias** (TI, 22/12/2026, imagem de cronômetro dele): ao lado do nome do cliente (lista do dia, busca, Toda a carteira,
  Orçamentos 4 dias e 🛞 Medidas) um cronômetro desenhado com os dias que faltam da pausa depois da compra (`relogio`/`diasPausa`: comprou hoje = 25D,
  amanhã 24D … último dia 1D; no 26º dia volta para a distribuição e o relógio some). Pela `ult_compra` (grupo: a compra mais recente das empresas).
  **Potencial (Pot.) NÃO é mais usado** (TI, 22/12/2026: "pode excluir essa demanda e tudo sobre isso"): saiu do robô (BI de reserva `ler_potenciais`, `gravar_potencial`, segredos ANALYTICS_* do carteira-truck.yml), da tela (campo e estilos `.pot`) e do grupo; a coluna `carteira_truck.potencial` fica no banco sem uso (apagar depois, num SQL próprio, para não quebrar a página antiga no meio da publicação). A **rotina 718 continua 1x por dia só para o Cont.** (`cont_718`/`conts_718`, base dos meses sem compra de quem não compra há mais de 12 meses). O "(potencial)" da aba ⭐ Pneu do cliente no 🛞 Medidas é outra coisa (o pneu que o cliente usa) e ficou.
  **Quadros do topo contam o grupo como 1** (TI, 22/12/2026): ✅ Positivados (grupo conta se alguma empresa comprou no mês), 💤 Inativos (Cont. do
  grupo = o da empresa que comprou por último) e 👥 Total de clientes usam as mesmas unidades da lista (`doVend`: "Toda a carteira" = Total); o 💰
  Faturamento continua somando as compras de todas as empresas.
  **Tela principal mais leve** (TI, 22/12/2026: "muitos lags"): (1) `hojePVH` criava um formatador de data a cada chamada e era chamado em cada
  linha (~0,35 ms cada): agora um só formatador e o dia guardado por 30 s (desenhar da gerente com ~1.200 linhas: 434 ms → 17 ms); (2) `porTabela`
  não redesenha a lista quando o HTML é o mesmo (atualização de 5 em 5 min, retiradas) e, com mais de 80 linhas, põe 60 e as próximas 100 quando a
  rolagem chega perto do fim (`olharFim`, IntersectionObserver; `terminarTabela` põe tudo antes de procurar uma linha, ex. `irHoje`). Na gerente,
  "Toda a carteira" foi de ~45 mil para ~3 mil elementos na tela; mouse e rolagem sem travar. A tela não mudou.
  **Sempre Claro + vermelho Fox, sem o 🎨** (TI, 22/12/2026): `paleta.js` com `data-padrao="claro,#CC1F1F" data-fixo` (o `data-fixo` é novo no paleta.js:
  usa sempre a cor do padrão, ignora a escolha feita em outros sistemas e não põe o botão). **Botão "Medidas" do topo saiu** (TI, 22/12/2026); a
  janela 🛞 Medidas (e o "Colar a planilha do Caio" do admin) ficou sem botão no topo.
  **Nome novo: "Carteira de Clientes 2.0"** (TI, 22/12/2026; antes "Carteira Ativa Truck"): título da página, tela de login, bloco do FOXNET, prévia, /admin e o nome do workflow. Endereço, arquivos e tabelas continuam com "truck".
  **Pneus do cliente pelos MODELOS** (TI, 22/12/2026; SQL **`92_truck_pneus_modelos.sql`**, rodar ANTES de publicar): a janela do pneu da linha virou "Pneus do cliente · NOME": em cima os pneus do cliente (verdes, ✕ tira) e embaixo "Clique em um dos pneus que deseja adicionar para este cliente:" com os **modelos** (`carteira_truck_pneus_modelos`; clicou, sobe). Saíram a caixa de digitar, a explicação e o "Mais comprados nos últimos 12 meses". O **pneu do cabeçalho da coluna** só abre para o ADMIN (`abrirImportar`, janela `#j-pnadm`): colar a planilha do Caio, linha "código; medida" = pneu no cliente (`carteira_truck_pneus_importar`) e linha só com a medida = modelo (`carteira_truck_modelos_importar`), com a lista dos modelos e ✕ (`carteira_truck_modelo_tirar`). O SQL 92 apagou UMA vez todos os pneus que já estavam nos clientes (TI: "vão ficar zerados"; cópia em `carteira_truck_pneus_apagados_92`).
  **Pneus com espaço + modelos pelo filtro** (TI, 23/12/2026; SQL **`93_truck_pneus_com_espaco.sql`**, rodar ANTES de publicar): a medida guarda o espaço ("295 RODO", `truck_norm_medida` no banco, `normPn` na tela; antes virava "295RODO"); o SQL 93 pôs o espaço no que já estava gravado. Importar (pneu do cabeçalho): coluna 1 = código (vazia = modelo), coluna 2 = medidas separadas por vírgula, colando do Excel (tabulação) ou com ";"; a linha de título é ignorada (antes "\t295 RODO" virava código 295). Embaixo na janela do cliente aparecem os modelos + todas as medidas já cadastradas em algum cliente (as do filtro).
  **📎 Escolher planilha** (TI, 23/12/2026): na janela "Importar pneus", botão com o símbolo do Excel (desenhado na página, SVG) que lê o arquivo .xlsx/.csv (SheetJS de `public/vendor/`, carregado só no clique): 1ª planilha, coluna A = código (vazia = modelo), coluna B = pneus; o conteúdo vai para a caixa e o admin confere e clica em Importar. Símbolo do botão: pasta laranja com folha e seta verde (desenhado, escolha do TI). Em cima, "Como preencher a planilha" (tabela de exemplo) e **⬇ Baixar modelo da planilha** (`modelo-pneus-carteira.xlsx`); embaixo da caixa a **Prévia** (`lerImport`/`previa`): linha por linha "✅ pneus do cliente NOME", "✅ vira modelo", "⚠️ código não está na carteira: não entra", "⚠️ sem pneu na coluna B", "título: ignorada", com os totais; o Importar usa a mesma leitura.
  **Todo pneu dos clientes é modelo** (TI, 23/12/2026; SQL **`94_truck_modelos_dos_clientes.sql`**, rodar ANTES de publicar): o SQL 94 copiou os pneus que já estavam nos clientes para `carteira_truck_pneus_modelos` e o `carteira_truck_pneus_importar` também grava o pneu como modelo. A janela do vendedor mostra só os modelos como opção (sem nenhum modelo, as medidas dos clientes, como antes); em "Modelos cadastrados" cada um mostra quantos clientes usam e o ✕ tira a opção de todos (quem já tem continua com ele).
  **Faturamento da gerente do Truck** (TI, 31/12/2026, sem SQL): as vendas da Bel contam no 💰 Faturamento geral, em 2 partes: o login dela e a
  "CARTEIRA 2.0 BEL". O robô (`fat_gerente`) reconhece pelo NOME do vendedor na nota (o código que o TI tem é o de USUÁRIO do Movere, não o
  `idvendedor` da API) e grava em `carteira_truck_vendas.vendedor_cod` como `fat_bel` / `fat_carteira20`. No filtro de vendedor, só gerente e admin:
  "Meu faturamento Bel" e "Meu faturamento carteira 2.0" (o admin lê "Faturamento Bel" e "Faturamento carteira 2.0"); mudam SÓ o quadro do faturamento. Sem meta própria
  (a meta geral não muda), sem clientes, fora da distribuição, do Dashboard e do Editar metas. O registro do robô mostra quantas notas achou de cada.
  **💰 Faturamento no mês pelo VENDEDOR DA NOTA** (TI, 23/12/2026; SQL **`95_truck_faturamento_vendedor.sql`**, tabela `carteira_truck_vendas`, rodar ANTES de publicar): regra principal = todas as notas fiscais de VENDA que o vendedor emitiu (pela API, nunca pela 553), em qualquer loja e para qualquer cliente, MENOS as devoluções dele; nota cancelada depois não conta (vendeu dia 22, cancelou dia 23 = não teve a venda). Cliente da carteira da Natchely que o vizinho X vendeu conta para o vizinho X. O robô (`vendas_dos_vendedores`/`venda_do_vendedor`) relê o mês inteiro de todas as lojas em toda rodada e tira o que não veio mais (`tirar_canceladas`); o vendedor lê só as dele (RLS `meu_cod_truck`). Na tela o cartão soma `carteira_truck_vendas`; o texto do cartão NÃO muda (TI, 23/12/2026: continua "compras de MM/AAAA · …"); sem o SQL 95 ou antes da 1ª rodada, como antes. **Positivados** (desde o SQL 98: só as vendas do próprio vendedor da carteira, ver abaixo); as compras canceladas depois também saem de `carteira_truck_compras`. Conferido (diag 95, Natchely 01–23/12): notas dela R$ 122.213,56 = 553 do TI; o painel antigo dava R$ 123.606,43 (somava R$ 16.044,87 vendidos por outros e deixava fora R$ 14.652,00 dela para clientes de fora da carteira). Testes: `t_faturamento_do_vendedor`, `t_tirar_canceladas`.
  **Número dentro do pneu** (TI, 23/12/2026): na coluna do pneu, a quantidade de pneus do cliente (bolinha verde) fica DENTRO do pneu, no lugar da roda cinza (`.pn b` no meio), o pneu um pouco maior (2em; o do cabeçalho 30 px) e todos alinhados no meio da coluna. **Orçamento zerado não aparece** (mesmo dia): o quadro "Orçamentos 4 dias" não mostra orçamento com valor 0 (sem produto; `.gt("valor", 0)`); se depois o vendedor põe o produto, o robô (`produto_hoje`) muda o dia para o dia em que o produto entrou (e a hora de agora) e ele aparece nesse dia; a data fica nas rodadas seguintes. Teste: `t_orcamento_zerado_ganha_produto`.
  **Cont. vazio = S/C** (TI, 23/12/2026): na coluna Cont., o cliente sem o número (sem compra registrada) mostra **S/C** em cinza (antes ficava em branco).
  **Orçamento que virou venda sai do quadro** (TI, 23/12/2026; muda o "✅ Venda ganha" do quadro de 22/12): no "Orçamentos 4 dias" não aparece mais o orçamento com `venda_os` (o que virou a venda no Movere e os da mesma venda, mesma medida). O status do cliente continua virando Comprou e o histórico continua com a venda.
  **Comprou só no mês da compra** (TI, 23/12/2026; SQL **`96_truck_comprou_so_no_mes.sql`**, rodar ANTES de publicar): virou o mês, o status Comprou volta para Pendente de contato (`virar_mes` no robô, toda rodada: fica Comprou quem comprou neste mês ou foi marcado Comprou neste mês no histórico; histórico "📅 Virou o mês…"). O SQL 96 troca só o trecho do `carteira_truck_recalcular` que marcava Comprou em compra de qualquer mês (agora só compra deste mês; senão ficaria indo e voltando). Teste: `t_comprou_so_no_mes`.
  **S/C é prioridade no Desafio do dia** (TI, 23/12/2026): cliente com Cont. vazio no Movere (S/C) vem ANTES de todos no Desafio do dia (acima de 158, 190 meses…), então no começo do mês os S/C são os desafios da equipe; na distribuição normal eles ficam por último (guardados para o desafio). `escolher_dia`, teste `t_sc_primeiro_no_desafio`.
  **Cont. vazio no Movere fica vazio (S/C)** (TI, 23/12/2026; SQL **`97_truck_cont_vazio_sc.sql`**, rodar ANTES de publicar): o recálculo punha Cont. = 12 em quem não tinha compra nos 12 meses da API nem o Cont. da 718 (campo vazio no Movere); agora fica vazio (= S/C na tela, prioridade no Desafio do dia) e os que já tinham o 12 automático voltam a vazio na rodada seguinte. Só troca esse trecho do `carteira_truck_recalcular`.
  **S/C no topo e inativo** (TI, 23/12/2026): na lista, o S/C vale mais que qualquer Cont. alto (140, 150…): fica em cima dentro de cada parte (Desafio do dia; e entre os Pendentes de contato e entre os que já mudaram de status; os agendados do dia continuam em primeiro). O S/C também é **💤 Inativo** (quadro do topo e etiqueta na linha; "Cont. ≥ 4 ou S/C").
  **Faturamento do cliente só do DONO da carteira** (TI, 23/12/2026; SQL **`98_truck_fat_cliente_dono.sql`**, rodar ANTES de publicar): as colunas 10/2026 · 11/2026 · 12/2026 (`carteira_truck_resumo`) somam só as notas que o vendedor dono da carteira emitiu (cliente da carteira que comprou com outro vendedor: essa venda fica fora das colunas). `carteira_truck_compras.vendedor_cod` (o robô grava `Comercial.idvendedor` e, 1 vez só, relê os 3 meses das colunas: estado `compras.vendedor3`). Cont. e última compra continuam com as compras de qualquer vendedor. Teste: `t_compra_guarda_vendedor`. **Positivados = só as vendas do dono** (TI, 23/12/2026, corrige o "qualquer vendedor"): conta cada cliente (o grupo = 1) para quem o PRÓPRIO vendedor da carteira vendeu no mês (`doDono` em `desenharKpis`, pelo `vendedor_cod` da compra).
  **Desconto na imagem do orçamento** (TI, 22/12/2026, orçamento 956354): o Movere às vezes grava o preço unitário cheio e o desconto só no total do item; agora o desconto = tabela × qtd − total do item (`imagemOrc`). Se o total do Movere for diferente de mercadorias − descontos (frete ou outra despesa), aparece a linha "Outros valores do orçamento".
  **Sem o botão 📞 Ligar** (TI, 22/12/2026: o tel: não ligava direto para o cliente; ficam só WhatsApp e WhatsApp + 📍) e **"⚠️ Tirar da carteira" logo abaixo de "Venda perdida"** na lista de status (com o ⚠️, TI 23/12/2026).
  **Saiu da carteira pela API** (TI, 24/12/2026: o cliente 184768 foi para a "CARTEIRA 2.0 BEL" no Movere e continuou com a Natchely, porque a
  API simplesmente parou de devolver o cliente na leitura do cadastro): o `varrer` guarda em `varredura.vistos` quem a API devolveu na volta com um
  vendedor do Truck no Vendedor 1; no FIM de uma volta lida desde a página 1 (`vistos_ok`), cliente da carteira (código > 0) que não apareceu sai
  (`sumiram_da_api`). **Trava pela 718** (TI, 24/12/2026): esses clientes são conferidos na rotina 718 do vendedor dele (`membros_718`/`_codigos_718`,
  só os vendedores com cliente sumido): fora da 718 → sai (na_carteira = false + histórico "Saiu da carteira de NOME: …"); ainda na 718 → NÃO sai e vira
  aviso (SQL **`99_truck_alerta_718.sql`**, `carteira_truck_alerta_718`, quadro vermelho no topo da carteira só para supervisores do Truck e admin,
  `ve_carteira_truck_tudo`; "✔ OK" = `carteira_truck_alerta_718_ok`; o robô apaga o aviso quando a API volta a mostrar o cliente ou ele sai); 718 do
  vendedor falhou → não mexe. O histórico fica (é pelo código do cliente): se ele for para outro vendedor do Truck, aparece para essa pessoa com tudo.
  **A API e a 718 precisam concordar** (TI, 24/12/2026; SQL **`100_truck_alerta_tipo.sql`**, coluna `tipo`): no fim da volta o robô gera a 718 dos 17
  vendedores; sumiu da API e não está na 718 = sai sozinho, sem perguntar · `sem_api` (sumiu da API, está na 718) e `sem_718` (está na API com o vendedor,
  mas não na 718 dele) = só aviso, coluna "Situação" no quadro, sem botão de tirar (só ✔ OK; aviso que muda de situação volta mesmo com OK). Quem vê:
  quem tem Supervisor · Carteira Truck no 🔐 Acessos (`gerente_truck`) e o admin. Sem o SQL 100 o caso `sem_718` fica de fora.
  **Positivado, filtro de orçamento e quem saiu** (TI, 24/12/2026; SQL **`101_truck_saiu_so_supervisor.sql`**, rodar ANTES de publicar): o status
  "Comprou" aparece como **"✅ Positivado"** (só o texto; o valor no banco continua `comprou`, regras iguais). Filtro no cabeçalho "30 dias" da coluna
  Orçamentos (`ORC_F`, `#forc`, mesmo ícone da Cidade): Todos · **Sim** (com orçamento em 30 dias) · **Não** (sem). Cliente que saiu da carteira
  (na_carteira = false) não é apagado: o antigo dono não lê mais o cliente nem o histórico (regras de leitura do SQL 101 pedem `na_carteira`); o
  supervisor e o admin acham pela 🔎 busca (`buscarSairam`, linha cinza "Saiu da carteira de NOME no Movere", clicar no nome abre o histórico).
  **Novo Cont. pelos itens do Truck, só do dono** (TI, 24/12/2026; SQL **`102_truck_cont_familias.sql`**, rodar ANTES de publicar): o Cont. (meses
  desde a última compra), a pausa de 25 dias (relógio), o status Positivado e o quadro ✅ Positivados contam só a compra dos itens das famílias
  **17, 31, 35, 10, 7 e 1** + o item **10074** (serviço prestado, família 4) (`FAMILIAS_CONT`, `ITENS_CONT_FIXOS`, `itens_cont` pelo cadastro da API,
  guardado 1 dia em `.cache/truck_cont_itens.json`), feita pelo VENDEDOR DA CARTEIRA. `carteira_truck_compras.cont_ok` (o robô marca; as antigas
  por `marcar_cont_ok`). **Histórico inteiro** (`historico_cont`, estado `compras_cont`): de hoje para trás, 1 mês por vez em cada rodada (12 meses
  com todas as compras, antes só as que contam), até 6 meses seguidos sem nota nenhuma. Enquanto não termina, quem não tem compra nos meses já
  lidos fica com o Cont. da 718 (como antes); terminou, não achou = **S/C** e a 718 não é mais usada para o Cont. O orçamento que vira venda só põe
  Positivado se a O.S. é do dono e tem item que conta. Teste: `t_cont_familias`. **Leitura do histórico PAUSADA** (TI, 24/12/2026: "vou mandar uma ideia nova
  do Cont."; `PAUSA_HIST_CONT = True`): o `historico_cont` não lê nada e o recálculo segue com a 718 de base; o mês em que parou fica em `compras_cont`.
  **Cont. de QUALQUER vendedor da rede** (TI, 24/12/2026; SQL **`104_truck_cont_rede.sql`**, rodar depois do 102): o Cont. conta a última compra
  dos itens das famílias (`cont_ok`) feita com qualquer vendedor da rede Fox; o relógio de 25 dias, o status e o quadro Positivado continuam só
  com a venda do vendedor da carteira com item das famílias (`ult_compra`); o faturamento não muda. A base da 718 e o S/C também olham as compras
  de qualquer vendedor. Grupo: o menor Cont. das empresas (`carteira_truck_grupo_calc`, sem mudança).
  **Cont. pela planilha "Novo Cont Truck" + API** (TI, 24/12/2026; SQL **`105_truck_cont_planilha.sql`** + carga única da planilha, gerada fora do
  repositório porque tem códigos de cliente): a base do Cont. (`cont_base_mes`) = mês da última compra positiva na planilha do TI (jan/2021–dez/2026,
  BI com as famílias MULTIMARCAS TRUCK, PNEUS IMPORTADOS TRUCK, TRUCK PROMETEON, TRUCK/AGRO BRIDGESTONE, VULCANIZAÇÃO / CONSERTO, RECAPAGEM e SERVICOS
  PRESTADOS sem os grupos de serviço tirados; devolução não conta). Cont. = meses desde o mais recente entre essa base e a última compra desses itens
  pela API (qualquer vendedor); sem nenhum dos dois = **S/C**. A carga cria a marca `carteira_truck_estado` 'cont_planilha' (sem ela o SQL 105 segue
  como o 104). Famílias achadas PELO NOME em `/api/EstruturasDeItens` (`FAMILIAS_CONT_NOMES`, `GRUPOS_FORA_NOMES`, `familias_e_grupos`; diag 96:
  1, 4, 7, 10, 17, 31, 35 = as 6 de antes + SERVICOS PRESTADOS com 48 itens, 772 de fora pelo grupo) + o item 10074 fixo (não vem no cadastro); se
  faltar alguma pelo nome, nada muda na rodada. `REGRA_CONT`: regra nova = o robô remarca o `cont_ok` de todas as compras uma vez. A 718 não grava
  mais a base (`cont_718` saiu da rodada; continua na conferência da carteira). As mesmas famílias valem para o timer e o Positivado (só do dono).
  O workflow guarda `.cache` (actions/cache). Teste: `t_familias_pelo_nome`.
  **Sem remarcar o passado** (TI, 24/12/2026: "a planilha já cobre o passado"): as compras já guardadas não são remarcadas com a regra nova
  (`REGRA_CONT` saiu); só as notas novas seguem as 7 famílias. A leitura do histórico continua pausada.
  **Conferência dos clientes só à noite** (TI, 24/12/2026): as rodadas de 30 em 30 min (seg–sex 6h40 … 19h10, sáb 6h40 … 13h10) fazem tudo
  como antes (notas de hoje, orçamentos, distribuição, faturamento, virada do mês) MENOS a leitura do cadastro. O cadastro inteiro (Vendedor 1)
  + a conferência com a 718 (sai sozinho / avisos `sem_api` e `sem_718`) roda 1x por dia depois da última rodada (`hora_da_conferencia`:
  seg–sex a partir das 19h, sáb das 13h, domingo não; estado `conferencia`), sempre desde a página 1 (`recomecar_volta`), e continua sozinha em
  partes de 50 min (entrada `so_cadastro` do carteira-truck.yml) até ler tudo (~3 a 4 h). Teste: `t_conferencia_so_a_noite`.


  **Orçamento do vendedor tira das tarefas futuras** (TI, 24/12/2026; SQL **`103_truck_orc_tira_do_mes.sql`**, coluna `carteira_truck.fora_mes`, rodar
  ANTES de publicar): orçamento (com valor) feito neste mês PELO VENDEDOR DA CARTEIRA para um cliente que ainda não entrou na lista do mês →
  `orc_tira_do_mes` (logo depois dos orçamentos, em toda rodada): status "Orçamento enviado" (só se estava Pendente de contato; agendado etc. não
  mudam), `fora_mes` = 1º dia do mês e histórico "🧾 O vendedor fez o orçamento nº N…". O `escolher_dia` não escolhe quem tem `fora_mes` deste mês
  (o vendedor fica com menos tarefas); na virada do mês volta para a fila. Grupo: vale o grupo. Teste: `t_orc_tira_do_mes`.
  **Status só pelo vendedor** (TI, 29/12/2026; SQL **`107_truck_status_manual.sql`**, rodar ANTES de publicar): (1) **o status NUNCA muda
  sozinho**: orçamento do vendedor não vira mais "Orçamento enviado" (continua tirando das tarefas futuras do mês e fica a linha no histórico;
  `orc_tira_do_mes`) e a compra / o orçamento que virou venda não viram Positivado (histórico "🛒 O orçamento nº N virou venda…", tipo `venda`;
  `vendas_dos_orcamentos`; o SQL 107 tirou o "Comprou depois de entrar na lista" do `carteira_truck_recalcular`). O relógio de 25 dias continua.
  A etiqueta "✅ Venda ganha" só aparece com o status Positivado marcado pelo vendedor. (2) **Roleta só com Pendente de contato**: cliente com
  qualquer outro status (inclusive agendado para frente, por mais longe que seja) não é tarefa do mês (`escolher_dia`). (3) **Virada do mês**: TODOS
  os status voltam para Pendente de contato, menos o **Agendou**, que fica com a data até o vendedor dar o retorno (`virar_mes`; fica quem teve o status
  mudado no mês, histórico tipo status/retorno; agora roda ANTES da distribuição). (4) **Histórico com 30 dias · 90 dias · Tudo** (abre em 30 dias;
  o filtro por data mostra só os dias do período escolhido; `H_PER`, `histDesde`). Testes: `t_roleta_so_pendente`, `t_comprou_so_no_mes`.
  **Sem a etiqueta "virou O.S."** (TI, 29/12/2026): no quadro "Orçamentos 4 dias" o orçamento fechado não mostra mais "virou O.S." ao lado do nº (o histórico continua igual).
  **Remarcar o agendamento** (TI, 30/12/2026, sem SQL): cliente já em "📅 Agendou" pode escolher "📅 Agendou" de novo no status; abre a mesma janela com
  "Agendamento atual: DD/MM/AAAA. Escolha a nova data." (anotação opcional). Antes não abria, porque o navegador só avisa quando a opção muda
  (`selStatus`: o "Agendou" de agora é uma opção escondida). A data antiga continua no histórico. Fechar sem salvar não muda nada.
  **Faturamento no dia** (TI, 31/12/2026, sem SQL): quadro "📅 Faturamento no dia" ao lado do Faturamento no mês, com a MESMA regra do Atacado: notas de
  hoje do vendedor menos devoluções × meta do dia dinâmica = (meta do mês − faturado até ontem) ÷ dias úteis que restam, contando hoje. Mudou a regra num,
  mudar no outro. Em "Todos" entram as vendas da Bel (sem meta); no filtro dela mostra só as vendas do dia dela.
  **Filtro de orçamento ignora o zerado** (TI, 31/12/2026, sem SQL): "Sim" = valor maior que zero em 30 dias (`orc30_valor`, a mesma regra da
  coluna); antes contava a quantidade (`orc30_qtd`) e trazia cliente só com orçamento de R$ 0, sem produto, com a coluna vazia.
  **Ordem da tela** (TI, 31/12/2026, sem SQL): quadros do topo → "🧾 Orçamentos 4 dias" → "Dia da lista" + busca → "📋 Demanda do dia"
  (antes os orçamentos ficavam embaixo de tudo). Os dias e a busca ficam junto da lista porque só mexem nela.
  **Sem a janela de retorno do agendamento** (TI, 31/12/2026, sem SQL; desfaz o "Retorno obrigatório" de 17/12): a janela "Como foram os agendamentos?"
  (Comprou / Fechou em outro local / Não compareceu / Mudou a data / Ainda negociando) saiu. O agendado que passou do dia sem status continua no topo,
  em vermelho, todos os dias ("Agendado para DD/MM, sem retorno", a data original não muda), igual para vendedor, Bel e admin, até remarcar ou mudar o
  status. O histórico ainda mostra os retornos antigos e o Dashboard continua com "Agendados sem retorno". A função `carteira_truck_retorno` ficou no banco sem uso.
  **Sem a janelinha do canto** (TI, 24/12/2026): o aviso flutuante dos pedidos de "Tirar da carteira" (`aviso-ret`) não aparece mais; fica só o número vermelho no botão "Tirar da carteira".
  **Sem a Fernanda** (TI, 22/12/2026: "remover por enquanto; no futuro, se eu quiser, informo"): o `fernanda.js` não é carregado na carteira
  (linha comentada no fim do carteira-truck.html; para voltar, descomentar).
  **Endereço próprio** (TI, 21/12/2026): **https://carteira-fox-truck.vercel.app** (domínio criado pelo TI no Vercel, projeto fox-descontos).
  `middleware.js` (`ehDominioTruck`/`ehDoTruck`, `TRUCK_URL`): a raiz abre a carteira; só a carteira e o que ela carrega (tema-comum, paleta,
  Fernanda, vendor, logo) ficam lá, o resto vai para fox-descontos; no FOXNET `/carteira-truck` leva para o endereço novo (com a cor escolhida).
  `fox-descontos.vercel.app/carteira-truck` continua. A raposa volta para foxnet-intranet. Login guardado por endereço: 1ª vez entra de novo.
  **De 30 em 30 minutos** (TI, 22/12/2026; SQL **`87_agenda_truck_30min.sql`**): a agenda do Supabase chama o `carteira-truck.yml` seg–sex 6h40
  (a lista do dia), 7h10, 7h40 … 19h10 · sáb 6h40 … 13h10 (26 horários `truck_HHMM`, `sempre_valendo` = avisa o robô de verdade mesmo com a agenda
  em modo teste) com `minutos` = 20 (rodada de ~20 min: cotações e vendas completas, a releitura do cadastro com o tempo que sobra). O Sync NÃO acorda
  mais o Truck. Cron de reserva `25 10-22 * * 1-6`: pula se a rodada da agenda terminou há menos de 40 min (`carteira_truck_estado` chave `rodada`).
  **1ª carga**: o `workflow_dispatch` só funciona com o workflow na `main`, então a leitura começa depois do merge. **Prévia** com dados
  inventados: `/carteira-truck-previa.html`.

## 📦 Carteira Atacado 2.0 — branch `carteira-atacado`

- Pedido do TI (30/12/2026): **cópia SEPARADA** da Carteira de Clientes 2.0 (Truck) para o Atacado. Página `public/carteira-atacado.html`, robô
  `carteira_atacado.py` (workflow `carteira-atacado.yml`), tabelas e funções `carteira_atacado_*` (SQL **`110_carteira_atacado.sql`**), testes
  `python tests/test_carteira_atacado.py`. **Mudou uma carteira, a outra NÃO muda** (ajuste que o TI pedir numa só entra só nela). Endereço próprio
  https://carteira-fox-atacado.vercel.app (`middleware.js`: `ehDominioCarteiraAtacado`); bloco no FOXNET.
- **Vendedoras (Vendedor 1)**: 322540 Alyssandra · 309110 Camila Silva · 318707 Camila Ramos · 303101 Nayza · 291608 Niorrana · 324865 Rafaela
  (`carteira_atacado_vendedores`). Cada uma vê só a dela, pelo **`perfis.cod_atacado`** (não é o `cod_movere` do Truck; a mesma pessoa pode ter os 2).
  **Supervisor** (Kleber): `gerente_carteira_atacado` em `perfis.funcoes`, separado do `gerente_atacado` (metas do Resultado Atacado). No 🔐 Acessos:
  Supervisor · 📦 Carteira Atacado, Vendedor · Só Carteira Atacado e "📦 Colar a lista das vendedoras" (código + e-mail). No lote:
  "supervisor carteira atacado". O SQL 110 pôs o `cod_atacado` no `admin_salvar_perfil`.
- **Diferenças do Truck**: Cont. e Positivado contam **qualquer produto ou serviço** (sem famílias; sem `cont_ok`): Cont. =
  última compra com qualquer vendedor da rede; Positivado = só a venda da dona da carteira. Base do Cont. pela **rotina 718**, uma vez por
  cliente (`cont_base_mes`); sem compra = S/C. Volta do mês completa desde o 1º dia. Endereços: a Matriz primeiro, sem as recapagens; textos e imagem do
  orçamento só "Fox Pneus". Metas próprias (✏️ Editar
  metas), começaram com as de dez/2026 do Resultado Atacado; sem meta cadastrada = 0.
- **Horários** (SQL **`111_agenda_atacado_30min.sql`**, rodar SÓ no fim): 15 min depois do Truck, seg–sex 6h55 … 19h25, sáb 6h55 … 13h25;
  conferência dos clientes seg–sex 23h10 e sáb 17h10 (espera até 25 min se a do Truck ainda lê: `esperar_truck`, só LÊ `carteira_truck_estado`).
  A distribuição só começa quando a agenda chama (`agenda=true` → estado `agenda.ligada`), com a 1ª leitura completa, as compras dos 3 meses e o Cont. da
  718 (`pode_distribuir`). O cron de reserva não faz nada antes disso.
- **Ordem da tela** (TI, 31/12/2026, só no Atacado): quadros do topo → 🧾 Orçamentos 3 dias → carteira de clientes (dias, busca e lista). No Truck os
  orçamentos continuam embaixo.
- **Orçamentos 3 dias** (TI, 31/12/2026, só no Atacado): blocos **Atual** (verde), **1 dia** (azul, a cor do "1 dia" do Truck) e **2 dias** (rosa, a cor
  do "3 dias" do Truck); domingo não conta (`dias3()`, os mesmos dias do Dia da lista). No Truck continuam 4 blocos.
- **Sem o timer de 25 dias** (TI, 31/12/2026, só no Atacado: o cliente compra várias vezes no mês): saíram o cronômetro da tela e a pausa depois da
  compra na distribuição. Continua 1 vez por mês por cliente, só quem está em Pendente de contato e sem orçamento do vendedor no mês. No Truck o
  timer continua.
- **Agendamento igual ao Truck** (TI, 31/12/2026, sem SQL): remarcar escolhendo "📅 Agendou" de novo (veio na cópia) e **sem a janela** "Como foram os
  agendamentos?". O agendado que passou do dia fica no topo, em vermelho, até remarcar ou mudar o status. `carteira_atacado_retorno` ficou no banco sem uso.
- **Pneus embaixo do faturamento** (TI, 31/12/2026, só no Atacado; SQL **`112_atacado_pneus_mes.sql`**): nas 3 colunas de mês, "N pneus" menor e mais claro, só onde há
  faturamento (0 pneus = comprou outra coisa). `carteira_atacado_resumo` ganhou `pn_m0..2`; `carteira_atacado_eh_pneu` = a mesma regra do `eh_pneu` do Resultado Atacado
  (medida no nome; câmara, protetor e bico não). Só as vendas da dona da carteira, como o faturamento. Mudou o `eh_pneu`? Mudar os dois.
- **Pneuzinho = histórico de compras por medida** (TI, 31/12/2026, só no Atacado, sem SQL; no Truck continua o pneu cadastrado): clicou no pneu da linha, digita ou
  escolhe a medida que o cliente já comprou (12 meses, `carteira_atacado_compras`) → Data · Produto · Qtd. · Valor unitário (total do item ÷ quantidade = o que
  ele pagou; a soma dos itens bate com a nota). **Medida = tamanho + tipo no nome do produto** ("175/70R14 MISTO A/T"; `medidaTipo`): o campo `medidaPneu` do
  Movere está vazio nos pneus de carro (conferido 31/12). A busca aceita sem barra ("757014 misto at"; `chaveMed`/`achaMed`). Saíram do Atacado o cadastro de
  pneu do cliente, a importação (pneu do cabeçalho) e o filtro "Pneu do cliente"; as tabelas `carteira_atacado_pneus*` ficaram no banco sem uso.
- **Pneu se conta pelo CÓDIGO no cadastro, não pelo nome da nota** (TI, 31/12/2026, SQL 113): na nota o Movere troca o nome de muitos pneus por texto fiscal
  ("II E IPI EM GM", "COD FAB ANTIGO…"); pelo nome dez/2026 dava 3.006 pneus e eram ~14.200. `cadastro_pneus` lê `/api/Itens` 1 vez por dia (famílias
  1/17/30 a 36, sem câmara/protetor; guardado em `carteira_atacado_estado` chave `pneus`), `marcar_pneus` põe o nome do cadastro e `p: true` no item da compra e
  `arrumar_compras` acerta as já guardadas. O resumo e o pneuzinho usam o `p`.
- **Coroa 👑 = ATACADO PREMIUM** (TI, 31/12/2026, SQL 114, só no Atacado): coluna entre o Cód. e o Cliente. `/api/Clientes` traz `tabelaDePreco`
  (2 ATACADO, 5 ATACADO PREMIUM) → `carteira_atacado.tabela_preco`, atualizada na conferência da noite; grupo tem coroa se alguma empresa dele for Premium.
  Filtro no cabeçalho da coroa (`PRE_F`: todos · com · sem), igual ao dos orçamentos; soma com os de cidade e de orçamento.
- **Status por ORÇAMENTO, não por cliente** (TI, 31/12/2026, SQL 115, só no Atacado): `carteira_atacado_orcamentos.status` = pendente · agendou (data) ·
  sem_retorno · perdido (motivo); salva com `carteira_atacado_orc_marcar`, que grava no histórico do cliente com o nº do orçamento. O robô não mexe no status.
  Agendado para hoje ou atrasado vai para o bloco **Agendados**, em cima; orçamento com mais de 3 dias muda o status na janela "30 dias". O cliente não tem mais
  coluna Status, "Dia da lista", Desafio do dia nem etiqueta Venda ganha; a lista é a carteira toda. "Tirar da carteira" fica no histórico do cliente.
- **Sem distribuição** (TI, 31/12/2026): `DISTRIBUIR = False` no robô (nem virada do mês do status) até o TI definir o método novo. O SQL 111 liga só a atualização.
- **Faturamento do cliente = a rede toda** (TI, 31/12/2026, SQL **`116_atacado_faturamento_total.sql`**, só no Atacado): as 3 colunas de mês (valor e pneus) somam tudo que
  o cliente comprou, com qualquer vendedor (vale sobre "só as vendas da dona" acima). O topo não muda: Faturamento no mês = notas da vendedora menos
  devoluções. **Positivados** também é a rede toda: cliente que comprou no mês com qualquer vendedor (na página, sem SQL). Devolução não é descontada das colunas do cliente (o TI decidiu deixar assim).
- **Faturamento no dia** (TI, 31/12/2026, só no Atacado, sem SQL): quadro ao lado do Faturamento no mês; notas de hoje do vendedor menos devoluções × **meta do dia
  dinâmica** = (meta do mês − faturado até ontem) ÷ dias úteis que restam, contando hoje (calendário do ✏️ Editar metas): sobe para quem está atrasado, cai para
  quem está à frente e não muda durante o dia. No "todos", a conta é com a soma das metas e das vendas. Domingo e feriado não têm meta. Verde só com 100% ou mais.
- **🎯 Desafios do Dia** (TI, 31/12/2026, só no Atacado, sem SQL): 2 clientes por vendedor no **topo da carteira**, com a etiqueta preta "Desafio do Dia" (a do
  Truck; sem bloco próprio, que tinha 3 e saiu no mesmo dia; os filtros valem para eles também). Fila (`fila_desafio`): **só quem está sem orçamento em 30 dias**
  (de qualquer vendedor; grupo: nenhuma empresa com orçamento), do Cont. mais antigo (S/C primeiro) para o mais novo. O robô (`desafios_do_dia`, 1ª rodada do dia útil) pega os
  2 seguintes que ainda não foram desafio **no mês**; passaram todos, a vendedora fica sem desafio até virar o mês (sem repetir). A tela mostra só os de hoje. Grava só `dist_dia` e `dist_tipo` = 'desafio'; não mexe em status nem no histórico e não é a distribuição antiga (que segue desligada).
- **Orçamento zerado não conta** (TI, 31/12/2026, igual ao Truck): filtro de orçamento e Desafio do Dia usam o valor em 30 dias maior que zero (`orc30_valor`, a regra da coluna), não a quantidade.
- **Ordem da carteira** (TI, 31/12/2026, só no Atacado): Desafio do Dia, depois o maior valor na coluna Orçamentos 30 dias até o menor; os sem orçamento por último, por Cont. (S/C primeiro).
- **Super Meta e Mega Meta** (TI, 31/12/2026; SQL 117: colunas `super_meta`/`mega_meta` em `carteira_atacado_metas`): o supervisor preenche no ✏️ Editar metas (podem ficar
  em branco; Super > Meta, Mega > Super). O quadro Faturamento no mês mostra o caminho em 3 trechos (`trilhaMetas`: cada trecho enche no seu intervalo) e a faixa com a meta batida e
  quanto falta para a próxima. Equipe = soma, só se todos com meta tiverem a deles. Sem o SQL 117 ou sem Super Meta: o quadro de antes. A meta do dia continua seguindo só a Meta.
- **1ª carga** (depois do merge e do SQL 110): rodar o `carteira-atacado.yml` à mão; ele se chama de novo até ler o cadastro inteiro (horas). Depois
  rodar mais uma vez para compras, orçamentos e a 718; o TI confere alguns clientes (Cont.) e só então roda o SQL 111.

## 📦 Resultado Atacado — branch `resultado-atacado`

- Página **`/atacado`** (`public/atacado.html`; aba e cartão "Resultado Atacado" em /resultados). **Visual copiado do painel
  do Televendas** (mesmo CSS, pedido do TI 25/11/2026): Meta 1 / Meta 2 (+10%) / Meta 3 (+20%), KPIs (faturamento do setor,
  % da meta, % desejado do dia, falta, setor precisa por dia) + "Pneus no mês"; tabela **por vendedor** (principal) com Meta,
  **últimos 5 dias úteis** (passar o mouse mostra clientes, itens e o valor; sem nome de cliente), faturamento do mês, pneus,
  precisa por dia e % atingido; linha verde no ritmo / vermelha abaixo; TOTAL
  SETOR; tabela **Por loja** (hoje, mês, % do setor, clientes, itens, pneus, ticket). Seletor de mês. Pede login.
  Vendedores sem meta (quase sempre devoluções, valor negativo) ficam lá embaixo: 🔻 Mais informações → "↩️ Devoluções e
  outros vendedores" (pedido do TI, 25/11/2026); o TOTAL SETOR já desconta.
  **Editar metas** (admin e gerente de todas as lojas): meta 1 de cada vendedor + feriados (dias úteis igual ao Televendas).
- **Só a equipe do Atacado, 2x por dia** (decisão do TI, 26/11/2026): acordado pelo sync-televendas das **7h45** e na **rodada das 18h**
  (≈ 17h40; desde 27/11/2026, o cron das 8h chegou a rodar às 16h23); os crons 8h e 17h30 ficam de reserva. Entram só os 7 de `EQUIPE_ATACADO` (Rafaela, Niorrana, Camila
  Feitoza, Alyssandra, Camila Brilhante, Nayza, Kleber; nome do relatório comparado sem acento, aceita nome cortado).
  **TOTAL SETOR = soma deles** (com as devoluções deles). O quadro **"Por loja" saiu** da página: o Movere soma todos os
  vendedores na loja e não dá para separar. `atacado_lojas` agora só tem a linha `TOTAL`. A página continua aberta.
  **Nomes curtos** na página (`EQUIPE_ATACADO` = nome no Movere → NAYZA, CAMILA SILVA, CAMILA RAMOS, ALYSSANDRA, NIORRANA,
  RAFAELA, KLEBER). **Metas do Atacado = Prime / Master (Prime + 10%) / Suprema (Master + 10% = Prime × 1,21)**
  (`META_MULT = [1, 1.1, 1.21]`, planilha do TI). Metas reais de nov/2026 no **SQL 32** (Prime do time R$ 4.830.000;
  Kleber sem meta). Quem é da equipe e não tem meta fica no fim da tabela com "SEM META".
- Robô **`resultados_atacado.py`** (workflow `resultados-atacado.yml`, antes acordado com o Varejo 7h45–17h45; grupo
  de concorrência **`movere-553`** igual ao Varejo: nunca os dois ao mesmo tempo no mesmo login): rotina 553 com
  `TABELAS_ATACADO` (2 ATACADO + 5 ATACADO PREMIUM), **todas as lojas** (`gerar(..., lojas=[])`), todas as famílias, frete;
  mês (+ pneus do mês com `FAMILIAS_PNEUS_ATACADO`: inclui TRUCK, MULTIMARCAS TRUCK, TRUCK/AGRO e TRUCK PROMETEON, que tem
  câmaras; RECAPAGEM fica fora) e os últimos 5 dias úteis (hoje e o dia anterior sempre; os outros só se faltarem;
  linha `TOTAL` em `atacado_lojas` marca o dia lido). Nos dias 1–3 fecha o mês anterior. ≈ 2–5 min.
  Conferido em 25/11/2026: o total do mês bateu com o relatório 553 do TI (soma dos vendedores = total).
- **🏭 Venda GM** (**saiu da tela em 22/12/2026**, TI: "excluir essa análise de GM": o botão do /atacado foi tirado; o robô continua gravando `gm_vendedores` e as regiões seguem no Resultado Geral Rede; TI, 30/11/2026; SQL **`37_venda_gm.sql`**, tabela `gm_vendedores`): botão "🏭 Venda GM" embaixo do mês no /atacado abre um
  painel à parte, **sem meta**: vendas da loja de Guajará-Mirim (`ma.codigo_gm`, pelo nome do estabelecimento) por vendedor, hoje, pneus hoje,
  últimos 5 dias úteis, mês e pneus do mês (`montar_gm`/`venda_gm` no resultados_atacado.py, na mesma rodada do Atacado; mês + cada dia).
  **Só quem trabalha no posto** (TI, 30/11/2026): `equipe_gm()` lê os vendedores dos filtros dos relatórios "Vendas Guajará Região …" do painel do Kleber (1186670) no BI (33 nomes) e `montar_gm` fica só com eles (dados pela API). Nov/2026: loja inteira R$ 4.245.777 (18) → equipe R$ 3.447.625,13 (16) = FOX-GM do "Faturamento LOJAS" no centavo. Se o BI falhar, mostra a loja inteira. **Por região** (SQL **`38_venda_gm_regioes.sql`**: `gm_vendedores.regiao`, períodos `regiao`/`regiao_hoje`, cod = "região|código"): `equipe_gm` também lê de cada relatório os vendedores e as **cidades** (atributo 1527) e `montar_regioes` soma pela API vendedor + `Cliente.cidade` (`_cidade` normaliza acento e D'OESTE). Nov/2026: as 7 regiões batem com o BI no centavo. O filtro de família do Auto Center VLH NÃO é aplicado (sem ele bate; a API não traz família de caminhão). Uma venda pode estar em 2 regiões, como no BI. Canceladas fora. `buscar_paralelo` marca cada nota com `_loja`.
  **Tela da Venda GM** (TI, 04/12/2026): só o **📍 Por região** aparece; o geral da loja (cartões + tabela por vendedor) fica fechado num
  link discreto "Ver vendas geral da loja FOX-GM" embaixo (`#gm-geral`, lembra aberto/fechado em `localStorage gm_geral`; sem regiões, abre sozinho).
  **Topo do Atacado igual ao Varejo** (mesmo dia): 4 cartões + "Pneus no mês" na mesma linha (`#kpis` com 6 colunas ≥ 1000 px); o
  "% desejado do dia" foi para dentro do cartão "% da meta".
  **Pneus hoje** também no Atacado (coluna "Pneus hoje", cartão "Pneus no mês · Hoje: N", e no mouse dos dias), como no Varejo.
- **Passeio × Truck + metas de dez/2026** (TI, 22/12/2026, planilha "Objetivo Venda Atacado"; SQL **`84_atacado_truck_metas_dez.sql`**: coluna
  `truck` em `atacado_vendedores`/`atacado_lojas` + metas de dez: Alyssandra 570 mil, Camila Ramos 920 mil, Niorrana 1,04 mi, Nayza 1 mi, Camila
  Silva 1 mi, Rafaela 470 mil = R$ 5.000.000; Kleber sem meta): **Truck = itens das famílias de caminhão 17/31/35** do cadastro (`FAMILIAS_TRUCK`,
  `cadastro_truck`/`guardar_truck` no resultados_varejo.py, guardado em `.cache/cadastro_truck.json`; o `_cadastro_api` agora lê 8 páginas ao mesmo
  tempo, ~4 min), proporcional na nota (`montar_api`, `TRUCK`); Passeio = venda − truck. Conferido 01–20/12: o Truck de cada vendedora = famílias
  17 + 31, igual à planilha no centavo. Tela: colunas **Passeio · 🚚 Truck** antes do Faturamento do mês (só quando o robô separou). **Metas do
  Atacado = Meta · Super Meta (+15%) · Mega Meta (Super + 15%)** (`META_MULT = [1, 1.15, 1.3225]`; Televendas e Varejo continuam +10%/+20%).
  Bonificação da planilha NÃO aparece (TI). Dias úteis: o TI marca no ✏️ Editar metas.
- **📦 Gerente do atacado** (TI, 03/12/2026: acesso do Kleber; SQL **`46_gerente_atacado.sql`**): função no /admin ("Gerente do atacado", sem loja) =
  `'gerente_atacado'` em `perfis.funcoes`; `edita_metas_atacado()` (= `ve_todas_ligacoes()` ou gerente do atacado) nas regras de `atacado_metas`;
  o /atacado mostra "✏️ Editar metas". NÃO muda as metas do Varejo nem vê as Ligações das lojas.
- SQL **`30_resultados_atacado.sql`**: `atacado_vendedores`, `atacado_lojas` (periodo `mes`/`dia`), `atacado_metas`
  (`v:COD` e `feriado_DD`; metas de EXEMPLO de nov/2026, 8 vendedores, R$ 5,2 mi). Testes: `python tests/test_resultados_atacado.py`.

## 📈 Funil do televendas — branch `funil-televendas`

- Pedido do TI (27/11/2026): botão **"📈 Estatísticas"** no topo do /televendas.html (ao lado do filtro de data) abre o painel
  (`public/funil-televendas.js`; o botão fica EMBAIXO do filtro de data e só aparece para o ADMIN, decisão do TI 27/11/2026)
  com o funil **entrou → cotou → agendou → comprou** e estatística (níveis 1, 2 e 3 do pedido).
- Robô **`funil_televendas.py`** (workflow `funil-televendas.yml`, todo dia 6h30, 12h30 e 18h30): leads do Kommo do **Funil Principal
  sem as etapas de disparo** (9 - DISPARO e 8 - Disparo Noturno; decisão do TI), últimos 4 meses. Datas pelo histórico de eventos do
  Kommo (`custom_field_ID_value_changed`): cotou = "2 - Fez cotação" ou "3 - Cotação criada pela IA" (iguais); negociou = "4 -
  Negociação realizada"; agendou = "6 - Agendamento IA" ou "7 - Agendamento". Sem marcação de cotação, vale a 1ª cotação do
  televendas no Movere pelo telefone. **Comprou / foi à loja** = nota no Movere pelo telefone a partir da entrada, **ou a cotação do
  cliente virou O.S.** (TI, 27/11/2026: "cotação que virou O.S. é venda"; `movere_api.cotacoes_que_viraram_os`, status 2 com nota e 1
  aberta; vale com outro telefone na nota); senão a coluna **VENDA GANHA** do Kommo (`closed_at`) ou o campo "1ª Venda". SQL
  **`34_funil_cotacao_os.sql`** (rodado): `funil_leads.cotacoes` (nºs das cotações do lead) e `compra_fonte` (os · movere · venda_ganha ·
  1a_venda), painel "11. De onde veio cada compra". Ranking: intervalo cruza a média e |z| < 1 = **"dentro do esperado"**;
  "inconclusivo" só com menos de 30 clientes ou |z| ≥ 1 com o intervalo cruzando a média. Perdido = "venda perdida" + motivo (Kommo ou campo "Motivo de perda";
  "Motivo indefinido" = agendou e não foi). **Fora da conversão**: "Outros produtos" (produto que a Fox não trabalha), "Chamou
  errado", "Curtidas do Instagram", "Contato com RH", "Cidade sem loja", "Sem cidade".
- **Carga desde 01/2025, aos poucos** (TI, 27/11/2026): uma linha por lead em `funil_leads` (sem nome; telefone só como código
  HMAC com a chave do robô, para cruzar com o Movere). 1ª rodada = últimos 4 meses; cada rodada seguinte lê os leads ATUALIZADOS
  desde a última (`filter[updated_at]`) + marcações novas + vendas/cotações dos últimos 10 dias (Analytics + API) e volta
  **2 meses** no histórico (`MESES_POR_RODADA`) até `INICIO_HIST` (01/2025). Estado em `funil_estado` (`carga_desde`,
  `ultima_rodada`). Datas juntadas pela mais antiga (`juntar`). **Entrou** = "1 - Contato Inicial", alguma etapa, ou aberto/ganho (conferido 28/11/2026 com o filtro do TI no Kommo "Trackeamento ·
  1 - Contato Inicial: Sim", nov: Kommo 11.179 × robô 11.221, 99,2% têm o Contato Inicial; o cartão "Entraram" mostra "no Kommo N (Contato
  Inicial) · N fora da conta");
  **"Disparo sem sucesso"** fica fora (disparo que terminou em venda perdida). Períodos: mês, 30d, 90d, ano, ano passado, tudo.
- Contas em **`funil_calculo.py`** + **`funil_estatistica.py`** (sem bibliotecas): funil e gargalo; tempo (mediana principal, média,
  Q1–Q3, P90, outliers 1,5×IQR, histograma, boxplot); velocidade = oportunidades × conversão × ticket ÷ ciclo; aging (parado acima
  do P75 da etapa); coortes por mês de entrada (compra em 30 dias); ranking justo (z-score + Wilson 95%, "inconclusivo" com menos de
  30 clientes ou intervalo cruzando a média); diagnóstico (etapa em que cada uma mais perde); Kaplan-Meier; controle semanal (média ±
  2 desvios); lead scoring (regressão logística, AUC nos 20% mais recentes); previsão do mês (vendido + Σ chance × ticket, faixa 95%);
  alertas; leitura estruturada no fim. `window.FE_FUNIL` para a Fernanda.
- **📋 Pelo Kommo (Trackeamento)** (TI, 28/11/2026; SQL **`35_funil_campos_kommo.sql`**: `funil_leads.campos` text[] com os campos "Sim"
  AGORA '1'..'7', `etapa` aberto/ganha/perdida, `entrou` false = "adicionado" sem Contato Inicial nem etapa, guardado só para este quadro):
  `pelo_kommo` no funil_calculo, igual aos filtros do TI no Kommo. Significado (TI): 1 Contato Inicial = entrou · 2 Fez cotação = equipe ·
  3 Cotação criada pela IA = a IA fez o orçamento · 4 Negociação · 5 Recuperação Inicial = passou pela etapa "8 - Disparo Noturno (Cotação)" e recebeu a mensagem das 19h30 (o Kommo marca sozinho ao entrar na etapa; não quer dizer que respondeu) · 6 Agendamento IA = a IA
  sozinha agendou · 7 Agendamento = a equipe agendou ou conferiu o da IA (IA confirmada = 6 e 7). Nov/2026 no Kommo: alguma forma 16.073 ·
  Contato 11.136 · cotou (só o campo 2 "Fez cotação", o geral) 7.212 · cotação da IA (campo 3) 7.102 (a diferença = cotou sem passar pela IA) · sem Contato e cotou 71 · adicionados 4.937 · Agend. IA 1.758 · Agend. 1.828 · os dois 1.632 (VENDA GANHA 462 ·
  perdida 820). A 1ª rodada com o SQL 35 relê os cartões só para os campos (`campos_desde` em `funil_estado`).
  **📋 Trackeamento do Kommo · campos 1 a 7** (TI, 05/12/2026; só na tela, `funil-televendas.js`, acima do "Pelo Kommo"): tabela simples Campo ·
  O que quer dizer · Clientes · % de quem chamou (sobre o 1) · Detalhe, com o significado do TI: 1 Contato Inicial = cliente que chamou (entrou no
  Kommo) · **2 + 3 = Fez cotação** (a cotação da IA é cotação: soma sem contar o mesmo cliente 2 vezes = `cotou` + `so_cotacao_ia`) · 4 Negociação
  realizada · 5 Recuperação Inicial = **cliente que retornou de algum disparo** (TI 05/12; antes estava "recebeu a mensagem") · 6 Agendamento IA = a IA
  atendeu e agendou porque o cliente disse que iria à loja · 7 Agendamento = cliente que fez agendamento · VENDA GANHA.
  **🌙 Disparo noturno** (mesmo SQL 35: `respondeu`, `disparo` = grupo "Disparos" do Kommo, campos "Respondeu" e "Disparo" id 777920 com 9
  opções: Sucesso no disparo, Não tem interesse, Não respondeu 48h, Falha no envio, Outras respostas, Oferta 5 anos, Avaliação, Resgate, Já recebeu
  tentativa de resgate): recebeu (campo 5) × não recebeu, por resposta → cotou, agendou, VENDA GANHA e compra no Movere (`disparos` no funil_calculo).
  **Perda pela equipe × automática** (SQL 35 `perda_auto`, TI 28/11/2026): motivo na etapa "venda perdida" (loss_reason) = a equipe marcou;
  motivo só no campo "Motivo de perda" (783662) = o Kommo perdeu sozinho (ex.: Não respondeu, Não respondeu as tentativas, Agendou e não foi
  na loja, Cotação: Pendente de encerramento). "Por que perdemos" mostra as duas tabelas (`motivos_equipe` / `motivos_auto`).
- **12. Inteligência de mercado** (briefing do TI, 06/12/2026; seção nova das Estatísticas abaixo da "11"). O **KOMMO_TOKEN não lê o texto das
  conversas** (`/ajax/v3/leads/{id}/events_timeline` dá 403 com o token; `/api/v4/events` não traz o texto; nenhum campo do lead guarda a medida).
  **Coleta (etapa 1)**: SQL **`49_inteligencia_mercado.sql`** (`mercado_conversas`: um registro por lead com medidas do cliente, medidas orçadas
  pela IA "MEDIDA|Segmento", segmentos falados, 1º/último preço (⦿ … por *R$), 1ª/última mensagem do cliente, sem_estoque, categorias preco ·
  comprou_outro · sem_interesse e as 3 últimas frases curtas mascaradas; só o admin lê; `mercado_juntar_lote` só a chave de serviço;
  `mercado_resumo` periodo 90d/desde_0109 lido por `ve_funil()`). Função **`supabase/functions/kommo-mensagens/index.ts`** (colada pelo TI;
  Verify JWT desligado; segredo `KOMMO_WEBHOOK_SEGREDO` no endereço `?k=`): recebe o **webhook do Kommo** ("Incoming message received" e
  "Outgoing message sent", formulário `message[add][N][text|entity_id|type|created_at]`) e a **carga única pelo Chrome**
  (`public/mercado-carga.js`, colado no Console do Kommo logado ou rodado pelo Claude for Chrome: lê `/api/v4/leads` desde 01/09/2026 e o
  `events_timeline` de cada um com a sessão do navegador, type 89 = cliente, 90 = enviada, manda lotes de 20; continua de onde parou).
  Regras da leitura (`medidas`, `segmentoDe`, `categorias`, `resumir`, `agregar`): largura 135–335, perfil 25–85, aro 12–24; "Ex: 175/65R14" da
  IA não conta; medida/segmento da IA só das linhas "⦿". Testes: `node tests/test_kommo_mensagens.mjs`. **Etapa 2** (TI, 06/12/2026; robô **`inteligencia_mercado.py`**, workflow `inteligencia-mercado.yml`, **todo dia às 23h + seg–sáb às 6h40** (TI, 09/12/2026: o cron da meia-noite atrasou 11 h em 08/12; seg–sex a última rodada do Sync (18h10) chama com `esperar=23:00` e o job `esperar` aguarda; sáb/dom cron 23h; reserva seg–sex 00h30 que pula se já rodou nas últimas 3 h; o Sync das 6h40 chama de novo, pronta ≈ 7h10: **de manhã não relê as notas do período** (TI, 09/12/2026: ~1 h na API do Movere junto com o Sync; `notas_so_novas`, 4h–14h de Porto Velho): usa as guardadas pela rodada das 23h em `.cache/mercado_notas.json` (actions/cache, só número da nota/O.S., loja, dia, valor, medidas e código do cliente) e lê só do dia anterior à última rodada até hoje; a das 23h relê tudo e pega os cancelamentos; sem o arquivo guardado lê tudo; `NOTAS_COMPLETAS=1` força); ~25 min + as conversas do dia): lê do Kommo TODOS os funis desde 01/09/2026 (55 mil cartões em ~4 min), loja = campo 776466 ("Porto Velho - RO" = Matriz; sem loja = "Sem loja"), medidas = campo **Produtos (829923)** + as do cliente nas conversas, segmento = campo **Segmento (829925)** + conversa; senão o da IA para a medida (só se for um) ; senão "Não identificado". Cotou = recebeu preço na conversa, campos 2/3 do Trackeamento ou cotação do televendas (782403) pelo telefone. Fechou = 3 caminhos: telefone na venda (742591 + O.S. da API) · cotação virou O.S. (ConsultaOrcamentos status 2 e 1, `idcotacao`; o nº é igual ao do 782403, conferido) · código do cliente (`Cód cliente` do 742591 / `cliente.idclifor` da O.S.; código com mais de 5 telefones = consumidor final, fora; só vendas que não foram achadas pelo telefone). Telefones genéricos fora (`tel_generico`). Regra dos 60 dias em `compras_validas` (âncoras: entrada, cotação, outro lead do mesmo telefone; depois só com `comercial.idoperador` de `televendas_config.OPERADORES`). Grava `mercado_resumo` (90d, desde_0109). **Preenche Produtos e Segmento** (PATCH em lotes de 50, só cartões com os DOIS vazios e medida do CLIENTE na conversa; `preenchimento`); a carga inicial (12.618) foi feita pelo Chrome do TI. Teste sem gravar: diag-api-varejo parte 31 (06/12: 12.619 com medida, 1.436 fecharam desde 01/09). Tela: seção "12. Inteligência de mercado" (`mercado()` no funil-televendas.js): seletor 90 dias / desde 01/09 e loja, cartões, funil das perdas (6 tipos), top 10 medidas com o segmento, por loja, segmento, Misto mais procurado e os 3 caminhos. Testes: `python tests/test_inteligencia_mercado.py`.
  **O webhook da tela do Kommo só tem "Mensagem recebida"** (TI, 07/12/2026: 224 cartões em 1 noite, nenhum com a mensagem da IA). Por isso a
  **hora do preço** também vem da marcação "2 - Fez cotação"/"3 - Cotação criada pela IA" no histórico de eventos (`marcacoes_preco`, 23 mil cartões)
  e "Sumiu" só é decidido com a conversa lida (`conversa`). Documentação do Kommo (lida pelo GitHub, 07/12/2026): **`GET /api/v4/talks/{talk_id}/messages`**
  (texto, `type` incoming/outgoing, filtro por data, 250 por página) e `GET /api/v4/talks` (conversa → lead) exigem o escopo **"Histórico de chats
  externos"** (integração privada + token de longa duração; planos Trial/Pro/Enterprise, senão 402); o webhook **`add_outgoing_message`** (mensagem
  enviada) existe, mas só pela API `POST /api/v4/webhooks` (a tela só mostra a recebida). **Integração privada "Robô Fox Mercado"** (TI, 07/12/2026;
  escopos "Acesso aos dados da conta" + "Histórico de chats externos"; token de longa duração no segredo **`KOMMO_TOKEN_CHATS`**): funciona
  (teste: 8 conversas, 78 enviadas + 58 do cliente, todas com texto). **`mercado_conversas.py`** lê `/api/v4/talks` (da mais nova para a mais
  antiga, SEM link de próxima página: segue até a página mais antiga que 01/09) e `/talks/{id}/messages`, resume com as MESMAS regras da função
  kommo-mensagens (porte em Python; testes `python tests/test_mercado_conversas.py` com os mesmos exemplos) e grava por `mercado_juntar_lote`
  (fonte `carga`). No máximo 5 pedidos/s (a IA do Kommo usa a mesma conta). ≈ 1.250 conversas por dia (~120 mil desde 01/09): a 1ª carga vai em
  partes (`CONVERSAS_MINUTOS`, padrão 90; entrada `minutos_conversas`); continua de onde parou (`ja_lida`: cartão lido pela API depois da última
  mensagem da conversa). A carga pelo Chrome (`mercado-carga.js`) não é mais necessária. **Produtos e Segmento pela COTAÇÃO** (TI, 21/12/2026: "mais seguro do que ler as mensagens"): cartão com Produtos E Segmento vazios recebe as medidas e o segmento da 1ª cotação do televendas (782403/782276) do telefone, de 01/10/2026 em diante (`COT_DESDE`), feita no dia em que o cartão entrou ou depois e antes do próximo cartão do mesmo telefone (`preenchimento_cotacao`, `proximo_cartao`); várias cotações no mesmo dia juntam os itens. Segmento pelo nome do item (`item_da_cotacao`, `SEG_COT`): LISO → Liso · MISTO A/T, T/A, H/T → Misto · MUD/M/T → Lameiro · CARGA → **Carga**; 2 segmentos orçados = "Liso / Misto"; item sem segmento = só a medida. A conversa só vale para quem não tem cotação. Nunca sobrescreve (um dos dois preenchido = não mexe). Teste sem gravar (diag 90, 21/12/2026): 60.300 cartões, 43.489 vazios, **8.296** pela cotação, 19 só pela conversa. Teste: `t_produtos_pela_cotacao`. **Medida em partes** (TI, 08/12/2026: "185/65" numa mensagem e "15"/"ARO 15" depois): `medidas_em_partes` no `mercado_conversas.py` junta largura/perfil com o aro das próximas 4 mensagens do cliente em até 30 min (número sozinho 12–24, "aro 15", "r15") ou "185/65 aro 15" na mesma mensagem; outra medida no meio não mistura; "185,65" e datas não contam. Cartão sem medida do cliente mas com orçamento da IA, lido antes de 08/12/2026, é lido de novo (`REGRA_PARTES` no `ja_lida`). A função do webhook (uma mensagem por vez) não junta partes. Formatos aceitos (mesmo dia): também "185/65 15", "185x65 r15" e "185/65r-15" (`RX_MED` igual no mercado_conversas.py, inteligencia_mercado.py e kommo-mensagens); "185.65.15" não (pode ser preço). Período **"Este mês"** (`mes`, TI 07/12/2026) além de 90 dias e desde 01/09; quadro **"ℹ️ Como cada número é calculado"** no fim da seção 12 (entrada, procura, cotação, venda e os 3 caminhos no Movere, regras, perdas, conversões). **Cada venda numa linha só** (`caminhos.combos`: 📞🧾 telefone e cotação batem · 📞 só telefone · 🧾 só cotação · 🪪 cadastro). **Conversão da cotação = quem recebeu o preço E fechou ÷ recebeu o preço** (`fechadas_cotacao`; antes o numerador tinha também quem fechou sem cotação). Quadro **🔍 "Pediram a medida, mas não aparece que receberam o preço"** (`sem_preco`, `sem_preco_fechou`) com os 40 cartões mais recentes de cada lista (`ids_sem_preco_fechou`, `ids_sem_preco`, só o nº do cartão) com link para o Kommo, para conferir. Cada linha do quadro das vendas também tem os cartões (`caminhos.combos_ids`, 30 mais recentes). **Liso + Misto no mesmo orçamento não duplica** (TI, 07/12/2026): 1 procura por medida que o CLIENTE pediu; a IA mandou a mesma medida nos 2 segmentos e o cliente não disse = "Não identificado"; o que o cliente falou vence; medida só da IA não conta (explicado no quadro ℹ️).
  **🧾 Conferir venda por venda** (TI, 07/12/2026; SQL **`50_mercado_vendas.sql`**, tabela `mercado_vendas`, só o admin lê; o robô troca a lista
  inteira a cada rodada por `mercado_vendas_trocar`): na seção 12, `<details id="ft-vendas">` carrega ao abrir (partes de 1000) uma linha por venda:
  cartão do Kommo (link) · entrou · loja do cartão · nº da cotação · nº da O.S. · nº da nota (742591 `idnotafiscal` ou a O.S. da API) · loja que
  vendeu · data · valor · como achou (📞 telefone · 🧾 cotação virou O.S. · 🪪 cadastro; "operador do televendas na O.S."; "O.S. aberta, sem nota";
  ⚠️ não aparece que recebeu o preço). Segue o período e a loja escolhidos em cima (pela data de entrada no Kommo), busca por nº e filtro por
  caminho. `lista_vendas` no robô (só números, nada de nome nem telefone). Sem o SQL 50 o robô avisa e segue.
  **🗂️ Clicar na medida + "Vendidos no período"** (TI, 08/12/2026; SQL **`51_mercado_cartoes.sql`**, tabela `mercado_cartoes`, só o admin lê;
  o robô troca a lista inteira em partes de 2000 por `mercado_cartoes_trocar(p_linhas, p_limpar)`): `lista_cartoes` grava cada cartão com medida
  (entrou, loja, medidas, segmentos, recebeu o preço e quando, fechou, 1ª compra e valor, tipo de perda, motivo do Kommo, se a conversa foi lida e a
  última frase curta do cliente com números → ••••). Na tela, a medida da tabela "As 10 medidas mais procuradas" é um link (🔎) e há a caixa "Outra
  medida": abre `#ft-cart` com os cartões daquela medida no período/loja (filtros ✅ Fecharam · ❌ Receberam o preço e não fecharam, com os 6 motivos
  · ⚪ Não aparece que receberam o preço), link para o Kommo. **Vendidos no período** (`vendidos_por_medida`; `mercado_resumo.dados.vendidos` e
  `vendidos_lojas`): todas as vendas do televendas no período PELO DIA DA VENDA, por medida dos itens da nota (`notas_por_os` guarda `meds`): as
  contadas num cartão (mesmo de quem entrou antes) + as sem cartão; loja = a do cartão, sem cartão a que vendeu. Coluna na tabela das medidas e
  linha "🏆 Medidas mais vendidas no período". "Fechadas" e a conversão continuam pela ENTRADA (quem chamou em 30/11 e comprou em 05/12 não aparece
  em "Este mês" de dezembro, mas aparece nos Vendidos de dezembro). Sem o SQL 51 o robô avisa e segue.
  **✅ Validação do televendas** (TI, 08/12/2026; SQL **`52_validacao_televendas.sql`**, tabela `validacao_televendas` chave (loja_cod, os), só o
  admin lê; robô **`validacao_televendas.py`**, workflow `validacao-televendas.yml` **3 vezes por dia, seg–sáb**: acordada pelo Sync das **6h40, 11h45 e 17h45** (o cron das 6h00 do GitHub não rodou em 08/12/2026; os crons 6h00, 12h00 e 17h45 ficam de reserva; sáb à tarde só o cron) (TI, 08/12/2026; vendas até HOJE; a cotação de hoje só chega no Analytics de madrugada); tela com filtro por **dia da venda** e colunas **Achado em** (`achado_em`) e **Incluído em** (`atualizado_em` de lancado/resolvido); tela `public/validacao-televendas.js`, botão
  "✅ Validação" ao lado de "📈 Estatísticas", só admin): o cliente cota com o televendas, vai à loja e a loja faz OUTRA cotação → a O.S. sai sem
  operador. O robô cruza as cotações do televendas (782403 + 782276) desde o dia 1º de DOIS meses atrás (`inicio_janela`: dez → 01/10, jan → 01/11)
  que NÃO viraram O.S. (idcotacao de ConsultaOrcamentos status 2/1) com as vendas do Varejo (tipo de preço 1/11, notas da API sem canceladas) dos
  últimos 7 dias de todas as lojas (volta até a venda mais antiga ainda "para lançar"/"erro", até 30 dias: `inicio_com_pendentes`; TI 08/12/2026, 2 vendas de 01/12 ficaram paradas) (**cadastro de pneus guardado**, TI 09/12/2026: com o Movere instável a API deu 400/503 no meio do `/api/Itens` e a Validação parou inteira; agora `cadastro_carro` do resultados_varejo.py segue com a última lista guardada em `.cache` (actions/cache, também no validacao-televendas.yml) ou a do repositório, avisa no registro e não grava por cima; teste `tests/test_cadastro_reserva.py`), pelos 8 dígitos do telefone, venda no dia da cotação ou depois. O.S. já com operador (qualquer) → fica (vira
  "resolvido"); sem operador → linha "pendente" com a operadora da **1ª cotação** no período (TI, 08/12/2026: quem atendeu primeiro; `casar_nome`; a outra Sabrina não casa). **Duas validações**
  (TI, 08/12/2026; coluna `validacao` telefone · codigo · ambos; duas abas na tela): **📞 8 dígitos (cotação)** = a de cima · **🪪 código do cliente
  (venda anterior)** = o cliente já comprou com o televendas (O.S. status 2 com operador de `OPERADORES`, desde o dia 1º de dois meses atrás; a
  cotação já virou venda e não aparece no PROCV) e voltou a comprar sem operador → a operadora que **vendeu PRIMEIRO** para ele no período (TI,
  08/12/2026: "já passou por ela"; `cruzar_codigo`, `ref_os/ref_nota/ref_dia/ref_loja`); código usado por mais de 5 telefones (consumidor final) e
  "0"/"1" ficam fora. Nas duas → vale quem vendeu primeiro, marcada "ambos" (`juntar`). O orçamento de outro vendedor que FOI usado = a O.S. já tem
  operador → pula. Venda com operador (qualquer um) → sempre pula; o robô da 348 confere de novo na tela antes de alterar.
  **💬 Validação via sistema Kommo** (TI, 11/12/2026; SQL **`60_validacao_kommo.sql`**: `lead_id`, `lead_dia`, `validacao` = 'kommo'; rodado): o
  cliente entrou no Kommo (Funil Principal, data de criação do cartão; fora as etapas de disparo) e comprou na loja em até **60 dias** (`DIAS_KOMMO`)
  → a operadora **responsável pelo cartão** (`responsible_user_id` → `/users` → `OPERADORES` por `casar_nome`); **duas operadoras** (TI, 11/12/2026): vale a
  que FEZ O ORÇAMENTO (cotação do televendas pelo telefone até o dia da venda), senão a que recebeu o cliente PRIMEIRO (cartão mais antigo)
  (`cruzar_kommo`, `ler_kommo`). Conferência de outro período à mão: entrada `vendas_desde` (dd/mm/aaaa) do workflow; a tela mostra o mês todo
  (`inicioLista`: dia 1º ou 7 dias atrás, o que vier antes). Conferência de 01 a 11/12/2026 (teste): 371 vendas batem, 318 já com operador,
  36 para validar (R$ 43.716,27), 17 proibidas, nenhum caso de duas operadoras.
  **Coluna "Cliente"** (TI, 11/12/2026; SQL **`61_validacao_cliente.sql`**, `validacao_televendas.cliente`): o nome do cliente da nota de venda
  (`razaosocial`/`nome` da API) em todas as abas, depois do dia da venda. Só o admin lê a tabela; o registro público do robô continua só com contagens. Só entra como 'kommo' a venda que as outras duas não acharam; se acharam, a linha ganha o
  `lead_id` (operadora continua a delas). Mesmas regras (já com operador, proibido incluir) e o robô da 348 lança igual. Tela: 3ª aba "💬 Validação
  via sistema Kommo (atendimento → venda concluída na loja)" com "Entrou no Kommo" e **🔗 cartão Nº** (abre o atendimento); nas outras abas o link
  aparece embaixo da referência. Segredo `KOMMO_TOKEN` no validacao-televendas.yml. 1º teste (11/12/2026): 28.722 cartões desde 06/10 (28.701 com
  operadora responsável), 209 vendas batem, 172 já com operador, **30 para validar (R$ 35.548,88)**, 7 proibidas.
  **🟢 Venda ganha no Kommo** (TI, 11/12/2026; `kommo_venda_ganha.py`, chamado no fim do `validacao_televendas.py`; SQL **`62_validacao_kommo_venda.sql`**:
  `kommo_em`, `kommo_lead`, `kommo_erro`, `kommo_situacao`, `kommo_visto_em`): cada venda da Validação com a operadora (lancado/resolvido, as 3 abas;
  proibido nunca) vai UMA vez para o Kommo: cartão = o da validação via Kommo ou, pelo telefone da nota, o do Funil Principal que entrou por
  último até a venda (`/contacts?query=` → leads); etapa **🟢VENDA GANHA** (142) com `closed_at` = dia da venda; data no 1º campo vazio de
  **1ª … 6ª Venda** (813604, 813606, 813608, 813610, 813612, 813614; a data já estar = não repete; as 6 cheias = aviso); **"Venda" (price) = valor da
  ÚLTIMA compra sem centavos** (1200,50 → 1200). Outro funil: não mexe (aviso). **⏳ Cliente sem resposta** (TI: fechar tira o cliente da tela da
  operadora): última mensagem da conversa do cartão é do cliente (os `/events` do cartão NÃO trazem o chat, conferido 11/12/2026: lê `/talks` dos últimos 7 dias → cartão e `/talks/{id}/messages`, `KOMMO_TOKEN_CHATS`; sem conseguir ler = não fecha) → grava data e valor, NÃO fecha, cria **tarefa no
  Kommo** para a operadora responsável e marca "aguardando"; fecha quando responderem ou **2 dias** depois da compra (`PRAZO_DIAS`). Modo pela entrada
  `kommo_venda` do workflow (env `KOMMO_VENDA`): **sim** (padrão desde 12/12/2026, depois do TI conferir o cartão 24906119) · teste (só mostra) · um. Tela: quadro "🟢 Vendas no Kommo" em cima das abas (contagens,
  lista dos ⏳ sem resposta com cliente, operadora, 🔗 cartão e "fecha sozinho em dd/mm", e os avisos) e a linha do Kommo na Situação de cada venda.
  Testes: `python tests/test_kommo_venda_ganha.py`.
  **Toda venda com operadora do televendas → Kommo** (TI, 13/12/2026: cartão 22643526, nota 88595 de 12/12, a loja usou a cotação da Ana Clara e
  o cartão não fechou): `vendas_televendas` (validacao_televendas.py) pega as (loja, O.S.) do período cuja O.S. JÁ tem operadora de `OPERADORES` e
  `kv.processar_televendas` faz o mesmo (VENDA GANHA, data na próxima ª Venda, valor sem centavos, cliente sem resposta não fecha); a venda que está
  na Validação fica com o passo de lá. Controle em `kommo_vendas_tv` (SQL **`63_kommo_vendas_tv.sql`**, só o admin lê). **Regra Kommo 60 dias com
  as DUAS datas** (TI): a criação do cartão OU cada dia em que o cliente voltou a conversar (`voltas_por_cartao`: data de abertura das conversas
  `/talks` dos últimos 70 dias, `listar_conversas`, lida uma vez por rodada e usada também no "sem resposta"); cartão antigo que voltou entra
  (`buscar_cartoes(..., contatos=True)`); vale a entrada mais recente até a venda. Sem ler as conversas, só a data do cartão. 1º teste (13/12/2026,
  vendas de 01 a 12/12): 689 vendas com operadora, 182 já na Validação, 507 conferidas → 196 gravariam (145 VENDA GANHA, 137 na 1ª e 59 na 2ª Venda),
  237 a data já estava, 2 cliente sem resposta (inclusive o 22643526), 4 em outro funil, 67 cliente não achado; a volta do cliente achou mais 21
  vendas sem operador pela regra do Kommo (R$ 29.608,51).
  **⚠️ Operador trocado depois** (TI, 13/12/2026; SQL **`64_validacao_trocado.sql`**: `trocado_cod`, `trocado_nome`, `trocado_em`,
  `trocado_voltou_em`, `trocado_ok_em`, `trocado_ok_por`, RPCs `validacao_trocado` (robô) e `validacao_trocado_ok` (só admin)): em toda rodada o robô confere as vendas que ELE lançou na 348 (`lancado`) contra a O.S. da API (`trocados`); se alguém
  trocou ou tirou o operador (caso que NÃO é para acontecer, ex.: Graziele → Kessya na O.S. 105771 de PARINTINS em 12/12), grava quem está agora
  e a Validação mostra o quadro vermelho "⚠️ Operador trocado depois que o robô lançou" + a linha na Situação. **Sem aviso no celular** (TI: "basta
  aparecer na aba Validação em vermelho"). **Fica até o admin clicar em "✔ OK"** (TI: ele corrige à mão na 348; o robô NÃO desfaz): voltou para a
  operadora certa → "✅ voltou para …" mas continua até o OK; troca NOVA depois do OK aparece de novo. 1º teste: 183 conferidas, 1 trocada.
  **🚫 Proibido incluir** (TI, 08/12/2026; SQL **`53_validacao_proibido.sql`**, coluna `motivo_proibido`, situação `proibido`): NUNCA operador em venda
  que não conta no Varejo do Jonathan (`motivo_proibido`: loja fora das 8 do Varejo, ex. RECAP-PVH 7 · RECAP-VLH 3 · FOX-GM 10 · ATACADO; tipo de
  preço não é 1/11; equipe do Atacado; nenhum item conta no Varejo pelo cadastro de pneus de carro). Aparece no FIM da lista, riscada, fora dos totais;
  `validacao_marcar` não mexe em `proibido` e o `lancar_348.py` só pega as 8 lojas (trava a mais).
  **🤖 Robô da 348** (`lancar_348.py`; LIGADO no job `lancar` do `validacao-televendas.yml`, logo depois de cada validação, TI 08/12/2026 depois de conferir a nota 398473 de PARINTINS → Graziele; só vendas conferidas nas últimas 4 h; entrada `lancar` desliga à mão): 348 → filtro "RPS / Nota · Igual" (`oPrinc_EdtFiltroValor` + `oPrinc_BtnFiltro`
  escondido, clicado por JS; a chave de acesso NÃO serve nesse filtro) → linha da loja certa (`getClick(this,'nota ü loja ü …')`) → "Alterar"
  (rotina348.003.aspx) → lê `cOperadorOrigem_edt` (preenchido = pula) → `cOperadorDestino_edt` = código da operadora (Tab: o Movere confere) →
  "Salvar" (`oFerramentas_b0`) → confere pela API (O.S. `comercial.idoperador`) → `lancado`; venda que falha → fecha a janela e abre outra com login novo (`janela_nova`; 08/12/2026 uma falha travou a janela e as 5 seguintes falharam); falhou → de novo em 15 min → `erro`. TESTE=1 faz tudo
  menos o Salvar (diag parte 47: 27 de 27 prontas para salvar em 08/12/2026). Ligar só depois do TI aprovar, com 1 venda primeiro (SO_UMA=1). A API do Movere
  **NÃO grava operador** (Swagger lido em 08/12/2026, diag parte 41: só lê notas/O.S./cotações; o único POST com `operadorDePreVenda` CRIA orçamento
  novo). O TI quer lançar SOZINHO na 348 (tentar de novo 15 min depois, se falhar de novo mostra "erro" na tela): robô pela TELA do Movere
  (rotina348 em `/foxpneus/rotinas/003/rotina348.aspx`, filtro `EdtFiltroValor` + `BtnFiltro`, botão "DET" por nota, "Alterar"), em preparação;
  `validacao_marcar(loja, os, situacao, erro)` conta as tentativas. ⚠️ Diagnóstico da tela NUNCA imprime o texto da página (a lista da 348 tem nomes
  de clientes; em 08/12 isso saiu num registro e ele foi apagado).
  **Rotina 348 (troca do Op. Pré-Venda depois da venda)**: conferido 07/12/2026 (nota 398459, Kessya): a 348 muda **na hora** o
  `comercial.idoperador` da O.S. na API. **📞 Vendas com operador do televendas sem cartão do Kommo** (TI, 07/12/2026; sem SQL novo):
  `vendas_sem_cartao` pega as O.S. com operador de `televendas_config.OPERADORES` (desde 01/09) que não ligaram a nenhum cartão com medida
  (`cruzar` devolve as ligadas) e separa a origem: `cartao_sem_medida` (telefone/cotação de um cartão do Kommo sem medida; o robô lê agora
  os telefones de TODOS os cartões) · `cotacao_outro_tel` (cotação do televendas, 782403, com telefone de outra pessoa) · `inserido_validacao`
  (cotação da loja ou sem cotação: operador incluído pela 348, ex.: pai/irmão/primo na loja). Contam para a loja que vendeu
  (`LOJA_MOVERE_KOMMO`, código do estabelecimento → nome da loja do Kommo), fora das procuras e da conversão. `mercado_resumo.dados.sem_cartao`
  por período (pelo dia da venda; origens, lojas, operadores); tela: cartão "Fechadas" (+ N sem cartão), coluna "Vendas sem cartão" no Por loja
  (TI: a tabela fica) e quadro "📞 Vendas com operador do televendas que não estão ligadas a nenhum cartão do Kommo"; na lista venda por venda
  viram linhas com `lead_id` 0, caminho = a origem e `regra` "sem_cartao".
  **Conferência profunda** (TI, 07/12/2026; diagnóstico `diag_conferir_mercado.py`, diag-api-varejo parte **37**, só leitura): conferiu contra as notas
  da API. Acertos: nenhuma O.S. repetida; nenhuma venda antes da entrada nem com valor zero; O.S. com operador × notas: set/2026 igual no centavo.
  Corrigido no robô: (1) **valor = a NOTA de venda** (`notas_por_os`, NotasFiscaisEmitidas, ~11 min): O.S. só com nota cancelada/transferência
  sai (461 em 3 meses, +R$ 49 mil a mais que o painel), e 32 O.S. com valor diferente da nota; (2) **nota cancelada que o BI 742591 ainda mostra**
  sai (`tirar_canceladas`, `NF_CANCELADAS`); (3) **mesma venda em 2+ cartões** (59 vendas, 45 do mesmo telefone, +R$ 84 mil) conta uma vez, no cartão
  que entrou por último antes da venda (`uma_venda_por_cartao`); (4) O.S. com operador que bate com um cartão mas foi comprada ANTES do cartão
  (23, R$ 13.661) virou a origem `antes_do_cartao` (antes sumia). Agora O.S. com operador = contadas num cartão + sem cartão (nada sem destino).
  `inteligencia_mercado.py` + seção na tela. Decisões do TI: seletor **90 dias / desde 01/09/2026**; dia 61+ sem orçamento novo **conta se tiver
  o operador do televendas na venda**.
  **Motivos de perda** (TI, 06/12/2026; quem recebeu preço e não fechou): 6 tipos, **um por cliente**, nesta prioridade: 1 Comprou em outro lugar ·
  2 Preço · 3 Sem estoque / não trabalhamos · 4 Sem interesse / adiou · 5 Sumiu (recebeu preço e não falou mais nada) · 6 Outros (com as frases
  mais comuns). Fontes: frases do cliente (categorias), resposta da IA (sem_estoque) e o motivo do Kommo (loss_reason e campo 783662).
- **Cartão recusado pelo Kommo não para mais a seção 12** (TI, 30/12/2026: desde 24/12 às 23h o Kommo respondia 400 ao gravar Produtos/Segmento e o
  robô parava ANTES de gravar os números): `preencher_kommo` divide o lote recusado ao meio até achar o cartão com problema, pula só ele e mostra o nº do
  cartão e o motivo no registro (`motivo_kommo`, números compridos viram ••••); recusa geral (`MAX_RECUSAS_SEGUIDAS`) ou outro erro para só o
  preenchimento e os números são gravados. Detalhes: `kommo_recusados`, `kommo_parou`. Testes: `t_kommo_recusa_so_o_cartao_ruim`, `t_kommo_problema_geral_nao_derruba`.
- **Medida sem barra e em polegadas** (TI, 31/12/2026: "175 70 14 é o mesmo que 175/70R14, 185.65.15 é o mesmo que 185/65R15 e 31 10.5 r15 ou 3110.5r15
  é 31X10.5R15"; muda a regra de 08/12 que não aceitava "185.65.15"): `RX_SOLTA`/`RX_POL_CLI` no `mercado_conversas.py`, só no texto do CLIENTE (espaço,
  ponto, traço, x ou nada entre os números; não vale preço "R$"/"185,65", pedaço de telefone, "15 dias", "15x"). Polegadas saem sempre **31X10.5R15**
  (também 33X12.5R18…), lidas também no nome do produto da cotação, na nota e no campo Produtos (`im.medidas`, `item_da_cotacao`). Cartão com preço ou
  orçamento da IA e sem medida do cliente é relido uma vez (`REGRA_PARTES`). A função **kommo-mensagens** (webhook) tem as mesmas expressões: mudou o
  .py, mudar o index.ts e o TI cola de novo no Supabase. Os 2 testes usam os mesmos exemplos.
- **Leitura segura do banco** (TI, 23/12/2026: erro 500 na rodada das 7h45, com vários robôs juntos, ao ler os ~212 mil `funil_leads` pela posição): `sb_todas` lê pelo id (`id=gt.último`, partes de 1000 com o mesmo tempo do começo ao fim) e `_get_tentando` repete até 3x (15 s, 30 s) em erro 5xx ou queda de conexão. A mensagem "falta rodar o passo 33" só aparece com 400/404 (tabela não existe). Teste: `python tests/test_funil_leitura.py`.
- SQL **`33_funil_televendas.sql`**: `funil_resumo` (jsonb por período mes/30d/90d) e `funil_abertos` (lead_id do Kommo, sem nome nem
  telefone); lê quem tem `ve_funil()`. Testes: `python tests/test_funil_estatistica.py` e `python tests/test_funil_calculo.py`.

## 🩺 Monitor (só o admin) — branch `monitor`

- Página **`/monitor`** (`public/monitor.html`, rewrite no `middleware.js`). Pede o login de admin; o banco
  só responde ao admin (`monitor_resumo()`, SQL `18_monitor.sql`, que também cria `robo_execucoes.detalhes`).
- Botão **"🩺 Monitor"** no topo do FOXNET só no navegador do admin: marcado ao entrar no /monitor
  (`localStorage fox_monitor`). Também é marcado sozinho quando o admin entra no App, Ligações, /admin ou
  Televendas (`FoxTema.admin()`), e a raposa leva a marca para a intranet (`?monitor=1`). À mão:
  `foxnet-intranet.vercel.app/?monitor=1` (`?monitor=0` tira). Sem botão "Entrar" na intranet (decisão mantida).
- Mostra (🟢/🟡/🔴, atualiza a cada 5 min): robôs no GitHub (API pública, últimas rodadas, atraso, erro);
  passo a passo da última rodada da lista (login no Analytics, vendas 742591, Kommo, cotações por dia,
  cruzamento e motivos, novos por loja, divisão, reconferência) a partir de `robo_execucoes.detalhes`;
  clientes por dia (14 dias); lojas (vendedores, férias, sem responsável, divisão desigual, contatos hoje,
  último contato só de pessoas); avisos no celular; descontos; televendas; páginas no ar; segurança
  (tabelas sem RLS, regras para quem não está logado, senhas antigas legíveis) e espaço do banco (500 MB).
- **GitHub sem login = 60 consultas/hora por internet**: o Monitor faz **1 consulta** para todos os robôs (`/actions/runs`,
  100 últimas; robô que não aparecer é consultado sozinho) e, se o GitHub negar (403), usa a última resposta guardada no
  navegador (`localStorage fox_monitor_gh`) com a hora dela. Antes eram 6 consultas a cada 5 min (estourava: 26/11/2026).
- **Mural** (TI, 27/11/2026: a grade deixava buraco branco embaixo dos quadros curtos): os quadros normais ficam em colunas
  (`.mural`, CSS `columns`), um embaixo do outro; os largos (`secao(..., true)`: Horários, Lojas, Conversas com a Fernanda)
  vão depois, na largura toda.
- **Clicar em "🔴 com erro" ou "🟡 atenção"** (os quadros do topo) rola até o item e ele pisca; cada clique vai para o
  próximo (`irPara` no monitor.html; cada item tem a classe `st-vm`/`st-am`/`st-vd`). Pedido do TI, 26/11/2026.
- **Sem os clientes fora da lista** (TI, 14/12/2026; SQL **`66_monitor_sem_fora_da_lista.sql`**, mesmo jeito do SQL 20: troca trechos da função
  que está no banco): "Clientes sem vendedor responsável" e a tabela das lojas (abertos, sem responsável) não contam `fora_controle` (antes 31 no
  aviso e só 3 eram de verdade). O mesmo SQL devolveu ao Matheus (CACOAL, voltou da folga) os 3 clientes de 02/12 que ficaram sem responsável.
- Robôs que gravam detalhes: `ligacoes_lojas.py` (`DETALHES`) e `avisos_ligacoes.py` (`rodar()`).
  Se o SQL 18 não rodou, gravam sem os detalhes (não quebram). Só contagens: nada de cliente.
- Seção **🏆 Resultados Fox Pneus (rotina 553)**: última rodada dos robôs do Varejo e do Atacado (detalhes, erros, bolinhas) e
  se os números chegaram na página (`varejo_lojas` / `atacado_lojas`; amarelo se parados há mais de 2 h em horário de loja).
- Próximas etapas combinadas: backup diário trancado com senha (segredo no GitHub), 3 linhas nos
  Apps Scripts para o monitor ver os e-mails, e anotar erros das telas.

## 🛡️ Segurança (os 8 ataques comuns de sistemas feitos com IA) — conferido em 23/11/2026

- ✅ Rotas expostas (RLS confere o dono), chaves expostas (só a anon no histórico do repositório),
  banco aberto (Monitor: 0 tabelas sem RLS), SQL injection (tudo pelo PostgREST/RPC com parâmetros),
  prompt injection (Fernanda sem IA externa), pacotes (poucos e conhecidos; `npm audit` 0).
- **XSS**: todo texto do banco/Movere entra na tela com `esc()` (Consulta, Televendas, Ligações, /admin,
  Monitor; o App é React). Cabeçalhos de segurança em `vercel.json` (nosniff, SAMEORIGIN, Referrer-Policy,
  Permissions-Policy, CSP `frame-ancestors 'self'; object-src 'none'; base-uri 'self'`). Texto novo na tela: use `esc()`.
- **Limite de tentativas de login** (`FoxLogin.entrar` em `tema-comum.js`, usado nas 6 telas de login):
  5 senhas erradas seguidas no mesmo e-mail travam 5 min (depois 15 e 30); aviso a partir da 3ª.
  O Supabase também limita por internet (deixar o padrão: todos de uma loja saem pela mesma internet).
- Ponto fraco conhecido: senha inicial = e-mail. O Monitor lista quem ainda não trocou (🔴 após 3 dias).
- Pendentes: apagar senhas antigas (`usuarios`, `usuarios_televendas`) e tirar o "👥 Usuários" antigo do
  Televendas; Dependabot; travar versões dos pacotes dos robôs.

## Próximos passos (em ordem)

1. ✅ **Trancar o banco (RLS)** — CONCLUÍDO em 21/11/2026. Passos 06, 07 e 08 rodados no
   Supabase; segredo `SUPABASE_SERVICE_KEY` no GitHub (o robô do televendas voltou a gravar
   `vendas_televendas_clientes`, que antes dava 401). Regras: ver `07_trancar_banco.sql`.
   Painel do televendas: resumo e metas continuam sem login (aguardando decisão do TI).
   **Editar metas / dias úteis** aparece para quem está logado como **admin** em qualquer link
   do painel (mesmo login do App). É o comportamento desejado (decisão do TI, 21/11/2026).
2. **Apagar as senhas legíveis** das tabelas `usuarios` e `usuarios_televendas`.
3. Remontar **liberação, consultas e relatórios** com as ideias do TI (ele vai trazer).
   Ideias já sugeridas: recusar com motivo, histórico de quem liberou, aviso ao vendedor,
   alçada do gerente, relatórios por período/loja/vendedor/concorrente.
4. **Resultados** — Varejo feito (ver "🏆 Resultados Fox Pneus"). Futuro: Atacado e Truck.
5. **Ligações das lojas** no FOXNET — feito (ver seção acima). Depois de um tempo em paralelo,
   o TI decide se desliga as planilhas.
6. Opcional: e-mail da empresa (SMTP) no Supabase para "esqueci minha senha".

## 💡 Ideias guardadas (só fazer quando o TI pedir)

- **"Relatório teste gil"** (TI, 13/12/2026: "guarda esse modelo… quando eu pedir a gente vê se faz sentido"): modelo do painel de LEADS do
  Kommo (print do TI, tema escuro azul-marinho). Em cima: gráfico de linha com 2 séries (leads entrando, em azul, e vendas ganhas, em verde) com
  abas **Dia · Semana · Último mês** e uma bolinha em cada ponto. Embaixo, 3 colunas: à esquerda os **estágios do funil** (% grande, nome
  com bolinha colorida, "N leads, R$ valor"; "Mostrar tudo" no fim); no meio um **anel** com o total de leads grande e o valor total em
  cima, colorido pela parte de cada estágio; à direita os **leads por usuário** (% grande, nome, "N leads, R$ valor"). Os números do print
  NÃO ficam aqui (repositório público). Quando o TI pedir, ver onde encaixa (Funil do televendas, Validação, Dashboard das Ligações…).

## Pendências de informação do TI

- Significado das cores amarelo/vermelho nas cidades; gerente de cada loja; CNPJ,
  endereço e telefone da loja de Guajará-Mirim; frases do dia além das 64.
