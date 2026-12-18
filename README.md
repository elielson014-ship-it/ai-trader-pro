# V.E.R.A IA · Versão 4.3

Painel educacional de análise técnica com login privado, aprovação administrativa, monitor multiativo e arquivos CSV. Não é um modelo preditivo treinado nem executa operações.

## Publicação
O aplicativo mantém as configurações existentes do Supabase: SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY, ADMIN_EMAIL. Não publique essas chaves nem a senha no GitHub. O administrador precisa ter uma conta com e-mail confirmado. A sessão é validada no servidor e o status dos demais usuários é consultado no banco.

- **Kraken:** consulta REST pública de pares de criptomoedas listados, sem necessidade de chave, inicialmente só para o administrador.
- **Twelve Data:** adicione `TWELVE_DATA_API_KEY = "sua-chave"` em Streamlit → Settings → Secrets. A chave deve ficar privada. Forex, cripto, ações dos EUA, ouro XAU/USD, WTI/USD e Brent XBR/USD estão no catálogo; acesso e atualidade dependem do plano e do mercado. Ouro/petróleo geralmente exigem plano com commodities. O plano Basic tem limite de 800 créditos/dia, sujeito às condições atuais do fornecedor.
- O monitor aceita até 20 símbolos selecionados por categoria (Kraken limitado aos pares disponíveis no catálogo). Consultas são armazenadas temporariamente na memória (5 minutos e 1 minuto respectivamente), para evitar desperdício de requisições. Atualização automática funciona somente durante a sessão aberta; não é um processo 24h. Alterar ativos/temporalidades pode consumir créditos adicionais.
- Para liberar cotações a terceiros, obtenha direitos específicos de exibição e redistribuição da fonte, inclusive para os resultados derivados. Somente então um administrador poderá definir a respectiva configuração privada `TWELVE_DATA_EXTERNAL_LICENSE = true` ou `KRAKEN_EXTERNAL_LICENSE = true`. Por padrão, usuários aprovados podem usar o simulador e analisar os próprios CSVs, sem visualizar cotações de terceiros.
- A cotação das fontes externas pode divergir da Bullex. Dados antigos são marcados como tal, não são confirmação de abertura/fechamento de mercado. O serviço não inclui OTC da corretora.

## Catálogo Forex
O monitor lê a lista de pares físicos diretamente de `/forex_pairs` da Twelve Data, com cache de uma hora. É possível pesquisar símbolos no seletor de ativos e visualizar o catálogo completo. Se a referência não puder ser carregada, uma lista de reserva maior é exibida com aviso. A listagem não confirma acesso às cotações de cada par, que depende do plano, da sessão e da disponibilidade de dados. O limite de seleção é de 20 pares; consultas são escalonadas por cota, e pares OTC específicos da Bullex não são cobertos.

## Análise
EMA 9/21, RSI 14, MACD, Bollinger. A soma de 4 comparações indica viés de alta, baixa ou aguardar, não uma previsão probabilística. O monitor exclui candles ainda em formação. A verificação histórica CSV é apenas descritiva, não uma validação independente. CSV deve conter 35 velas fechadas válidas com colunas open, high, low, close; datas opcionais, interpretadas como UTC sem fuso especificado.

## Rodar localmente
`pip install -r requirements.txt` e `streamlit run app.py`.
Preparar Supabase com supabase_setup.sql e permissões necessárias. Nunca compartilhar a service-role key.

Fontes: https://twelvedata.com/pricing ; https://support.twelvedata.com/en/articles/18932660-how-you-can-use-the-data ; https://support.kraken.com/articles/360000919986-public-endpoint-examples-you-can-try-them-directly-in-a-web-browser-

Projeto independente, sem afiliação às fontes de dados ou corretoras.

## Terminal de demonstração v3.0

- Para qualquer usuário aprovado: simulação com 10.000 pontos fictícios e escolha manual CALL/PUT para a próxima vela. Cenário sintético (índice normalizado sem relação com o preço real) ou arquivo CSV do próprio usuário, com pelo menos 51 velas positivas e válidas. O gráfico revela apenas as velas já avançadas. M1/M5/M15 são selecionáveis; no CSV o usuário deve fornecer a temporalidade correspondente. Sem chave, conexão com corretora, depósito, saque ou execução de ordens.
- O resultado fictício é calculado pela abertura e fechamento da próxima vela revelada, com ganho ilustrativo de 80% do valor, perda total desse valor se errar e devolução em empate. Não representa condições comerciais de corretoras.
- A sessão mede separadamente as escolhas e a concordância da regra técnica com a direção da próxima vela, antes de revelá-la; empates e AGUARDAR não contam na taxa direcional. Cenários sintéticos não validam a regra com preços reais.
- Monitor: ordenação dos ativos selecionados por concordância absoluta dos indicadores, alerta informativo visual e som opcional para novas leituras. Registra leitura quando a vela alvo ainda não fechou e verifica a vela fechada exata nas consultas posteriores. A taxa de concordância não representa retorno ou desempenho de operações, e não usa velas de substituição quando faltam dados.
- Histórico e saldo ficam na sessão individual da aplicação, não no banco. Exporte em CSV antes de sair ou recarregar. Não há monitor 24h ou varredura simultânea de todo o catálogo. Não requer novas configurações ou dependências.

