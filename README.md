# V.E.R.A IA — Freelancer

Central privada de trabalho freelancer do administrador, substituindo a interface de trading. O painel Streamlit organiza o fluxo e encaminha para a central online existente, sem criar uma segunda base de pedidos.

## Acesso

- Aplicativo: https://ai-trader-pro-ak7hgpgewsmcucmxawqdrj.streamlit.app/
- Central privada de pedidos, produção e finanças: https://ai-freelancer-pro.effervescentcoach16.chatgpt.site
- Use o e-mail de administrador já confirmado e a senha anterior. A autenticação usa os Secrets existentes `SUPABASE_URL`, `SUPABASE_ANON_KEY` e `ADMIN_EMAIL`. Não coloque valores, tokens ou senhas no GitHub. A versão freelancer não acessa a service-role key, tabelas de clientes de trading, preços de mercado ou corretoras. Não há cadastro público.

## Fluxo real

1. Consulte os resultados da tarefa de oportunidades no ChatGPT. Ela continua programada diariamente às 8h (Brasília). Prioriza 99Freelas, considera Fiverr, Upwork e SideShift conforme disponibilidade e regras. Não há busca automatizada direta ou scraping de marketplaces. No Fiverr, ofertas de serviço não são vagas; no SideShift, campanhas dependem de compatibilidade com as exigências do usuário.
2. Avalie o trabalho e prepare o briefing no VERA IA. Envie a proposta pessoalmente pela plataforma, após revisão; não compre créditos nem aceite contrato sem verificar condições.
3. Para um serviço autorizado, registre o pedido na fila já existente do AI FREELANCER PRO. A tarefa de produção verifica pedidos pendentes a cada duas horas (8h, 10h, 12h, 14h, 16h, 18h e 20h, horário de Brasília), prepara material original e salva como rascunho. O processamento acontece pelo ChatGPT, não pelo servidor Streamlit. Depende de acesso ao Site, disponibilidade e limites do plano, de o pedido estar pendente e de atender às regras do serviço.
4. Revise, personalize e envie o resultado pelo canal oficial do cliente. Registre pagamentos confirmados na central de finanças. Não há envio de mensagens, candidaturas, contratos, vendas ou pagamentos automáticos.

Os formulários do painel criam briefings e instruções copiáveis, não simulam chamadas a um modelo e não sincronizam automaticamente a fila. A central existente é a fonte de dados durável. Não há API de marketplace nem nova chave de IA paga no aplicativo. Trabalhos assistidos por IA exigem autorização do cliente e respeito às regras aplicáveis.

## Proteção e backup

A branch [backup-vera-trading-2026-12-19](https://github.com/elielson014-ship-it/ai-trader-pro/tree/backup-vera-trading-2026-12-19) contém o projeto integral anterior, inclusive o app original, testes, configuração de dependências e documentação. Não foram feitas alterações aos bancos de dados, contas nem secrets. A branch é um backup do código, não uma exportação do Supabase ou dos Secrets. Os módulos de trading remanescentes em main são legado não importado pelo novo app; o backup é a referência para executar ou testar a versão antiga.

## Teste

`python -m py_compile app.py`

`python -m unittest -v test_freelancer_workflow.py`

Os testes locais verificam a montagem de briefings, triagem e instruções, inclusive rejeição de pedidos sem autorização. Não usam contas reais. A autenticação e o processamento de pedidos reais exigem disponibilidade dos serviços hospedados.

## Fontes de uso responsável

- https://help.fiverr.com/hc/pt/articles/37333301560593-Usando-IA-no-Fiverr-diretrizes-para-freelancers-e-clientes
- https://support.upwork.com/hc/en-us/articles/43342677368467-Use-bots-and-other-automation-properly
- https://sideshift.app/creators
