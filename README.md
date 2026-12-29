# researchdep_dash


Dash Google Sheets Dashboard

Environment & Secrets Setup

This project uses environment variables for Google Sheets authentication, session signing, and dashboard login credentials. Local secret files are ignored by Git.

1. Ensure Secrets Are Ignored

Add the following entries to .gitignore before creating local secret files:

.env
.env.*
!.env.example
secrets/*.json

2. Create .env.example (Safe to Commit)

Add a placeholder template to version control so contributors know which variables are required without exposing values:

GOOGLE_APPLICATION_CREDENTIALS=secrets/service_account.json
# Optional alternative for platforms where mounting a JSON file is inconvenient:
# GOOGLE_SHEETS_CREDS_JSON=
SPREADSHEET_ID=
DASH_SECRET_KEY=
DASH_USER=admin
DASH_PASSWORD=

3. Add Google Service Account Credentials

Download your service account JSON key from Google Cloud Console and place it at secrets/service_account.json.

Open the file, copy its client_email, and share your Google Sheet with that address (Viewer for read-only, Editor if the app writes back).

4. Create .env (Never Commit)

Copy .env.example to .env and generate a strong DASH_SECRET_KEY locally:

cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(32))"

On Windows (PowerShell):

Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(32))"

Update .env with your local values:

GOOGLE_APPLICATION_CREDENTIALS=secrets/service_account.json
SPREADSHEET_ID=1AbCDefGhIJklMnOPqRsTUVwXyZ
DASH_SECRET_KEY=paste_the_token_urlsafe_output_here
DASH_USER=admin
DASH_PASSWORD=use_a_strong_password_here

5. Load Variables in the App

Install python-dotenv (if not already in your dependencies) and load .env at startup:

import os
from dotenv import load_dotenv

load_dotenv()

google_creds_path = os.environ["GOOGLE_APPLICATION_CREDENTIALS"]
spreadsheet_id = os.environ["SPREADSHEET_ID"]
dash_secret_key = os.environ["DASH_SECRET_KEY"]
dash_user = os.environ["DASH_USER"]
dash_password = os.environ["DASH_PASSWORD"]

6. Verify Before Pushing

Confirm .env and credential files are ignored:

git status
git check-ignore -v .env secrets/service_account.json