## Testes

`python -m unittest discover -v` verifica os adaptadores, catálogo, indicadores, saldo fictício, revelação da vela, validação temporal e alerta.

## Modo lado a lado v3.1
No Monitor de mercado, ative **Modo lado a lado** para reduzir o cabeçalho, o gráfico e os indicadores; os ativos selecionados passam a aparecer em cartões e as configurações/histórico podem ficar recolhidos. Feche a barra lateral pelo controle próprio do Streamlit. No Windows, abra o app e outra página em janelas separadas do navegador; use Win+← na janela do app e Win+→ na outra. O aplicativo não controla janelas do sistema, não se sobrepõe automaticamente a outras páginas e não incorpora ou acessa contas externas. Monitor, atualização automática, limites e restrições de dados permanecem iguais.

## Seleção multiativo v3.2
O seletor permite até 20 ativos por categoria e apresenta a contagem. Na Twelve Data, o aplicativo limita novas consultas (incluindo catálogo) a 6 por janela móvel de 60 segundos e 720 por janela móvel de 24 horas, compartilhadas entre sessões do mesmo processo. O cache de cotações permanece em 5 minutos e armazena somente velas já fechadas no momento da consulta, para evitar tratar uma vela parcial antiga como fechada. Quando não há uma vaga, ativos novos aparecem como NA FILA e ativos já consultados exibem a última informação com aviso. Com atualização automática, o rodízio tenta completar a lista conforme vagas disponíveis; sem ela, é necessário atualizar manualmente. O limite é local, não mede o consumo real da conta; pode reiniciar com a instância do app e a fonte pode recusar antes, inclusive por uso externo. HTTP 429/erro de cota coloca as novas consultas em pausa temporária. Não há promessa de atualização simultânea, nem mudança de licenças de dados.

## Alertas direcionais v3.3
O monitor destaca COMPRA (CALL) como leitura técnica de alta, VENDA (PUT) como leitura técnica de baixa e AGUARDAR, com cores e registro em horário de Brasília. Não são ordens ou recomendações de entrada. O indicador só aparece enquanto a vela seguinte à última fechada ainda está em formação no relógio teórico da fonte, com confluência de pelo menos 3 ou -3 e sem fila de atualização. Dados desatualizados, indisponíveis ou em espera suprimem o alerta. A atualização visual a cada 15 segundos (inclusive no modo manual, sem novas consultas de mercado se não solicitado) ajuda a retirar alertas vencidos. Sons opcionais diferentes e uma notificação por vela/ativo/fonte/período. O fim teórico da vela alvo não equivale à hora de entrada nem vencimento de uma operação. No simulador, as expressões COMPRA AGORA e VENDA AGORA são usadas exclusivamente como rótulos fictícios da regra no exercício, sem operações reais.

## Identificação da vela-alvo v3.4
Os alertas direcionais exibem abertura e fechamento teóricos da vela-alvo, data/hora de registro em Brasília e diferença em segundos entre a abertura e o registro pelo relógio do app. Esses horários identificam a vela avaliada, não um instante recomendado de compra ou venda. O gráfico destaca o intervalo da vela-alvo sem desenhar uma vela não fechada; alertas que expiraram durante a varredura são retirados antes de exibir. O simulador indica o número da próxima vela ainda oculta. As consultas e o intervalo visual de 15 segundos permanecem sujeitos aos limites da fonte e não garantem sincronia com outras plataformas.

