# V.E.R.A IA Mobile — Android e PWA

## Situação
Código-fonte do PWA launcher e do projeto Android WebView preparado. **Nenhum APK compilado, assinado ou testado em aparelho foi gerado.** O app Streamlit continua hospedado separadamente e exige internet.

## PWA (instalável)
1. Publicar o conteúdo de `mobile/pwa/` na raiz de um site HTTPS (por exemplo, GitHub Pages configurado para essa pasta via workflow).
2. Abrir a URL publicada no Chrome do Android, menu ⋮ > Adicionar à tela inicial / Instalar.
3. Informar a URL HTTPS exata do app Streamlit no campo e tocar em Salvar e abrir.
4. O PWA é um **lançador**; o app Streamlit abre em seu próprio endereço. Não é uma versão offline.

## APK
1. Abrir a pasta `mobile/android` no Android Studio recente com JDK 17.
2. Esperar sincronização Gradle e instalar Android SDK 35.
3. Usar Build > Build APK(s) para gerar um APK de depuração.
4. Instalar em Android 8.0+ e informar a URL HTTPS do Streamlit.
5. Para distribuir, criar uma assinatura de release e revisar permissões, privacidade, domínio permitido, câmera e segurança.

## Atenção
A câmera e o upload da galeria dependem do suporte do Android WebView e da versão do Streamlit. O WebView implementa seleção de arquivos e permissão de câmera, mas o fluxo completo ainda precisa ser validado em aparelho real. O código não contém chave da OpenAI; ela deve ficar apenas nos Secrets do Streamlit. Sinais são análises educativas e não garantem resultados.
