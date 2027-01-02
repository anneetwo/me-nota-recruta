# 💗 Me Nota, Recruta!

Portal de oportunidades gratuitas, sem assinatura, cobrança ou login obrigatório, e modelos de currículo gratuitos. Identidade visual rosa e azul com o mascote original do portal.

**Aplicativo:** https://me-nota-recruta.streamlit.app

## Situação desta versão

- 60 oportunidades editoriais reconferidas nas páginas das empresas em 01/01/2027 (validade até 08/01/2027). São links públicos, sem bloqueio e sem copiar descrições. O portal esconde automaticamente as vagas quando vence o prazo informado ou após sete dias sem reconferência.
- Filtros independentes, busca sem distinção de acentos, paginação, inclusão e exclusividade PcD diferenciadas.
- Todas as vagas exibidas são gratuitas; a oferta premium de R$ 5 foi retirada. Login opcional por código enviado ao e-mail, ainda em preparação. Cada vaga oferece um modelo de currículo editável por cargo e senioridade.
- Supabase, autenticação, RLS e sincronização disponíveis no código; ainda precisam ser configurados e validados de ponta a ponta. O código legado do checkout de vagas não é usado pelo portal.

## Executar localmente

```bash
python -m venv .venv
# Ativar o ambiente conforme o sistema operacional
pip install -r requirements.txt
streamlit run app.py
python -m unittest discover -s tests -v
python tests/check_streamlit.py
```

## Configuração para produção

### 1. Supabase (projeto novo e dedicado)

1. Criar um projeto próprio, no plano gratuito se disponível.
2. No SQL Editor, executar `supabase/migrations/001_portal.sql` e, em seguida, `supabase/migrations/002_colunas_catalogo.sql`. Verificar as quatro tabelas, as políticas de Row Level Security (RLS) e os privilégios.
3. Habilitar autenticação por e-mail. Usar o modelo de e-mail Magic Link com código `{{ .Token }}` e configurar e-mail SMTP próprio para usuários externos. O provedor de e-mail padrão tem restrições; testar entrega, limites e recuperação de acesso. Definir Site URL do app.
4. Criar política de privacidade e termos com identidade/contacto reais da responsável, finalidade de e-mail, tratamento e retenção de dados, destinatários, direitos e procedimento de suporte/remoção. O portal não coleta CPF, currículo ou cartão.
5. Em Streamlit Community Cloud > App settings > Secrets, copiar e preencher a estrutura de `.streamlit/secrets.example.toml`. **Somente** URL e chave publicável para o app. Nunca colocar uma service role, senha, token da Kiwify ou credenciais no GitHub público. Isso habilita o login após preencher também PRIVACY_URL e SUPPORT_EMAIL.

### 2. Vagas

A seleção inicial fica em `data/vagas_publicas.csv`, apenas metadados e links originais, e não constitui parceria com as empresas. Conferir data, prazo, autorização aplicável e link antes de renovar. Quando o prazo não é informado, o registro expira após sete dias de verificação. Os links públicos não podem ser considerados exclusivos.

Para automatizar com autorização da empresa ou licença do fornecedor, registrar cada fonte Greenhouse no SQL Editor. O setor é a categoria aprovada para a fonte; revisar se o catálogo é multiprofissional. Exemplo **ilustrativo**, não executar até substituir campos e obter a autorização:

```sql
insert into public.job_sources (id,company,board_token,sector,authorization_reference,enabled,premium_allowed)
values ('identificador', 'Empresa autorizadora', 'token-real-do-board',
        'Tecnologia', 'Referência documental da autorização', false, false);
```

Habilitar a fonte somente após a revisão do direito de redistribuição. Manter `premium_allowed=false` para todas as fontes deste portal gratuito. Registros legados marcados como restritos não são exibidos; não converter sua autorização automaticamente. Uma API pública não é automaticamente uma licença comercial. Nunca importar vagas do LinkedIn via scraping.

A rotina `scripts/sync_jobs.py` recupera a lista completa oficial, filtra posições explicitamente no Brasil, transmite metadados e links ao Supabase e encerra vagas ausentes **somente** após um snapshot completo. Se ocorrer uma falha, mantém os dados anteriores até sua expiração; não afirma que uma vaga foi encerrada pela empresa. Não registra descrições, credenciais ou informações de candidatos.

Agendar a rotina via GitHub Actions (`.github/workflows/sync-jobs.yml`, 07:23 de Brasília diariamente; agendamentos podem sofrer atrasos). Inserir SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY em **Actions secrets**, nunca no código. Executar manualmente antes de confiar no agendamento. Se a criação de workflow pelo GitHub estiver bloqueada, o arquivo de modelo `scripts/sync-jobs.workflow.yml` pode ser copiado manualmente para `.github/workflows/sync-jobs.yml`.