## Revisão v3.5
Foram adicionados testes de interface Streamlit com autenticação e fontes simuladas (sem dados de contas externas). Eles percorrem login inválido/cadastro, sessões aprovadas/pendentes/bloqueadas, permissões de dados, aprovação/bloqueio administrativo, monitor, gráfico e área-alvo, modo compacto, 20 ativos e fila, dados antigos, simulador e CSVs válidos/inválidos. Respostas malformadas de provedores passaram a gerar mensagens de indisponibilidade. Históricos com horários inválidos ou nomes de coluna duplicados são rejeitados; o cálculo histórico com horários exclui lacunas entre velas da temporalidade escolhida. Importações limitadas a 5 MB; no simulador, até as 5.000 velas válidas mais recentes. Controles atualizados para a API de largura do Streamlit. Framework fixado na versão testada 1.68.0. Execute `python -m unittest discover -v` após instalar `requirements.txt`. Os testes não verificam contas e chaves reais de produção, nem desempenho financeiro.


## Interface simplificada v4.0

O menu principal apresenta Analisar mercado, Treinar (demo), Importar histórico, Como funciona e, para o administrador, Usuários. Na análise, selecione mercado, tempo da vela e ativos. Criptomoedas usam Kraken por padrão quando permitida; os outros mercados usam Twelve Data. É possível escolher outra fonte de criptomoedas, ativar sons, incluir símbolos personalizados e consultar o catálogo completo em Configurações avançadas. A tela mostra um resumo com alta (CALL), baixa (PUT) ou aguardar, estado dos dados, horário da vela-alvo e gráfico do ativo selecionado. Tabelas completas, indicadores e histórico ficam recolhidos. A atualização manual continua disponível e a atualização automática é opcional, respeitando a cota. Tela lado a lado reduz a largura e o gráfico; o treino possui um botão de início direto e configurações opcionais. O endereço da publicação, contas, permissões, fontes e regras de análise permanecem os mesmos.


## Velas em formação v4.1
A atualização automática começa ativada (pode ser desligada). O gráfico mostra dados reais da vela atual, em traço separado, apenas se a fonte retornar OHLC do intervalo atual. Kraken: consulta aproximadamente a cada 15 segundos. Twelve Data: histórico aproximadamente a cada minuto quando há um ativo, ou a cada cinco minutos em listas; quando necessário, consulta adicional /quote para o ativo do gráfico aproximadamente uma vez por minuto. O timestamp de abertura do intervalo e o último horário informado devem pertencer à vela em formação; mercado fechado, resposta inválida ou vela vencida não geram uma vela provisória. A cota compartilhada permanece 6/min e 720/24h, incluindo catálogo, histórico e cotação; fontes podem impor restrições antes disso. Não é feed tick a tick nem sincronização com corretoras. A data de consulta é a hora da solicitação, não necessariamente a hora do negócio. Sem dado atual, mostra somente velas fechadas. Indicadores, alertas e histórico de acerto nunca usam a vela parcial, que não é promovida a fechada por passar do tempo.


## Gráfico de negociação v4.2
Visual original de terminal: gráfico central ampliado, velas preenchidas de alta/baixa, escala na direita, linha horizontal com o último preço recebido (ou fechamento anterior quando não há vela provisória), cursor em cruz, área da vela-alvo e marca vertical do horário teórico de fechamento da vela da fonte. O histórico é carregado, mas o zoom inicial destaca aproximadamente 36 velas no desktop e 22 no modo lado a lado. Ferramentas nativas permitem zoom, arrastar, restaurar escala e exportar imagem. O botão Indicadores no gráfico alterna as linhas de médias e bandas sem alterar os cálculos nem alertas; por padrão a visualização é limpa. O resumo multiativo fica abaixo do gráfico. Não há ordens, preço de entrada, expiração de operação ou conexão com corretora.


## Transmissão contínua v4.3
Com atualização automática ligada, o gráfico selecionado tenta WebSocket da Kraken (OHLC real por evento de negociação) ou o teste de preços da Twelve Data para EUR/USD. As conexões são server-side, compartilhadas por fonte, com reconexão e expiração da inscrição após 35 segundos sem demanda; a chave não sai do servidor. A interface tenta repintar a cada segundo quando o ativo pode usar streaming. A hora exibida é o tempo desde o recebimento do dado pelo servidor, não atraso medido até a corretora. Na Twelve Data, a vela visual é parcial, agregando apenas os preços recebidos (e o OHLC provisório da consulta quando há); abertura/extremos podem diferir da vela oficial. Ticks não são usados para cálculo de indicadores, histórico ou avaliação de acertos. O histórico Kraken continua em REST e é consultado também na mudança de intervalo; o da Twelve Data continua respeitando as cotas. Outros ativos Twelve Data ficam em REST porque o acesso integral WebSocket exige plano compatível e o teste só cobre símbolos admitidos. Ausência de cotação recente, falhas de conexão e restrições têm fallback explícito para consultas periódicas. Não é transmissão sincronizada com a corretora nem garantia de ausência de atrasos, e não estabelece instante exato de entrada.
