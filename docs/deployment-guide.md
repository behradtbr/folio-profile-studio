# Reproducible setup and deployment

Python 3.13 tested; Node is not needed to run the website. Run from project root:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -c requirements.lock.txt -r requirements.txt
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 and create your own account. No default account or demo login exists. SQLite/photos persist in ./data/profile.sqlite3. PROFILE_DATA_DIR overrides the directory. .env.example documents settings; export environment variables explicitly (the app does not load .env automatically).

Validation:

```bash
pip install -r requirements.lock.txt
python -m playwright install chromium
python -m pytest tests -q
python -m evals.run
PROFILE_DATA_DIR=/tmp/folio-browser-qa python -m uvicorn backend.app:app --host 127.0.0.1 --port 8765
# In another terminal:
python scripts/browser_qa.py --url http://127.0.0.1:8765
```

Use an isolated QA database; browser tests create synthetic accounts/photos. Golden evaluation creates temporary databases automatically. Browser evidence is written to docs/evidence. Frozen dataset already exists; scripts/create_golden.py is only for deliberate dataset revision.

Container option (provided, not Docker-tested):

```bash
docker build -f infrastructure/Dockerfile -t folio .
docker run --rm -p 127.0.0.1:8000:8000 -v folio-data:/data folio
```

For a public host, terminate HTTPS on a trusted reverse proxy, set PROFILE_SECURE_COOKIE=1, and run one ASGI worker. Configure proxy scheme forwarding for the trusted proxy only; the application origin check compares the incoming Origin to ASGI's host/scheme. Docker command defaults to --no-proxy-headers: override with trusted --proxy-headers --forwarded-allow-ips=<proxy-IP> when needed. The proxy must overwrite Host/X-Forwarded-* and limit request size and connection rate. Never set forwarded-allow-ips=* on a directly reachable server. Same-origin frontend/backend required; no permissive CORS.

Application rate limits are per-process and reset on restart. Use edge rate limiting and a shared limiter before scaling to multiple workers. SQLite and local media require a durable mounted volume; do not use ephemeral serverless filesystems. Set restrictive filesystem permissions and monitor disk space. No production load/SLA certification, email verification, password reset, account deletion UI, or mail service is included. No public publication has been performed.

Backup and restore:

```bash
python scripts/backup.py data/profile.sqlite3 backups/folio-2026-11-15.sqlite3
```

Backups include password hashes, sessions, profile data and images: restrict permissions and storage access. Restore during downtime into PROFILE_DATA_DIR/profile.sqlite3 after backing up current data. Remove stale -wal/-shm only while all app processes are stopped; do not copy a live SQLite file manually. Revoke restored sessions if needed with DELETE FROM sessions through an administrative offline database connection. Verify integrity and login after restoration.

Sites static/Cloudflare Worker hosting cannot execute Python ASGI. To publish there, port API/auth/database to Worker+D1 with parity tests. Wix CMS/Velo needs a separate adapter and access to the client's Wix project. Neither migration is implemented or verified.
