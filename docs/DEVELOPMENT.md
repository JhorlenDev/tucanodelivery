# Desenvolvimento inicial
A configuração atual é um esqueleto de desenvolvimento, não uma implantação de produção.
1. Copiar .env.example para .env e substituir valores locais.
2. Executar docker compose up -d --build.
3. Executar docker compose exec api python manage.py migrate.
4. Executar docker compose exec api python manage.py test config.
5. Consultar http://localhost:8000/api/v1/health/.
O healthcheck HTTP indica apenas que a aplicação responde, não verifica o banco.
Próximo passo: definir usuário customizado antes da primeira migração de um ambiente persistente, implementar empresas/filiais/membros e autenticação, testes de isolamento e frontend Next.js. Se já tiver executado as migrações localmente, recriar somente o banco descartável de desenvolvimento após alterar o modelo de usuário. Fixar dependências resolvidas em lockfile antes de produção.
