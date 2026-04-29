Deepseek local proxy (OpenAI-compatible)

Purpose
- Provide a local OpenAI-compatible HTTP proxy so VS Code chat extensions that accept a custom OpenAI endpoint can use Deepseek behind it.

Quick start
1. Set your Deepseek API key and endpoint (examples for PowerShell):

```powershell
# set for current session only (preferred for safety)
$env:DEEPSEEK_API_KEY = '<YOUR_DEEPSEEK_KEY>'
$env:DEEPSEEK_API_URL = 'https://api.deepseek.example/v1/chat/completions'
# optional: change port
$env:PORT = '3000'
```

Or persistently (Windows):

```powershell
setx DEEPSEEK_API_KEY "<YOUR_DEEPSEEK_KEY>"
setx DEEPSEEK_API_URL "https://api.deepseek.example/v1/chat/completions"
setx PORT "3000"
```

2. Start the proxy

```powershell
cd tools\deepseek-proxy
node index.js
```

3. Test health

```powershell
Invoke-RestMethod http://localhost:3000/health
```

4. Configure a VS Code chat extension to use your local proxy as the OpenAI base URL (examples vary by extension). Typical steps:
- Set the extension's API base URL to `http://localhost:3000` (or include `/v1` if required).
- Point the extension's API key setting to the same Deepseek key (or let it read `DEEPSEEK_API_KEY`).

Notes
- Do NOT commit your real API key. Use `.env` or environment variables.
- GitHub Copilot Chat (official extension) does not expose a per-user custom OpenAI base URL; to integrate Copilot Chat you need an organization-level custom agent. This proxy is for local testing and for third-party VS Code chat extensions that allow a custom OpenAI endpoint.
