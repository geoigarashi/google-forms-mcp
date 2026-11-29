# Setup Guide

This guide walks through creating Google OAuth credentials, installing `google-forms-mcp`, authorizing your Google account, and connecting the server to Antigravity or any other MCP client.

## Prerequisites

- Python 3.12 or newer
- A Google account
- Access to [Google Cloud Console](https://console.cloud.google.com/)

---

## 1. Google Cloud Console Setup

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create a project (or select an existing one).
2. Enable both required APIs under **APIs & Services > Library**:
   - **Google Forms API**
   - **Google Drive API**
3. Configure **APIs & Services > OAuth consent screen**:
   - Choose **External** (or **Internal** if you are on Google Workspace and only want users inside your organization).
   - Fill in the app name, user support email, and developer contact email.
   - Under **Scopes**, you can leave defaults or add:
     - `https://www.googleapis.com/auth/forms.body`
     - `https://www.googleapis.com/auth/forms.responses.readonly`
     - `https://www.googleapis.com/auth/drive.file`
   - If the publishing status is **Testing**, open **Audience** (or **Test users**) and add every Google account that will run `--auth` (for example, your own email and any teammate's or family member's email).
4. Create the OAuth client under **APIs & Services > Credentials > Create Credentials > OAuth client ID**:
   - Application type: **Desktop app**
   - Give it a name (for example, `google-forms-mcp`) and click **Create**.
5. Download the JSON file and save it as `secrets/credentials.json` inside your cloned repository folder.

> **Security note:** Never share or commit `secrets/credentials.json` or `secrets/token.json`. Both are excluded in `.gitignore`.

---

## 2. Installation

Clone the repository and install the package into a dedicated virtual environment.

### Windows (PowerShell)

```powershell
git clone https://github.com/geoigarashi/google-forms-mcp.git
cd google-forms-mcp
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
```

### macOS / Linux

```bash
git clone https://github.com/geoigarashi/google-forms-mcp.git
cd google-forms-mcp
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

---

## 3. Environment Configuration

By default, the server looks for `secrets/credentials.json` and writes the user token to `secrets/token.json`. You can override any setting with environment variables or a `.env` file copied from `.env.example`:

| Variable | Default | Description |
| :--- | :--- | :--- |
| `GOOGLE_MCP_CREDENTIALS_PATH` | `secrets/credentials.json` | Path to the OAuth Desktop App client JSON. |
| `GOOGLE_MCP_TOKEN_PATH` | `secrets/token.json` | Path where the authorized user token JSON is stored. |
| `GOOGLE_MCP_SCOPES` | `forms.body,forms.responses.readonly,drive.file` | Comma-separated OAuth 2.0 scopes. |
| `GOOGLE_MCP_OAUTH_PORT` | `0` | Local callback port during `--auth` (`0` picks a free port). |
| `GOOGLE_MCP_LOG_LEVEL` | `INFO` | Log level sent to `stderr` (`DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL`). |

---

## 4. One-Time Interactive Authorization

MCP `stdio` servers run without a terminal UI, so OAuth authorization must be completed once from the command line before starting your MCP client.

### Windows (PowerShell)

```powershell
.\.venv\Scripts\python.exe -m google_forms_mcp --check-config
.\.venv\Scripts\python.exe -m google_forms_mcp --auth
```

### macOS / Linux

```bash
python -m google_forms_mcp --check-config
python -m google_forms_mcp --auth
```

The `--auth` command opens your default browser. Sign in with the Google account that will own the forms, grant the requested permissions, and wait for the confirmation message. The token is saved to `GOOGLE_MCP_TOKEN_PATH` and refreshes automatically in the background on future runs.

---

## 5. Connecting to an MCP Client

### Antigravity 2.0 (Desktop App) and Antigravity CLI

Add the server to your global Antigravity config file:

- **Windows:** `C:\Users\<YourUser>\.gemini\config\mcp_config.json`
- **macOS / Linux:** `~/.gemini/config/mcp_config.json`

To scope it to a single workspace instead, place the config at `<workspace>/.agents/mcp_config.json`.

#### Example (`mcp_config.json` on Windows)

```json
{
  "mcpServers": {
    "google-forms": {
      "command": "C:\\path\\to\\google-forms-mcp\\.venv\\Scripts\\python.exe",
      "args": ["-m", "google_forms_mcp"],
      "env": {
        "GOOGLE_MCP_CREDENTIALS_PATH": "C:\\path\\to\\google-forms-mcp\\secrets\\credentials.json",
        "GOOGLE_MCP_TOKEN_PATH": "C:\\path\\to\\google-forms-mcp\\secrets\\token.json",
        "GOOGLE_MCP_LOG_LEVEL": "INFO"
      }
    }
  }
}
```

#### Example (`mcp_config.json` on macOS / Linux)

```json
{
  "mcpServers": {
    "google-forms": {
      "command": "/path/to/google-forms-mcp/.venv/bin/python",
      "args": ["-m", "google_forms_mcp"],
      "env": {
        "GOOGLE_MCP_CREDENTIALS_PATH": "/path/to/google-forms-mcp/secrets/credentials.json",
        "GOOGLE_MCP_TOKEN_PATH": "/path/to/google-forms-mcp/secrets/token.json",
        "GOOGLE_MCP_LOG_LEVEL": "INFO"
      }
    }
  }
}
```

After saving `mcp_config.json`, restart Antigravity 2.0, check **Customizations > Installed > MCP Servers** in the left sidebar, and start a new conversation.

### Other MCP Clients (Claude Desktop, Cursor)

Any client that supports standard `stdio` MCP servers uses the exact same `"mcpServers"` JSON block shown above.

---

## 6. Sharing With Another User or Machine

If someone else wants to run `google-forms-mcp` on their own computer using their own Google account:

1. Add their Google email under **APIs & Services > OAuth consent screen > Audience (Test users)** in Google Cloud Console (or have them create their own Google Cloud project).
2. Copy the repository and `secrets/credentials.json` to their machine. **Never copy your `secrets/token.json`.**
3. Have them install the package and run `--auth` on their machine to generate their own `token.json` linked to their Google account.
4. Add the `"google-forms"` block to their `mcp_config.json` using the Python and `secrets/` paths on their machine.

---

## 7. Troubleshooting

### Server does not appear in Antigravity 2.0
- Confirm you edited `~/.gemini/config/mcp_config.json` (not `~/.gemini/antigravity/mcp_config.json`).
- Validate the JSON syntax and restart Antigravity 2.0 completely.

### `AuthenticationError` when calling a tool
- Verify `GOOGLE_MCP_TOKEN_PATH` points to an existing `token.json`.
- Re-run `python -m google_forms_mcp --auth` to refresh or regenerate the token.
- If Google returns `access_denied` during `--auth`, make sure the Google account is listed under **Test users** in Google Cloud Console.

### `FormsAPIError` or `DriveAPIError` with HTTP 403
- Confirm both **Google Forms API** and **Google Drive API** are enabled in the same Google Cloud project that issued `credentials.json`.
- If you changed `GOOGLE_MCP_SCOPES`, delete `secrets/token.json` and run `--auth` again so the new scopes are granted.
