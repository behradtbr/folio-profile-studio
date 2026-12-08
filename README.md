# Folio Profile Studio

Manage a personal profile and photo gallery with narration, slideshow playback, and saved preferences.

[Open the browser demo](https://behradtbr.github.io/folio-profile-studio/) · [Demo source](demo/)

The tour shows example screens. Local accounts, uploads and preferences persist in SQLite and the local filesystem.

[![Folio Profile Studio screenshot](demo/screenshots/01-dashboard.png)](https://behradtbr.github.io/folio-profile-studio/)

## Get the code

```bash
git clone https://github.com/behradtbr/folio-profile-studio.git
cd folio-profile-studio
```

A private account website with signup/login, persistent editable profiles, a dashboard, image uploads, text-to-speech, narrated gallery playback, and saved automation settings. FastAPI + SQLite + accessible responsive HTML/CSS/JavaScript. No runtime LLM is necessary for these requirements.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -c requirements.lock.txt -r requirements.txt
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Create an account, edit your profile, upload a photo and try slideshow playback. Data persists locally. Use HTTPS and secure-cookie configuration for external hosting.

Run checks:

```bash
pip install -c requirements.lock.txt -r requirements-dev.txt
python -m pytest tests -q
python -m evals.run
```

See [current status](docs/project-status.md), [architecture](docs/architecture.md), and [setup, browser tests and deployment](docs/deployment-guide.md). No Wix/Sites deployment or actual device audio verification is claimed.
