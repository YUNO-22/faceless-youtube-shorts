# Faceless YouTube Shorts

Create a narrated vertical Short from a topic, then upload it to YouTube as a **private video** so you can review it in YouTube Studio before publishing. The visuals are original, text-based cards; no stock footage or external media is downloaded.

## What the workflow does

1. You manually start **Create a Short** from the Actions tab and enter a topic and target length.
2. The OpenAI API writes a short script, creates narration, and the workflow renders a 9:16 MP4 with caption cards using FFmpeg.
3. The workflow uploads the MP4 to YouTube with `privacyStatus=private` and saves the MP4 and metadata as a downloadable Actions artifact.
4. Review the video, wording, facts, and rights in YouTube Studio. Make it public yourself only when ready.

This is not an always-on publisher. A private upload is not a literal YouTube draft status, but it stays private until you change its visibility. You must review it and publish it manually.

## Set up credentials

The workflow needs an OpenAI API key and a Google/YouTube OAuth refresh token. A ChatGPT subscription does **not** include OpenAI API usage; API billing is configured separately.

1. In GitHub, open **Settings → Secrets and variables → Actions → New repository secret** and add:
   - `OPENAI_API_KEY`
   - `YOUTUBE_CLIENT_ID`
   - `YOUTUBE_CLIENT_SECRET`
   - `YOUTUBE_REFRESH_TOKEN`
2. In Google Cloud, enable **YouTube Data API v3**, configure an OAuth client, and authorize the YouTube account with the `https://www.googleapis.com/auth/youtube.upload` scope. Create an offline refresh token for that account and store it as `YOUTUBE_REFRESH_TOKEN`. Keep the client secret and refresh token private; do not commit them.
3. Confirm the repository's Actions are enabled. The workflow runs only when manually started from the Actions tab.

Google OAuth setup varies by account and consent-screen state. Use Google's official OAuth documentation, and do not paste credentials into ChatGPT, issues, or workflow inputs.

## Create a Short

1. Open **Actions → Create a Short → Run workflow**.
2. Enter a focused topic. Choose 30, 45, or 60 seconds.
3. Start the run. The job fails explicitly if required secrets, API calls, or rendering/upload steps fail.
4. Download the `short-video` artifact for a local copy. In YouTube Studio, inspect the private upload and publish it manually if you approve it.

The generated script can contain errors. Check factual claims, titles, descriptions, music/visual rights, and YouTube policies before publishing. The starter uses generated narration and text cards, and does not add background music.

## Run locally

Requires Python 3.11+, FFmpeg (including `ffprobe`), and the same environment variables. Install packages and render without uploading:

```bash
python -m pip install -r requirements.txt
export OPENAI_API_KEY='...'
python src/create_short.py --topic 'A surprising fact about octopuses' --duration 30
```

Add `--upload` to upload the result privately. Never place secrets in source files or command history; use a local secret manager or environment configuration instead.

## ChatGPT handoff

See [`CHATGPT_INSTRUCTIONS.md`](CHATGPT_INSTRUCTIONS.md) for a reusable brief that helps ChatGPT prepare a topic and review package. The GitHub workflow itself calls the OpenAI API, not your ChatGPT web session.