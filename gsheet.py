import io
import json
import keyword
import os
import re
from typing import Union

import gspread
import pandas as pd
from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from port_config import settings

# Read-only scopes for both Google Sheets and Google Drive (needed for .xlsx / .csv)
READONLY_SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets.readonly",
    "https://www.googleapis.com/auth/drive.readonly",
]

# Google Drive MIME types we support
GOOGLE_SHEET_MIME = "application/vnd.google-apps.spreadsheet"
EXCEL_MIMES = {
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",  # .xlsx
    "application/vnd.ms-excel",  # .xls
}
CSV_MIMES = {"text/csv", "application/csv"}


def _get_credentials() -> Credentials:
    """Load service account credentials from env JSON string or file path."""
    if settings.credentials_json:
        info = json.loads(settings.credentials_json)
        return Credentials.from_service_account_info(info, scopes=READONLY_SCOPES)
    if settings.credentials_path and os.path.exists(settings.credentials_path):
        return Credentials.from_service_account_file(
            settings.credentials_path, scopes=READONLY_SCOPES
        )
    raise ValueError(
        "Provide GOOGLE_SHEETS_CREDS_JSON or a valid GOOGLE_APPLICATION_CREDENTIALS path."
    )


def get_sheets_client() -> gspread.Client:
    """Return an authorized gspread client for native Google Sheets."""
    return gspread.authorize(_get_credentials())


def get_drive_service():
    """Return an authorized Google Drive v3 service client."""
    return build("drive", "v3", credentials=_get_credentials())


def _get_file_metadata(file_id: str) -> dict:
    """Fetch file name and MIME type from Google Drive."""
    drive = get_drive_service()
    return drive.files().get(fileId=file_id, fields="id, name, mimeType").execute()


def _download_drive_bytes(file_id: str) -> bytes:
    """Download raw bytes for a non-Google-native file (Excel or CSV)."""
    drive = get_drive_service()
    return drive.files().get_media(fileId=file_id).execute()


def _sanitize_var_name(name: str, used: set[str]) -> str:
    """Convert a sheet name into a unique, valid Python variable name."""
    cleaned = re.sub(r"\W|^(?=\d)", "_", name).strip("_") or "Sheet"
    if keyword.iskeyword(cleaned):
        cleaned = f"{cleaned}_sheet"
    candidate = cleaned
    counter = 2
    while candidate in used:
        candidate = f"{cleaned}_{counter}"
        counter += 1
    used.add(candidate)
    return candidate


def list_sheets(spreadsheet_id: str | None = None) -> list[str]:
    """
    List all available tab/sheet names inside the file.
    Useful hint helper before calling fetch_sheet_df(worksheet_name=...).
    """
    target_id = spreadsheet_id or settings.spreadsheet_id
    meta = _get_file_metadata(target_id)
    mime = meta["mimeType"]
    name = meta.get("name", "")

    if mime == GOOGLE_SHEET_MIME:
        client = get_sheets_client()
        spreadsheet = client.open_by_key(target_id)
        return [ws.title for ws in spreadsheet.worksheets()]

    if mime in EXCEL_MIMES or name.lower().endswith((".xlsx", ".xls")):
        content = _download_drive_bytes(target_id)
        excel = pd.ExcelFile(io.BytesIO(content))
        return excel.sheet_names

    if mime in CSV_MIMES or name.lower().endswith(".csv"):
        # CSV files have only a single sheet
        return [os.path.splitext(name)[0] or "Sheet1"]

    raise ValueError(
        f"Unsupported file type: {mime!r} ({name}). "
        "Supported formats: Google Sheets, Excel (.xlsx/.xls), and CSV."
    )


