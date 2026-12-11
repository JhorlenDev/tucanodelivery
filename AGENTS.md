# Tucano Delivery — instruções para agentes

Produto SaaS multiempresa da Tucano Dev para pequenos negócios de alimentação. Não codificar regras específicas da pastelaria piloto.

## Arquitetura
Monólito modular Django REST Framework, PostgreSQL, Next.js/TypeScript, Docker Compose, OpenAPI. PWA responsiva; Redis/Channels quando necessário. Reutilizar bibliotecas e componentes maduros, verificando licença comercial e segurança antes de incorporar código.

## Regras obrigatórias
- Isolar dados por empresa e filial; validar associação e permissões no servidor em toda operação. Testar acesso cruzado, inclusive objetos relacionados.
- Separar canal de origem (caixa, atendente, totem, tablet, web, WhatsApp) de modalidade (mesa, delivery, retirada, levar), status de preparo e status de pagamento.
- Comanda de mesa aceita múltiplos pedidos; enviar apenas novos itens à cozinha; permitir pagamento dividido e misto. Liberar mesa somente após encerramento autorizado.
- Valores monetários em Decimal, nunca float; preços históricos imutáveis nos itens; transações atômicas e idempotência nas operações críticas.
- Movimentos de caixa e estoque auditáveis; cancelamentos e estornos registrados, não apagar histórico. Segregar permissões de cozinha, atendente, caixa, gerente e proprietário.
- Não armazenar segredos, dados reais de clientes ou credenciais no Git. Não publicar/deployar sem autorização. Comprovante gerencial não substitui documento fiscal obrigatório.
- Planejar sincronização offline, sem alegar suporte antes de testar; nunca simular confirmação de pagamento real.

## Primeira tarefa
Criar fundação em backend/ e frontend/, Compose, .env.example, .gitignore, README com instruções, healthcheck e API versionada /api/v1/. Implementar autenticação e empresas/filiais/membros com testes de isolamento. Executar testes e lint disponíveis, documentar limitações e entregar em branch/PR. Não implementar todos os módulos de uma vez. Não alterar visibilidade do repositório. Não inventar resultados de testes.
