# TEMPLATE-BOT-TELEGRAM

Esse repositório é um template para facilitar integrações com o Telegram
usando o stack padrão do projeto (FastAPI, Celery, Redis, SQLAlchemy).

O objetivo é fornecer um wrapper HTTP minimalista para o Bot API,
com suporte a `polling` (desenvolvimento) e `webhook` (produção).

Quickstart

1. Copie `.env.example` para `.env` e ajuste `TELEGRAM_BOT_TOKEN`.
2. Instale dependências:

```bash
python -m pip install -r requirements.txt
```

3a. Rodar FastAPI (webhook receiver):

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

3b. Rodar polling (desenvolvimento):

```bash
python -m app.bot.polling
```

Estrutura mínima

- `app/telegram_client.py` — cliente HTTP assíncrono para Bot API
- `app/bot/handlers.py` — handlers de exemplo (echo)
- `app/bot/polling.py` — runner simples para `getUpdates`
- `app/main.py` — FastAPI com endpoint de webhook

Containerização e deploy (Coolify)

1. Ajuste o `.env`:

	- `TELEGRAM_MODE=webhook`
	- `TELEGRAM_WEBHOOK_BASE=https://your-deployed-domain` (defina o domínio que o Coolify fornecerá)

2. Build & run localmente com Docker Compose:

```bash
docker compose build --no-cache
docker compose up -d
```

3. Deploy no Coolify:

- Faça push deste repositório para seu Git remoto.
- No painel do Coolify crie um novo serviço usando *Docker Compose* apontando para este repositório.
- Configure as variáveis de ambiente no painel do Coolify: `TELEGRAM_MODE=webhook` e `TELEGRAM_WEBHOOK_BASE=https://<seu-domínio>`.
- Remova o `volumes` do `docker-compose.yml` no Coolify (o serviço irá usar a cópia do repositório), e garanta que a `command` use `--app-dir /app/project`.

Observações:
- A imagem do `web` usa `/app/project` como `WORKDIR` e o comando padrão do container executa `uvicorn app.main:app --app-dir /app/project`.
- Após o deploy o serviço fará o `set_webhook` automaticamente no startup se `TELEGRAM_WEBHOOK_BASE` estiver configurado.


