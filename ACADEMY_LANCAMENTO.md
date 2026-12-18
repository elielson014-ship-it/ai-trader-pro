# V.E.R.A IA Academy — fase de demonstração

Versão 5.8: a página pública apresenta o laboratório educacional e recebe solicitações gratuitas de cadastro. O monitor de mercado e os recursos de leitura direcional continuam disponíveis exclusivamente para o administrador. Usuários comuns têm acesso a exercícios de anatomia de velas, indicadores sintéticos e análise de CSV histórico encerrado há pelo menos 24 horas, sem sinais ou previsões.

## Administração de acessos
1. Abra **Usuários → Cadastros e acessos** na conta administrativa.
2. Selecione um cadastro com e-mail confirmado.
3. Use **Liberar 7 dias grátis** (uma vez por conta) ou **Liberar / renovar 30 dias** para uma autorização manual. A renovação preserva períodos ainda válidos. Bloquear o cadastro impede o acesso.
4. O vencimento é verificado no servidor nas interações da conta. Registros legados já aprovados sem prazo são preservados; podem ser convertidos manualmente em passes com vencimento.

Os passes são armazenados no app_metadata do Supabase Auth, gravado somente com a credencial de serviço no servidor. Não é necessária migração SQL adicional. A aplicação nunca usa user_metadata para autorização. O status bloqueado de profiles tem precedência. Nenhum token ou chave é enviado ao navegador.

## Lançamento
- Preço previsto: R$ 29,90 por 30 dias, ainda sem cobrança.
- Use Usuários → Divulgação para copiar o link e mensagens de apresentação.
- Recrute inicialmente dez interessados para a demonstração, recolha feedback e confirme a estabilidade em celulares e computadores.
- Antes de aceitar pagamentos, confirme o enquadramento legal, os termos do provedor de pagamento, política de privacidade, identificação do fornecedor, atendimento e cancelamentos. Não venda o monitor privado nem prometa resultados financeiros.
- Pagamento, checkout, webhooks de confirmação, renovação automática, reembolso e emissão fiscal não foram ativados nesta versão.

## Preparação de pagamentos (somente administrador)

A aba **Usuários → Pagamentos** inclui uma consulta de elegibilidade para o Mercado Pago, título e descrição do produto, simulador de receita e um modelo de mensagem individual de cobrança. O link curto só é aceito após o administrador confirmar as verificações; não é publicado nem enviado automaticamente. O formato da URL não confirma sua titularidade ou valor. Nunca libere acesso somente com imagem de comprovante: consulte a transação aprovada no painel do provedor, registre seu identificador para evitar duplicidade e confirme o cliente. A aba não possui acesso à conta do Mercado Pago, não registra vendas, não efetua cobrança, não dispara webhooks e não automatiza o acesso.

O valor de R$ 29,90 concede 30 dias, sem renovação automática. O produto só poderá ser vendido após validar requisitos legais, direitos de dados, política de privacidade, identificação do fornecedor, suporte, cancelamento e aprovação do provedor.

Testes de regressão: `python -m unittest test_academy test_payments -v` utiliza Supabase simulado e não cria contas nem cobra pagamentos reais.
