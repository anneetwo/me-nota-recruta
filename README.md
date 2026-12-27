# 💗 Me Nota, Recruta!

Portal de oportunidades com acesso livre à seleção pública, curadoria premium preparada para R$ 5 (pagamento único) e mentoria de R$ 45. Identidade visual rosa e azul com o mascote original do portal.

**Aplicativo:** https://me-nota-recruta.streamlit.app

## Situação desta versão

- 27 oportunidades reais (14 de terceiro setor) encontradas em páginas de carreira em 27/12/2026. São links públicos, sem bloqueio e sem copiar descrições. O portal esconde automaticamente as vagas quando vence o prazo informado ou após sete dias sem reconferência.
- Filtros independentes, busca sem distinção de acentos, paginação, inclusão e exclusividade PcD diferenciadas.
- Prévia do acesso premium de R$ 5 e login por código enviado ao e-mail. **Nenhum pagamento ou coleta de e-mail será iniciado sem configuração das contas, política e contato.**
- Supabase, autenticação, RLS, webhook verificado e sincronização disponíveis no código; ainda precisam ser configurados e validados de ponta a ponta.

## Executar localmente

```bash
python -m venv .venv
# Ativar o ambiente conforme o sistema operacional
pip install -r requirements.txt
streamlit run app.py
python -m unittest discover -s tests -v
```

## Configuração para produção

### 1. Supabase (projeto novo e dedicado)

1. Criar um projeto próprio, no plano gratuito se disponível.
2. No SQL Editor, executar `supabase/migrations/001_portal.sql`. Verificar as quatro tabelas, as políticas de Row Level Security (RLS) e os privilégios.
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

Habilitar a fonte somente após a revisão do direito de redistribuição. `premium_allowed=true` só se a autorização cobrir expressamente acesso pago e a oferta for juridicamente validada. Uma API pública não é automaticamente uma licença comercial. Nunca importar vagas do LinkedIn via scraping.

A rotina `scripts/sync_jobs.py` recupera a lista completa oficial, filtra posições explicitamente no Brasil, transmite metadados e links ao Supabase e encerra vagas ausentes **somente** após um snapshot completo. Se ocorrer uma falha, mantém os dados anteriores até sua expiração; não afirma que uma vaga foi encerrada pela empresa. Não registra descrições, credenciais ou informações de candidatos.

Agendar a rotina via GitHub Actions (`.github/workflows/sync-jobs.yml`, 07:23 de Brasília diariamente; agendamentos podem sofrer atrasos). Inserir SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY em **Actions secrets**, nunca no código. Executar manualmente antes de confiar no agendamento. Se a criação de workflow pelo GitHub estiver bloqueada, o arquivo de modelo `scripts/sync-jobs.workflow.yml` pode ser copiado manualmente para `.github/workflows/sync-jobs.yml`.

#### Fonte opcional Jooble (meta de 1.000 vagas públicas)

Solicitar uma chave brasileira em https://br.jooble.org/api/about, informando o portal. Revisar os termos vigentes de publicação. No Secrets do Streamlit, preencher JOOBLE_API_KEY e definir JOOBLE_ENABLED=true. Não enviar a chave ao GitHub nem a mensagens. A fonte é desativada por padrão.

A API será consultada para educação, financeiro, tecnologia, administrativo e terceiro setor. A busca procura completar 1.000 anúncios no total, sem fabricar registros quando a API retorna menos. Os resultados têm links do Jooble, são gratuitos e deduplicados por ID e, quando há empresa identificada, cargo/empresa/localidade. A classificação do setor é automática e pode exigir revisão editorial; informações não comprovadas ficam como não informadas. São até 40 consultas por ciclo, com cache de 24 horas no processo Streamlit, abaixo das 100 consultas/dia da modalidade gratuita quando não há reinícios. Reinícios podem consumir a cota; a API recusa novas requisições após o limite. Em falhas, a seleção manual permanece disponível. A integração precisa ser testada com a chave real.

Documentação: https://help.jooble.org/en/support/solutions/articles/60001448238-rest-api-documentation