def fetch_sheet_df(
    spreadsheet_id: str | None = None,
    worksheet_name: str | None = None,
    all_sheets: bool = False,
) -> Union[pd.DataFrame, dict[str, pd.DataFrame]]:
    """
    Fetch data from a Google Sheet, Excel file (.xlsx/.xls), or CSV in Google Drive.

    Parameters
    ----------
    spreadsheet_id : str | None
        Drive file ID (defaults to settings.spreadsheet_id).
    worksheet_name : str | None
        Name of the specific tab to load. If None and all_sheets=False, loads the first tab.
        Ignored for CSV files.
    all_sheets : bool
        If True, returns a dict mapping {sheet_name: DataFrame} for every tab in the file.
        If False, returns a single pandas DataFrame.

    Hints
    -----
    - Call list_sheets(spreadsheet_id) first if you aren't sure of the exact tab names.
    - Make sure the file is shared with your service account's client_email (Viewer access).
    """
    target_id = spreadsheet_id or settings.spreadsheet_id
    meta = _get_file_metadata(target_id)
    mime = meta["mimeType"]
    name = meta.get("name", "")

    # 1. Native Google Sheet
    if mime == GOOGLE_SHEET_MIME:
        client = get_sheets_client()
        spreadsheet = client.open_by_key(target_id)

        if all_sheets:
            return {
                ws.title: pd.DataFrame(ws.get_all_records())
                for ws in spreadsheet.worksheets()
            }

        if worksheet_name:
            try:
                worksheet = spreadsheet.worksheet(worksheet_name)
            except gspread.WorksheetNotFound:
                available = [ws.title for ws in spreadsheet.worksheets()]
                raise ValueError(
                    f"Sheet {worksheet_name!r} not found. Available sheets: {available}"
                )
        else:
            worksheet = spreadsheet.sheet1

        return pd.DataFrame(worksheet.get_all_records())

    # 2. Excel file (.xlsx / .xls) stored in Drive
    if mime in EXCEL_MIMES or name.lower().endswith((".xlsx", ".xls")):
        content = _download_drive_bytes(target_id)
        buffer = io.BytesIO(content)

        if all_sheets:
            return pd.read_excel(buffer, sheet_name=None)

        if worksheet_name:
            try:
                return pd.read_excel(buffer, sheet_name=worksheet_name)
            except ValueError:
                available = pd.ExcelFile(io.BytesIO(content)).sheet_names
                raise ValueError(
                    f"Sheet {worksheet_name!r} not found. Available sheets: {available}"
                )

        # Default: first sheet
        return pd.read_excel(buffer, sheet_name=0)

    # 3. CSV file stored in Drive
    if mime in CSV_MIMES or name.lower().endswith(".csv"):
        content = _download_drive_bytes(target_id)
        df = pd.read_csv(io.BytesIO(content))

        if all_sheets:
            sheet_label = os.path.splitext(name)[0] or "Sheet1"
            return {sheet_label: df}

        return df

    raise ValueError(
        f"Unsupported file type: {mime!r} ({name}). "
        "Supported formats: Google Sheets, Excel (.xlsx/.xls), and CSV."
    )


def load_sheets_as_dfs(
    spreadsheet_id: str | None = None,
    target_namespace: dict | None = None,
) -> dict[str, pd.DataFrame]:
    """
    Fetch every tab in the file and bind each DataFrame to a variable
    named after the sheet inside `target_namespace` (defaults to module globals).

    Returns a mapping of {variable_name: DataFrame}.
    """
    namespace = target_namespace if target_namespace is not None else globals()
    raw_dfs = fetch_sheet_df(spreadsheet_id=spreadsheet_id, all_sheets=True)

    used_names = set(namespace.keys())
    bound_dfs: dict[str, pd.DataFrame] = {}

    for sheet_name, df in raw_dfs.items():
        var_name = _sanitize_var_name(sheet_name, used_names)
        namespace[var_name] = df
        bound_dfs[var_name] = df

    return bound_dfs


if __name__ == "__main__":
    sheets = list_sheets()
    print("Available sheets:", sheets)

    dfs_by_name = load_sheets_as_dfs()
    print("Created DataFrame variables:", list(dfs_by_name.keys()))

    for var_name, df in dfs_by_name.items():
        print(f"\n--- {var_name} ({df.shape[0]} rows x {df.shape[1]} cols) ---")
        print(df.head())
