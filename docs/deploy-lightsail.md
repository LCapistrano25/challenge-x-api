# Deploy na AWS Lightsail (#99 homologação, #102 produção)

Uma instância só, com Docker Compose: Caddy (HTTPS automático) → gunicorn → Postgres.
Arquivos: `Dockerfile`, `docker-compose.prod.yaml`, `deploy/Caddyfile`.
Testado localmente: a stack inteira usa ~140 MB de RAM em repouso.

## 1. Instância

1. Lightsail → **Create instance** → Linux/Unix → **OS Only → Ubuntu 24.04 LTS**.
2. Plano: **US$ 7 (1 GB)**. O plano gratuito da conta não libera planos maiores;
   para o de US$ 12 é preciso passar a conta para o plano pago.
3. **Networking → Create static IP** e anexe à instância (grátis enquanto anexado).
4. **Networking → IPv4 Firewall**: adicione **HTTPS (443)**. SSH (22) e HTTP (80) já vêm abertos.
5. Billing → **Budgets**: alerta em US$ 10 e US$ 25. Anote quando o plano gratuito acaba.

## 2. Preparar o servidor (SSH pelo navegador da Lightsail)

```bash
# Swap de 2 GB: o build da imagem e o Postgres não estouram a memória.
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu && exit   # entre de novo para valer o grupo
```

## 3. Subir

```bash
git clone https://github.com/LCapistrano25/challenge-x-api.git && cd challenge-x-api
git switch main            # o CD (seção 4) sobe a main
cp .env.example .env && nano .env
```

No `.env` de produção:

| Variável | Valor |
|---|---|
| `DOMAIN` | domínio apontado para o IP estático. Sem domínio: `<ip-com-hífens>.sslip.io`, ex. `3-15-20-7.sslip.io` |
| `DJANGO_SECRET_KEY` | `python3 -c "import secrets; print(secrets.token_urlsafe(64))"` |
| `DJANGO_ALLOWED_HOSTS` | o mesmo valor de `DOMAIN` |
| `POSTGRES_PASSWORD` | senha forte, nova |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | origem do frontend. Homologação: `http://localhost:5173` (o front usa o proxy do Vite) |
| `EMAIL_URL` | SMTP, ex. `smtp+tls://usuario:senha@smtp.servidor.com:587`. Sem ele o e-mail só aparece em `logs api` |
| `ALLOW_PASSWORD_LOGIN_FOR_ALL_ROLES` | **só homologação**: `True` deixa aluno e professor entrarem com senha (usuários criados no admin). Em produção, não definir |
| `ENABLE_API_DOCS` | `True` na homologação: Swagger em `https://$DOMAIN/api/docs/`. Em produção, não definir |
| `MICROSOFT_*` | do app no Entra ID; `MICROSOFT_REDIRECT_URI` com o domínio do frontend |

`POSTGRES_HOST`/`POSTGRES_PORT` do `.env` são ignorados: o compose aponta para o serviço `db`.

```bash
docker compose -f docker-compose.prod.yaml up -d --build
docker compose -f docker-compose.prod.yaml logs -f api      # migrate + collectstatic + gunicorn
docker compose -f docker-compose.prod.yaml exec api python manage.py createsuperuser
```

Abra `https://$DOMAIN/django-admin/`. O certificado sai no primeiro acesso (precisa das portas 80 e 443 abertas).

## 4. Atualizar

```bash
git pull && docker compose -f docker-compose.prod.yaml up -d --build
```

As migrations rodam sozinhas na subida do container `api`.

### Automático na homologação (CD)

Job `deploy` do `.github/workflows/ci.yml`: a cada push na `main` com o CI verde, o GitHub
entra por SSH na instância e roda o comando acima com o commit testado
(`git checkout --force -B main <sha>`). Configuração, uma vez só:

1. Na instância, uma chave só para o deploy:
   ```bash
   ssh-keygen -t ed25519 -N "" -f ~/deploy_key -C github-cd
   cat ~/deploy_key.pub >> ~/.ssh/authorized_keys
   cat ~/deploy_key && rm ~/deploy_key ~/deploy_key.pub   # copie a privada antes de apagar
   ```
2. No seu computador: `ssh-keyscan -t ed25519 <ip-estatico>` (a saída é o known_hosts).
3. GitHub → **Settings → Environments → New environment** `homologacao` → secrets:

   | Secret | Valor |
   |---|---|
   | `LIGHTSAIL_HOST` | IP estático da instância |
   | `LIGHTSAIL_SSH_KEY` | a chave privada do passo 1, inteira |
   | `LIGHTSAIL_KNOWN_HOSTS` | a saída do passo 2 |

O repositório da homologação fica em `/srv/desafiox/homolog/api` (a stack `api` roda dali), sem
alterações locais além do `.env`. Para refazer um deploy: **Actions → CI → Re-run failed jobs** (ou Re-run all)
na execução da `main`.

## 5. Backup (#102)

Dump diário às 3h, guardando 7 dias (`crontab -e`):

```cron
0 3 * * * cd ~/challenge-x-api && docker compose -f docker-compose.prod.yaml exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > ~/backup-$(date +\%a).sql.gz
```

O dump fica no próprio disco: para sobreviver à perda da instância, ligue também
**Snapshots → Automatic snapshots** na Lightsail (cobrado por GB, centavos por mês).
Os arquivos das entregas ficam no volume `deliveries` e entram no snapshot, não no dump.
Os PDFs dos editais ficam no volume `regulations`, montado em
`REGULATION_STORAGE_ROOT=/data/regulations`. Inclua esse volume no backup.
Em homologação, publique um edital, guarde o link retornado e confira o mesmo
download após recriar o serviço `api` com o volume preservado.

Restaurar: `gunzip -c backup-Seg.sql.gz | docker compose -f docker-compose.prod.yaml exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'`.

## 6. Tarefas de hora em hora

Quatro comandos precisam de agendamento (`crontab -e`, ajustando a pasta à do repositório no
servidor; confira antes com `crontab -l` o que já está lá). Repetir não muda o que já foi feito.

```cron
5 * * * * cd ~/challenge-x-api && docker compose -f docker-compose.prod.yaml exec -T api python manage.py classify_team_status >> ~/rotinas.log 2>&1
10 * * * * cd ~/challenge-x-api && docker compose -f docker-compose.prod.yaml exec -T api python manage.py apply_zero_scores >> ~/rotinas.log 2>&1
15 * * * * cd ~/challenge-x-api && docker compose -f docker-compose.prod.yaml exec -T api python manage.py draw_evaluators >> ~/rotinas.log 2>&1
20 * * * * cd ~/challenge-x-api && docker compose -f docker-compose.prod.yaml exec -T api python manage.py send_reminders >> ~/rotinas.log 2>&1
```

`send_reminders` cria os lembretes de prazo no sistema (sino). A mesma pessoa nunca recebe o mesmo aviso duas vezes; prazo prorrogado gera aviso novo. Agende só depois de o sino estar no ar, senão os avisos se acumulam sem ninguém ver.

**Rode o sorteio logo depois do deploy que o traz:** só o professor sorteado vê e avalia o
projeto, e até a primeira execução a lista dele fica vazia. Quem já tinha avaliação continua
com o projeto.

```bash
docker compose -f docker-compose.prod.yaml exec -T api python manage.py draw_evaluators
```

A saída lista os projetos em que faltou professor. Sem o agendamento, nenhum projeto novo é sorteado.