### 3. Pagamentos Kiwify (mantidos desativados até validação)

1. Validar com orientação jurídica local a cobrança por curadoria de vagas (não por candidatura), inclusive autorização das fontes e termos de uso. Manter anúncios públicos gratuitos. Uma alternativa é vender materiais de carreira, alertas e mentoria em vez de cobrar para se candidatar.
2. Criar produto separado na Kiwify com preço de R$ 5,00 **uma vez**, política da oferta, suporte e checkout. Não prometer contratação, vaga exclusiva ou prazo ilimitado sem condições explícitas. O produto não é a mentoria de R$ 45.
3. Criar API Key restrita ao escopo de consulta `sales`. Guardar account_id, client_id e client_secret **somente** nas Secrets da Edge Function do Supabase.
4. Implantar `supabase/functions/kiwify-webhook/index.ts` (sem JWT, pois valida HMAC da Kiwify). Definir variables de ambiente da função: KIWIFY_CLIENT_ID, KIWIFY_CLIENT_SECRET, KIWIFY_ACCOUNT_ID, KIWIFY_PRODUCT_ID, KIWIFY_WEBHOOK_TOKEN (longo, aleatório), e PAYMENTS_ENABLED=false. SUPABASE_URL e SUPABASE_SERVICE_ROLE_KEY são fornecidas no ambiente Supabase. Não copiar chaves no chat/GitHub.
5. Criar webhook da Kiwify apontando à URL da função implantada, com mesmo token e eventos compra aprovada, reembolso e chargeback.
6. Validar a assinatura do webhook, as respostas, a consulta autenticada do pedido, o preço de 500 centavos e a moeda BRL, o produto e o e-mail. A entrega de webhook de teste tem ID fictício: nunca libera acesso. Testar com dados fictícios e, **somente após autorização**, com venda real controlada (Kiwify não tem sandbox). Validar tentativa sem login, confirmação de e-mail, compra pendente, correta, repetida, produto errado, preço errado, reembolso e chargeback. Validar RLS consultando diretamente as tabelas com chave anônima e com usuário não pagante; o acesso aos links premium deve ser negado. Testar o ciclo em ambiente separado antes de aceitar público.
7. A função revisa o estado atual da venda na API Kiwify; grava somente e-mail, ID e estado da ordem. Reembolso/chargeback tornam a ordem revogada permanentemente. Uma nova compra válida pode liberar acesso. O RLS permite ler links premium somente quando o e-mail da conta autenticada e confirmado possui pedido pago não revogado. A aplicação nunca decide que uma compra está aprovada só porque o cliente clicou.
8. Após confirmação do funcionamento, definir PAYMENTS_ENABLED=true na função e no Streamlit, preencher KIWIFY_CHECKOUT_URL do produto, TERMS_URL, PRIVACY_URL e SUPPORT_EMAIL. Não habilitar checkout se não houver vagas premium autorizadas; realizar monitoramento e verificar os logs de falhas e reenvios. O usuário deve usar o mesmo e-mail no checkout e na conta.

### Links oficiais

- Streamlit Secrets: https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management
- Supabase Auth: https://supabase.com/docs/guides/auth
- Supabase RLS: https://supabase.com/docs/guides/database/postgres/row-level-security
- Greenhouse Job Board: https://docs.greenhouse.io/job-board.html
- Kiwify webhooks: https://docs.kiwify.com.br/api-reference/webhooks/receiving
- Kiwify consulta da venda: https://docs.kiwify.com.br/api-reference/sales/single
- Lei do trabalho temporário (art. 18): https://www.planalto.gov.br/ccivil_03/leis/l6019compilado.htm

## Limites conhecidos

O login, as Edge Functions, as RLS e as automações não estão confirmados em ambiente real até as contas serem conectadas e configuradas. O checkout nunca é exibido em modo de demonstração. As 27 vagas públicas são uma seleção inicial, concentrada em São Paulo; não são garantia de que a vaga continuará aberta. Sessão de login fica no navegador enquanto a sessão Streamlit estiver ativa; uma reconexão pode exigir novo código.
