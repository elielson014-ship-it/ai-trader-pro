# AI TRADER PRO · Terminal v2.1

Painel educacional de análise técnica com login privado, aprovação administrativa, monitor multiativo e arquivos CSV. Não é um modelo preditivo treinado nem executa operações.

## Publicação
O aplicativo mantém as configurações existentes do Supabase: SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY, ADMIN_EMAIL. Não publique essas chaves nem a senha no GitHub. O administrador precisa ter uma conta com e-mail confirmado. A sessão é validada no servidor e o status dos demais usuários é consultado no banco.

- **Kraken:** consulta REST pública de pares de criptomoedas listados, sem necessidade de chave, inicialmente só para o administrador.
- **Twelve Data:** adicione `TWELVE_DATA_API_KEY = "sua-chave"` em Streamlit → Settings → Secrets. A chave deve ficar privada. Forex, cripto, ações dos EUA, ouro XAU/USD, WTI/USD e Brent XBR/USD estão no catálogo; acesso e atualidade dependem do plano e do mercado. Ouro/petróleo geralmente exigem plano com commodities. O plano Basic tem limite de 800 créditos/dia, sujeito às condições atuais do fornecedor.
- O monitor exibe até 2 símbolos Twelve Data ou 3 Kraken de uma categoria por vez. Consultas são armazenadas temporariamente na memória (5 minutos e 1 minuto respectivamente), para evitar desperdício de requisições. Atualização automática funciona somente durante a sessão aberta; não é um processo 24h. Alterar ativos/temporalidades pode consumir créditos adicionais.
- Para liberar cotações a terceiros, obtenha direitos específicos de exibição e redistribuição da fonte, inclusive para os resultados derivados. Somente então um administrador poderá definir a respectiva configuração privada `TWELVE_DATA_EXTERNAL_LICENSE = true` ou `KRAKEN_EXTERNAL_LICENSE = true`. Por padrão, usuários aprovados podem apenas analisar os próprios CSVs.
- A cotação das fontes externas pode divergir da Bullex. Dados antigos são marcados como tal, não são confirmação de abertura/fechamento de mercado. O serviço não inclui OTC da corretora.

## Catálogo Forex
O monitor lê a lista de pares físicos diretamente de `/forex_pairs` da Twelve Data, com cache de uma hora. É possível pesquisar símbolos no seletor de ativos e visualizar o catálogo completo. Se a referência não puder ser carregada, uma lista de reserva maior é exibida com aviso. A listagem não confirma acesso às cotações de cada par, que depende do plano, da sessão e da disponibilidade de dados. O limite de até dois pares simultâneos é mantido para controlar o consumo da API, e pares OTC específicos da Bullex não são cobertos.

## Análise
EMA 9/21, RSI 14, MACD, Bollinger. A soma de 4 comparações indica viés de alta, baixa ou aguardar, não uma previsão probabilística. O monitor exclui candles ainda em formação. A verificação histórica CSV é apenas descritiva, não uma validação independente. CSV deve conter 35 velas fechadas válidas com colunas open, high, low, close; datas opcionais, interpretadas como UTC sem fuso especificado.

## Rodar localmente
`pip install -r requirements.txt` e `streamlit run app.py`.
Preparar Supabase com supabase_setup.sql e permissões necessárias. Nunca compartilhar a service-role key.

Fontes: https://twelvedata.com/pricing ; https://support.twelvedata.com/en/articles/18932660-how-you-can-use-the-data ; https://support.kraken.com/articles/360000919986-public-endpoint-examples-you-can-try-them-directly-in-a-web-browser-

Projeto independente, sem afiliação às fontes de dados ou corretoras.
