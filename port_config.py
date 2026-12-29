import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


def _parse_bool(raw: str | None, default: bool = False) -> bool:
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _parse_port(raw_port: str | None, default: int = 8050) -> int:
    if not raw_port:
        return default
    port = int(raw_port)
    if not (1 <= port <= 65535):
        raise ValueError(f"PORT out of range: {port}")
    return port


def _parse_base_pathname(raw: str | None, default: str = "/") -> str:
    value = (raw or default).strip()
    if not value or value == "/":
        return "/"
    return "/" + value.strip("/") + "/"


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    debug: bool
    allow_lan: bool
    url_base_pathname: str
    spreadsheet_id: str
    credentials_path: str | None
    credentials_json: str | None
    dash_secret_key: str
    dash_user: str
    dash_password: str


def load_settings() -> Settings:
    spreadsheet_id = os.getenv("SPREADSHEET_ID", "").strip()
    if not spreadsheet_id:
        raise ValueError("Missing required SPREADSHEET_ID environment variable.")

    secret_key = os.getenv("DASH_SECRET_KEY", "").strip()
    if not secret_key:
        raise ValueError("Missing required DASH_SECRET_KEY environment variable.")

    dash_password = os.getenv("DASH_PASSWORD", "")
    if not dash_password:
        raise ValueError("Missing required DASH_PASSWORD environment variable.")

    host = os.getenv("HOST", "127.0.0.1").strip()
    allow_lan = _parse_bool(os.getenv("ALLOW_LAN"), default=False)

    if host in {"0.0.0.0", "::"} and not allow_lan:
        raise ValueError(
            "Refusing to bind to all interfaces (0.0.0.0) while ALLOW_LAN is false."
        )

    url_base_pathname = _parse_base_pathname(
        os.getenv("DASH_URL_BASE_PATHNAME"),
        default="/",
    )

    credentials_path = (os.getenv("GOOGLE_APPLICATION_CREDENTIALS") or "").strip() or None
    credentials_json = (os.getenv("GOOGLE_SHEETS_CREDS_JSON") or "").strip() or None

    return Settings(
        host=host,
        port=_parse_port(os.getenv("PORT"), default=8050),
        debug=_parse_bool(os.getenv("DASH_DEBUG"), default=False),
        allow_lan=allow_lan,
        url_base_pathname=url_base_pathname,
        spreadsheet_id=spreadsheet_id,
        credentials_path=credentials_path,
        credentials_json=credentials_json,
        dash_secret_key=secret_key,
        dash_user=os.getenv("DASH_USER", "admin").strip(),
        dash_password=dash_password,
    )


settings = load_settings()

