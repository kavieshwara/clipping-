# Local OpenShorts Setup

This workspace now contains the OpenShorts open-source project.

## Current Status

- Backend dependencies are installed in `.venv`.
- Local ffmpeg is available at `bin/ffmpeg`.
- Backend API was verified at `http://127.0.0.1:8000/docs`.
- ContentOps dashboard is served by FastAPI at `http://127.0.0.1:8000/`.
- The original simple clipping form is still available at `http://127.0.0.1:8000/clipper`.
- A no-AI vertical conversion smoke test completed:
  `output/smoke-demo-vertical.mp4`
- API jobs now automatically add modern burned-in captions and a subtle
  generated background music bed after clip rendering.
- The dashboard uses mock provider mode by default, so scheduling, publishing,
  retries, analytics, reports, engagement, and settings are testable without
  social platform credentials.

The previous custom prototype and uploaded podcast video were archived safely at:

`/Users/mac/Documents/Codex/2026-05-10/clipforge-prototype-backup-20260514`

## Required Key For Real Clipping

OpenShorts needs a Google Gemini API key to choose useful viral clips from a podcast transcript.

Create `.env` from `.env.example`, then set:

```bash
GEMINI_API_KEY=your_google_gemini_api_key_here
```

Without this key, the app can still reframe a video, but it cannot intelligently choose the best 30-50 second moments.

## Run Backend

```bash
PATH="$PWD/bin:$PATH" \
MPLCONFIGDIR="$PWD/.cache/matplotlib" \
.venv/bin/uvicorn app:app --host 127.0.0.1 --port 8000
```

Open:

- ContentOps dashboard: `http://127.0.0.1:8000/`
- Local clipping UI: `http://127.0.0.1:8000/clipper`
- API docs: `http://127.0.0.1:8000/docs`

The local UI supports either a YouTube URL or a video upload. URL clipping works when
`yt-dlp` can access the video; if YouTube blocks the request, upload the video file
instead.

## Test The ContentOps App

```bash
.venv/bin/python -m py_compile app.py ops_services.py subtitles.py
.venv/bin/python -m unittest discover -s tests -v
node --check static/ops_dashboard.js
```

The original Vite/React dashboard under `dashboard/` still requires Node/npm or
Docker. This machine did not have `npm`, `npx`, `pnpm`, `yarn`, `corepack`, or
`docker` available during setup, so the production-style dashboard is currently
served as static assets from FastAPI and does not need a frontend build step.

## Run A Local Clip Job

After adding `GEMINI_API_KEY`, run:

```bash
PATH="$PWD/bin:$PATH" \
MPLCONFIGDIR="$PWD/.cache/matplotlib" \
.venv/bin/python main.py \
  -i "/Users/mac/Documents/Codex/2026-05-10/clipforge-prototype-backup-20260514/vidssave.com Creativity Is The New Oil_ How to monetize your creativity 240P.mp4" \
  -o output/podcast-test
```

## Optional Keys Later

- `FAL_KEY`: AI actor/video generation features.
- `ELEVENLABS_API_KEY`: voiceover and dubbing features.
- `UPLOAD_POST_API_KEY`: posting to social platforms.
- `CONTENTOPS_PROVIDER_MODE=mock`: keep local simulated publishing enabled.
- Instagram/Facebook Graph API tokens and business/page IDs for real posting.
- TikTok Content Posting API client credentials and access token.
- YouTube Data API OAuth client and refresh token for Shorts publishing.
- LinkedIn app credentials/access token for company or member publishing.
- X API credentials if Twitter/X posting remains in scope.
- AWS S3 keys: hosted clip backup/gallery.
- `OPENSHORTS_BGM_PATH`: custom royalty-free background music file. If unset,
  the app uses `assets/music/light_melody.wav`.

For the first milestone, only `GEMINI_API_KEY` is needed.
