# AI TRADER PRO

Aplicativo educacional para análise técnica de históricos OHLC, com foco inicial em EUR/USD e temporalidade de 5 minutos.

## O que esta versão faz
- Importa CSV com colunas `open, high, low, close`.
- Calcula EMA 9/21, RSI 14, MACD e Bandas de Bollinger.
- Exibe gráfico de velas e uma leitura heurística de viés de alta, baixa ou ausência de confluência.
- Permite baixar os indicadores calculados.

## Limitações importantes
- **Não fornece cotações ao vivo.** É necessário exportar e enviar um histórico verdadeiro.
- Não é o ChatGPT nem um modelo de previsão treinado; a pontuação é uma regra técnica simples.
- Não executa operações, não acessa contas da Bullex e não garante resultados.
- Opções binárias são de alto risco. Use apenas para estudo e teste em demonstração.

## Executar localmente
1. Instale Python 3.10 ou superior.
2. No terminal, execute `pip install -r requirements.txt`.
3. Execute `streamlit run app.py`.
4. Abra o endereço local indicado no terminal.

## Publicar gratuitamente no Streamlit Community Cloud
1. Envie estes arquivos para um repositório GitHub.
2. Acesse https://share.streamlit.io/ e entre com GitHub.
3. Escolha o repositório, branch `main` e arquivo principal `app.py`.
4. Clique em Deploy.

## Formato CSV
O arquivo precisa conter as colunas `open, high, low, close`, com uma vela por linha, em ordem cronológica (antiga para recente). Pode conter outras colunas, que serão ignoradas.

---
Projeto independente, sem afiliação à Bullex ou à OpenAI.
