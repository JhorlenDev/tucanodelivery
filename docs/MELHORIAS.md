# Relatório de melhorias — Tucano Delivery

**Autor:** Melky Lopes
**Início do registro:** 16/12/2026
**Para:** time de desenvolvimento

Registro das melhorias feitas a partir de 16/12/2026. Cada entrada informa o problema, o que mudou, como foi verificado e o que fazer para atualizar o ambiente.

## Resumo

| Data | Entrega | Situação |
| --- | --- | --- |
| 16/12/2026 | Correções de uso e segurança | No branch `fix/correcoes-pequenas`, ainda não enviado ao GitHub |

## 16/12/2026 — Correções de uso e segurança

Problemas encontrados na revisão do código. Os de quantidade, erro, senha, login e dinheiro sem caixa foram reproduzidos na API em execução antes da correção.

### 1. Quantidade nos pedidos

- **Antes:** ticket da cozinha, detalhes do pedido e carrinho usavam o valor cru. A API devolve `1.000`, que em português se lê como mil.
- **Agora:** `1 × Pastel`, `1,5 × Suco`.
- **Onde:** `frontend/modules/domain.js` (`formatQuantity`), `order-ticket.js` e `station-runtime.js`.

### 2. Mensagens de erro

- **Antes:** a tela mostrava o JSON da resposta, como `["Pagamento excede o saldo."]`.
- **Agora:** frase simples, com o nome do campo quando se aplica.
- **Onde:** `frontend/modules/api.js` (`errorMessage`).

### 3. Senhas fracas

- **Antes:** `1234567890` era aceita ao cadastrar um funcionário, porque não havia `AUTH_PASSWORD_VALIDATORS`.
- **Agora:** são recusadas senhas com menos de 10 caracteres, comuns, só numéricas ou parecidas com o usuário ou o nome. Senhas já cadastradas continuam valendo.
- **Onde:** `backend/config/settings.py`.

### 4. Limite de tentativas de login

- **Antes:** 50 senhas erradas seguidas, sem nenhum bloqueio.
- **Agora:** 10 tentativas por minuto de um endereço na mesma conta e 60 por endereço no total. Acima disso, a API responde 429. Acessos corretos também contam.
- **Onde:** `backend/accounts/throttles.py`, `accounts/views.py` e `config/urls.py`.
- **Atenção para produção:** a contagem fica na memória do processo. Com vários processos é preciso um cache compartilhado. Atrás de proxy reverso, definir `DJANGO_NUM_PROXIES` (padrão `0`, que ignora o `X-Forwarded-For`).

### 5. Dinheiro sem caixa aberto

- **Antes:** a API aceitava pagamento em dinheiro sem `cash_session_id`, e o valor ficava fora da conferência do caixa.
- **Agora:** é recusado. Pix e cartão não mudam. O reenvio idempotente de um pagamento antigo continua aceito.
- **Mudança de contrato:** quem enviar dinheiro sem sessão de caixa passa a receber 400.
- **Onde:** `backend/orders/services.py`.

### Verificação

- 93 testes automatizados passando (87 anteriores e 6 novos). Dois testes antigos de pagamento dividido passaram a abrir um caixa antes.
- Roteiro automatizado no Firefox, em ambiente temporário: carrinho, detalhes, ticket, erro de pagamento, senha fraca e bloqueio de login, sem erros de JavaScript.

### Para atualizar

`docker compose up -d --build`. Não há migração de banco.

## Pendências observadas

- Em `/pdv/`, os filtros da cozinha aparecem sem estilo (o CSS só vale em `/cozinha/`).
- A tela de Pedidos baixa o histórico inteiro a cada 15 segundos.
- A Gestão não cadastra adicionais (só pela API).
- O caixa não calcula troco.
- Para produção: o ambiente usa o servidor de desenvolvimento do Django, e as imagens enviadas não são servidas com `DEBUG` desligado.
