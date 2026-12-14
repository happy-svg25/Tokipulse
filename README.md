# TokiPulse (new version)

Static app plus a daily collector. No server, database, password or AI key.

## Put it online (about 10 minutes)
1. On github.com create a **public** repository named `tokipulse`.
2. Unzip, then upload everything inside the `tokipulse` folder, including `.github` (Add file → Upload files).
   If `.github` does not upload: Add file → Create new file, name it `.github/workflows/update.yml`, paste the content.
3. Settings → Pages → Source: **GitHub Actions**.
4. Settings → Actions → General → Workflow permissions: **Read and write permissions**.
5. Actions → "Update and publish TokiPulse" → **Run workflow**.
6. The address appears under Settings → Pages. It then updates three times a day.

## Check after the first run
Open the Sources tab. Each source shows "ok" or "failed". Several feeds are new and were not testable
before publishing; fix or delete the failed ones in `config.json`.

## Good to know
- The repository and site are public: the client list and opportunities are visible to anyone who finds them.
- Listening-session notes stay in each user's browser. Use Export / Import to share them.
- Watchlist and "Not relevant" marks are also per browser.
- Matching uses keywords, not AI. Check items marked "Auto-matched".
- Tenders come from the official Open Data Euskadi list (last 90 days, open only). Always check the notice itself.
- GitHub pauses scheduled runs after 60 days with no repository activity.

## Listening sessions and AI
New session → upload a Word, PDF or text file (or paste notes) → Save → analyse.
- Free: "Copy for an AI assistant", paste into any assistant, paste its answer back.
- One click: add an Anthropic API key (paid). It is stored in your browser only, never in GitHub.
Remove people's names before analysing: the notes are sent to the AI service. Check the client agrees.