#### Fonte opcional Jooble (meta de 1.000 vagas públicas)

Solicitar uma chave brasileira em https://br.jooble.org/api/about, informando o portal. Revisar os termos vigentes de publicação. No Secrets do Streamlit, preencher JOOBLE_API_KEY e definir JOOBLE_ENABLED=true. Não enviar a chave ao GitHub nem a mensagens. A fonte é desativada por padrão.

A API será consultada para educação, financeiro, tecnologia, administrativo e terceiro setor. A busca procura completar 1.000 anúncios no total, sem fabricar registros quando a API retorna menos. Os resultados têm links do Jooble, são gratuitos e deduplicados por ID e, quando há empresa identificada, cargo/empresa/localidade. A classificação do setor é automática e pode exigir revisão editorial; informações não comprovadas ficam como não informadas. São até 40 consultas por ciclo, com cache de 24 horas no processo Streamlit, abaixo das 100 consultas/dia da modalidade gratuita quando não há reinícios. Reinícios podem consumir a cota; a API recusa novas requisições após o limite. Em falhas, a seleção manual permanece disponível. A integração precisa ser testada com a chave real.

Documentação: https://help.jooble.org/en/support/solutions/articles/60001448238-rest-api-documentation

#### Himalayas (busca remota automática)

Fonte pública oficial que autoriza a publicação no próprio portal, com atribuição e link de candidatura inalterado: https://himalayas.app/api e https://himalayas.app/terms (cláusula 113). A busca é ativada por padrão, sem chave, no servidor Streamlit. Uma chave gratuita opcional em HIMALAYAS_API_KEY aumenta a cota. Em caso de limitação ou indisponibilidade, o portal exibe somente os anúncios realmente recuperados, sem repetições ou vagas fictícias.

O catálogo completa a seleção nacional até a meta de cinco mil vagas com anúncios remotos elegíveis a candidatos no Brasil; vagas internacionais podem exigir outros idiomas e horários. Conserva as categorias atuais, com classificação automática sujeita a revisão. A atualização é incremental em segundo plano, no máximo uma requisição por segundo, e usa cache compartilhado no processo (12h). Vagas expiradas são removidas. Os dados não são exportados nem gravados no GitHub, não são encaminhados a outros agregadores, e cada link de candidatura leva ao Himalayas como exige a licença. As vagas seguem gratuitas sem exigir login.

### 3. Modelos de currículo

Os modelos editáveis em Word são gratuitos, com recomendações por cargo, setor e senioridade e campos em branco para preencher com informações reais. Nenhum checkout de vagas é oferecido ou habilitado. As estruturas legadas de pagamentos e webhooks foram deixadas inativas no aplicativo; não as implantar para o catálogo gratuito.

### Links oficiais

- Streamlit Secrets: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management
- Supabase Auth: https://supabase.com/docs/guides/auth
- Supabase RLS: https://supabase.com/docs/guides/database/postgres/row-level-security
- Greenhouse Job Board: https://docs.greenhouse.io/job-board.html
- Kiwify webhooks: https://docs.kiwify.com.br/api-reference/webhooks/receiving
- Kiwify consulta da venda: https://docs.kiwify.com.br/api-reference/sales/single
- Lei do trabalho temporário (art. 18): https://www.planalto.gov.br/ccivil_03/leis/l6019compilado.htm

## Limites conhecidos

O login, as RLS e as automações não estão confirmados em ambiente real até as contas serem conectadas e configuradas. O checkout de vagas foi removido; os currículos são gratuitos. As 60 vagas editoriais são uma seleção inicial, concentrada em São Paulo; não são garantia de que a vaga continuará aberta. Sessão de login fica no navegador enquanto a sessão Streamlit estiver ativa; uma reconexão pode exigir novo código.


#### Senioridade e vagas também divulgadas no LinkedIn

A seleção inicial mostra oportunidades Júnior, Pleno e Sênior. A busca do Himalayas combina os filtros oficiais Entry-level, Mid-level e Senior e intercala consultas temáticas para diversificar os anúncios; as senioridades informadas pela fonte são preservadas (inclusive múltiplas). Estágios, trainees, aprendizes e vagas que não indiquem um dos níveis prioritários não entram nessa importação. A seleção nacional anterior permanece disponível em Todos, com os níveis não comprovados sinalizados como Não informado. O catálogo distingue a contagem total da seleção por filtros.

O filtro “Somente vagas também divulgadas no LinkedIn” exibe anúncios individuais identificados nas páginas de carreira das empresas e com divulgação correspondente no LinkedIn, sem reproduzir os textos ou coletar dados do LinkedIn. A fonte dos dados e o link de candidatura são sempre a página original da empresa. Em 27/12/2026, foram identificadas 16 vagas: nove novas em data/vagas_linkedin.csv e sete anteriormente cadastradas, sinalizadas pela coluna tambem_linkedin. A seleção é editorial e expira após sete dias sem nova verificação. Uma importação automatizada do LinkedIn exigiria autorização apropriada; não existe integração com o LinkedIn.

