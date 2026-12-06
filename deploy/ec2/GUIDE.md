# Deploy MindPulse AI on AWS EC2 (Ubuntu 24.04, nginx + systemd + PostgreSQL)

Architecture: browser -> nginx (HTTPS, serves the built React app, proxies `/api`) -> uvicorn on 127.0.0.1:8000 -> PostgreSQL.
Same origin for site and API, so the session cookie works with no CORS tricks.

> Not yet tested on a real instance, and the PostgreSQL path has not been run against a live Postgres yet. Run the
> verification steps at the end and read any error before going further.

## 0. Before you start
- An AWS account, a domain name (needed for HTTPS and for the secure cookie), and a Gmail App Password (or another SMTP) for verification emails.
- Cost: a `t3.large` (8 GB) is about USD 60/month on-demand. TensorFlow needs ~2-3 GB, so `t3.medium` (4 GB) works only with swap.
  Billing starts when you launch, so stop/terminate the instance when you are not using it.

## 0b. No domain? Use a free DuckDNS name (good for a demo)
Browsers only allow camera/microphone on HTTPS, and the app's secure cookie needs HTTPS too, so a bare IP will NOT work.
1. Go to https://www.duckdns.org, sign in, create a subdomain (e.g. `mindpulse-parth`) and paste your **Elastic IP** in "current ip".
2. Your domain is `mindpulse-parth.duckdns.org`. Use it everywhere this guide says `YOUR_DOMAIN`.
3. Check: `nslookup mindpulse-parth.duckdns.org` must print the Elastic IP before you run certbot.

## 1. Launch the instance (AWS Console -> EC2 -> Launch instance)
- AMI: **Ubuntu Server 24.04 LTS**. Type: **t3.large** (or t3.medium). Storage: **30 GiB gp3**.
- Key pair: create one and keep the `.pem` safe.
- Security group inbound: **22** from *My IP* only; **80** and **443** from anywhere. Do NOT open 8000 or 5432.
- After launch: **Elastic IPs -> Allocate -> Associate** to the instance (so the IP never changes).
- DNS: create an **A record** `YOUR_DOMAIN -> Elastic IP` at your domain provider.

## 2. Build the frontend and package the code (on your Windows PC, project root)
```powershell
cd C:\Users\Parth\Downloads\MindPulse-AI\MindPulse-AI\frontend
npm ci; npm run build                      # creates frontend\dist
cd ..
tar --exclude=.venv --exclude=.venv.broken --exclude=node_modules --exclude=frontend --exclude=backend/ml/data `
    --exclude=.env --exclude=backend/mindpulse.db --exclude=__pycache__ -czf mindpulse.tgz .
tar -czf dist.tgz -C frontend/dist .
scp -i C:\path\key.pem mindpulse.tgz dist.tgz ubuntu@YOUR_ELASTIC_IP:~
```
(`backend/ml/data` is the training datasets: not needed in production. The model files in `backend/ml/models` ARE included.)

## 3. Server setup (ssh -i key.pem ubuntu@YOUR_ELASTIC_IP)
```bash
sudo apt update && sudo apt -y upgrade
sudo apt -y install python3-venv python3-pip nginx postgresql libgl1 libglib2.0-0 libsndfile1 certbot python3-certbot-nginx

# Swap (only needed on t3.medium or smaller)
sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

# App code
sudo mkdir -p /opt/mindpulse /var/www/mindpulse && sudo chown ubuntu:ubuntu /opt/mindpulse
tar -xzf ~/mindpulse.tgz -C /opt/mindpulse
sudo tar -xzf ~/dist.tgz -C /var/www/mindpulse
cd /opt/mindpulse && python3 -m venv .venv
.venv/bin/pip install -r backend/requirements-ml.txt        # TensorFlow: takes several minutes
```

## 4. Database (PostgreSQL on the same instance)
```bash
sudo -u postgres psql -c "CREATE USER mindpulse WITH PASSWORD 'CHOOSE_A_STRONG_PASSWORD';"
sudo -u postgres psql -c "CREATE DATABASE mindpulse OWNER mindpulse;"
```
Prefer a managed DB? Create an **RDS PostgreSQL** instance instead, allow port 5432 only from this instance's security group, and use its endpoint in `DATABASE_URL`.

## 5. Configure and migrate
```bash
cp /opt/mindpulse/deploy/ec2/env.production.example /opt/mindpulse/.env   # (deploy/ is in the tarball)
nano /opt/mindpulse/.env        # fill SECRET_KEY, DATABASE_URL, YOUR_DOMAIN, SMTP_*
chmod 600 /opt/mindpulse/.env
cd /opt/mindpulse && .venv/bin/alembic upgrade head      # creates the tables (+ RLS migration)
```

## 6. Run the API as a service
```bash
sudo cp /opt/mindpulse/deploy/ec2/mindpulse-api.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now mindpulse-api
sudo systemctl status mindpulse-api --no-pager
curl -s http://127.0.0.1:8000/api/health        # {"status":"healthy","database":"ok"}
```
Logs: `journalctl -u mindpulse-api -f`

## 7. nginx + HTTPS
```bash
sudo cp /opt/mindpulse/deploy/ec2/nginx.conf /etc/nginx/sites-available/mindpulse
sudo sed -i 's/YOUR_DOMAIN/yourdomain.com/g' /etc/nginx/sites-available/mindpulse
sudo ln -s /etc/nginx/sites-available/mindpulse /etc/nginx/sites-enabled/ && sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d yourdomain.com          # free Let's Encrypt cert, auto-renews
```
The DNS record must already point at the Elastic IP, or certbot fails.

## 8. Verify
1. `https://yourdomain.com/api/health` shows `healthy`.
2. Open the site, sign up with a real email: you must see "Check your email", and the mail must arrive.
3. Click the link, sign in, run a Face and a Voice analysis (camera/mic only work over HTTPS), see it in History.
4. `https://yourdomain.com/docs` must be 404 (docs are disabled in production).

## Updating later
Rebuild + re-upload as in step 2, then: extract over `/opt/mindpulse`, `pip install -r backend/requirements-ml.txt`,
`alembic upgrade head`, `sudo systemctl restart mindpulse-api`, and re-extract `dist.tgz` into `/var/www/mindpulse`.

## Operations notes
- Backups: `pg_dump -U mindpulse mindpulse > backup.sql` on a cron, copy to S3. The `analyses` table holds user data.
- Gmail SMTP is fine to start (about 500 mails/day). For real traffic move to Amazon SES.
- Rate limiting is per process in memory; with one uvicorn worker (as configured) that is correct.
- Keep the instance patched (`sudo apt upgrade`) and restrict SSH to your IP.
