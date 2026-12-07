# Deploy on Oracle Always Free

Runbook for one personal wardrobe. Target: Oracle A1 ARM VM, Docker Compose, Cloudflare Tunnel, Cloudflare Access.

Domain: `wardrobe.smartassistant.dev`.

## 0. Domain to Cloudflare

Domain now live on Namecheap nameservers and point to a parking page. App need Cloudflare zone.

1. Cloudflare dashboard, Add a site, `smartassistant.dev`, Free plan.
2. Cloudflare give two nameservers, like `xxx.ns.cloudflare.com`.
3. Namecheap: Domain List, Manage, Nameservers, Custom DNS, paste both Cloudflare nameservers.
4. Wait until Cloudflare say Active. Usually 5 to 30 minutes.
5. Check imported DNS. Domain use Namecheap email forwarding now. Cloudflare import should copy 5 MX records `eforward1` to `eforward5.registrar-servers.com` and TXT record `v=spf1 include:spf.efwd.registrar-servers.com ~all`. If missing, add by hand, or email forwarding stop.
6. Parking A record and `www` parking CNAME can stay for now. Remove later if not needed.

## 1. Make VM

Oracle Cloud console:

- Compute, Instances, Create instance.
- Image: Ubuntu 24.04 ARM.
- Shape: `VM.Standard.A1.Flex`.
- OCPU: 2. Memory: 12 GB. This is the Always Free ceiling.
- Boot volume: 200 GB. This is the Always Free disk ceiling.
- Add SSH key. Keep private key safe.

If A1 capacity is full, try another availability domain, or upgrade account to Pay As You Go. Capacity is still free under the Always Free limits.

Security list: allow SSH port 22 from your IP only. No port 80, no port 443, no port 8080. Tunnel needs no open inbound port.

## 2. Base setup

SSH in, then:

```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y git curl ca-certificates
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
```

Log out, log in again, so docker group applies.

Add swap for safety:

```bash
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Set your timezone:

```bash
sudo timedatectl set-timezone Europe/Zurich
```

## 3. AI on host

```bash
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl edit ollama
```

In the editor put:

```ini
[Service]
Environment="OLLAMA_HOST=0.0.0.0:11434"
```

Save, then:

```bash
sudo systemctl daemon-reload
sudo systemctl restart ollama
ollama pull gemma3:latest
```

Port 11434 is not open in the Oracle security list, so only the host and Docker bridge reach it.

CPU only, so tagging is slower than a laptop. About 30 to 90 seconds per item on 2 ARM cores. If too slow, switch `AI_BASE_URL` to a hosted OpenAI compatible API later.

## 4. Code and env

```bash
sudo mkdir -p /opt/wardrowbe
sudo chown "$USER":"$USER" /opt/wardrowbe
git clone https://github.com/GauravRatnawat/wardrowbe.git /opt/wardrowbe
cd /opt/wardrowbe
```

Make secrets:

```bash
openssl rand -hex 32   # SECRET_KEY
openssl rand -hex 32   # NEXTAUTH_SECRET
openssl rand -hex 24   # POSTGRES_PASSWORD
```

Create `/opt/wardrowbe/.env`:

```env
POSTGRES_USER=wardrobe
POSTGRES_PASSWORD=paste-postgres-secret
POSTGRES_DB=wardrobe
SECRET_KEY=paste-secret-key
NEXTAUTH_SECRET=paste-nextauth-secret
NEXTAUTH_URL=https://wardrobe.smartassistant.dev
APP_URL=https://wardrobe.smartassistant.dev
AI_BASE_URL=http://host.docker.internal:11434/v1
AI_API_KEY=not-needed
AI_VISION_MODEL=gemma3:latest
AI_TEXT_MODEL=gemma3:latest
TRUSTED_PROXY_COUNT=1
PUID=1000
PGID=1000
OIDC_ISSUER_URL=https://accounts.google.com
OIDC_CLIENT_ID=paste-google-client-id
OIDC_CLIENT_SECRET=paste-google-client-secret
```

Lock it:

```bash
chmod 600 /opt/wardrowbe/.env
```

## 5. Google login

Cloudflare Access gates the site, but the app also needs its own sign in. Use Google OIDC.

Google Cloud Console:

- Create project, or pick one.
- APIs and Services, OAuth consent screen. External is fine. Add your Google address as test user, or publish the app.
- Credentials, Create credentials, OAuth client ID, Web application.
- Authorized redirect URI: `https://wardrobe.smartassistant.dev/api/auth/callback/oidc`
- Copy client ID and client secret into `.env`.

If Google setup is too much, other option is app dev login behind Cloudflare Access. It needs `DEV_MODE=true` passed to frontend and it has no password. Only do that when Access policy is strict.

## 6. Build and start

```bash
cd /opt/wardrowbe
docker compose -f docker-compose.prod.yml -f docker-compose.build.yml build
docker compose -f docker-compose.prod.yml -f docker-compose.build.yml up -d
docker compose -f docker-compose.prod.yml -f docker-compose.build.yml exec backend alembic upgrade head
```

Check:

```bash
docker compose -f docker-compose.prod.yml -f docker-compose.build.yml ps
curl -fsS http://127.0.0.1:8080/api/v1/health
```

If migration command is slow, it is waiting for Postgres. Check `docker compose logs postgres`.

## 7. Cloudflare Tunnel

Cloudflare Zero Trust dashboard:

- Networks, Tunnels, Create a tunnel, Cloudflared.
- Copy the install command with the token.
- Run it on the VM. It installs `cloudflared` as a service.
- Add public hostname: `wardrobe.smartassistant.dev`, service `http://localhost:8080`.

DNS record is made for you.

## 8. Cloudflare Access

Zero Trust dashboard:

- Access, Applications, Add an application, Self hosted.
- Domain: `wardrobe.smartassistant.dev`.
- Policy: Allow, Emails, your email address.
- Session duration: 1 week or more.
- Login method: One time PIN is enough, or Google.

Now open `https://wardrobe.smartassistant.dev`.

Flow: Cloudflare Access PIN, then app SSO button, then Google. After login, finish onboarding.

## 9. Backup

Database dump:

```bash
cd /opt/wardrowbe
docker compose -f docker-compose.prod.yml -f docker-compose.build.yml exec -T postgres \
  sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' \
  > backup-$(date -u +%Y%m%dT%H%M%SZ).sql
```

Photos live in the `uploads_data` Docker volume. Back up both the dump and the volume. One without the other is not a restore.

Optional offsite copy to Cloudflare R2 with rclone:

```bash
rclone sync /var/lib/docker/volumes/wardrowbe_uploads_data/_data r2:wardrobe/images
rclone copy /opt/wardrowbe/backup-*.sql r2:wardrobe/db
```

## 10. Update later

```bash
cd /opt/wardrowbe
git pull
docker compose -f docker-compose.prod.yml -f docker-compose.build.yml build
docker compose -f docker-compose.prod.yml -f docker-compose.build.yml up -d
docker compose -f docker-compose.prod.yml -f docker-compose.build.yml exec backend alembic upgrade head
```

Back up first. Migration downgrade can lose data.