#### Vagas em bancos

O filtro Bancos seleciona empregadores bancários identificados sem retirar seus cargos das áreas originais (Financeiro, Tecnologia, Marketing, Administrativo e Comercial). A seleção editorial em data/vagas_bancos.csv contém links de candidaturas nos sites de carreira das próprias instituições, consultados em 27/12/2026. Vagas individuais têm validade editorial de sete dias e devem ser rechecadas; a disponibilidade pode mudar antes disso, e detalhes não confirmados ficam como Não informado. As páginas oficiais adicionais são atalhos externos, não contam como vagas.


#### Catálogo ampliado para 5.000 vagas

A meta é 5.000 vagas únicas, com 26 opções de setor (Bancos também funciona como filtro transversal).
O painel mostra contagens reais por setor, nunca quotas fictícias. Dados e IA é uma subárea que também pode ser vista ao filtrar Tecnologia.
A fonte Himalayas consulta os três níveis em conjunto e intercala pesquisas temáticas; até 360 requisições por atualização, respeitando o limite e Retry-After. Se houver cota diária ou insuficiência, o total pode ficar abaixo da meta. A chave gratuita opcional é recomendada para sincronizações de maior volume.
A segunda fonte, Jobicy (https://jobicy.com/jobs-rss-feed), permite divulgar anúncios no próprio site gratuitamente, preservando o link e atribuição. A integração consulta apenas o acesso público para Brasil, LATAM e Anywhere, filtra níveis de entrada/júnior/pleno/sênior e percorre cursores oficiais com cache de 12h. Não usa créditos, chave comercial nem republica descrições. Anúncios saem ao expirar ou ao não retornarem no próximo ciclo. As fontes são deduplicadas e o total é limitado a 5.000; vagas nacionais e bancárias têm prioridade na composição da base.

### Atualização de 01/01/2027 — objetivo de 10.000 e saúde do portal

- A meta vigente é de 10.000 vagas únicas (substitui as metas antigas mencionadas acima); a disponibilidade depende das fontes.
- O painel mostra todos os setores, inclusive quando não há anúncios, e a quantidade vigente no banco. Bancos é um filtro transversal, não uma segunda contagem.
- A leitura pública utiliza a chave **publishable** (permissões limitadas pelas políticas RLS); nunca incluir chaves secretas ou service role nos arquivos. Quando o banco responde, ele é autoritativo para a seleção editorial; CSVs são contingência somente quando a leitura falha. Novos anúncios editoriais devem entrar no banco.
- Jooble: basta preencher `JOOBLE_API_KEY` em Streamlit Secrets (`JOOBLE_ENABLED = false` desliga). São até 90 consultas de 50 registros por dia, dentro das 100 diárias da modalidade gratuita (limite teórico de 4.500 resultados antes de filtros/deduplicação), em 25 áreas; não é garantia de volume. A busca roda em segundo plano, com cache de 24h por processo; reiniciar o app consome a cota de novo. Não inserir a credencial no GitHub. Substitui os valores citados na seção do Jooble acima.
- A terceira API remota, [Remotive](https://remotive.com/remote-jobs/api), é gratuita, não exige chave e tem atraso de 24 horas. Mantém atribuição e link original, sem coletar e-mail para mostrar vagas, exportar anúncios ou gravar descrições; atualiza em memória a cada 12h. A elegibilidade geográfica é conservadora, mas os requisitos finais devem ser conferidos na fonte.
- O botão de busca no LinkedIn abre a pesquisa oficial com os filtros escolhidos. Não constitui integração ou importação de anúncios do LinkedIn.
- `.github/workflows/quality.yml` executa testes e uma auditoria independente, somente leitura, programada para 07h23 em Brasília (10h23 UTC). A auditoria distingue vagas persistidas do catálogo em memória, verifica IDs, links, expiração e resposta HTTP. HTTP 200 não prova funcionalidade da interface; os testes públicos de navegação permanecem necessários.
- A rotina de **ingestão** `sync-jobs.yml` continua separada e exige as credenciais administrativas em GitHub Actions Secrets e fontes Greenhouse explicitamente autorizadas. Falhas não devem ser tratadas como atualização bem-sucedida. Nenhuma autorização de fonte é presumida.
- **Conferência automática das vagas editoriais:** `scripts/recheck_jobs.py` roda todo dia no mesmo workflow. Consulta a página ou API pública da empresa (Gupy, Greenhouse, Lever e Ashby), renova as abertas e desativa as encerradas. Sem resposta conclusiva, não altera a vaga, que expira em sete dias; Bradesco (csod) ainda exige conferência manual. Para testar sem alterar o banco, executar o workflow com `dry_run`.
