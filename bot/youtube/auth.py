import json
import logging
import secrets
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

from ..config import Config

log = logging.getLogger(__name__)


class AuthCodeInvalidError(Exception):
    pass


class InvalidCredentials(Exception):
    pass


class NoCredentialFile(Exception):
    pass


class GoogleAuth:
    # Required for video uploads, captions.insert and thumbnails.set.
    OAUTH_SCOPE = ["https://www.googleapis.com/auth/youtube.force-ssl"]
    API_SERVICE_NAME = "youtube"
    API_VERSION = "v3"
    AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
    TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
    _pending_flows: dict[str, tuple[int, str, Flow]] = {}

    def __init__(self, client_id: str, client_secret: str, redirect_uri: str):
        if not client_id or not client_secret:
            raise InvalidCredentials("CLIENT_ID and CLIENT_SECRET must be configured.")
        if not redirect_uri:
            raise InvalidCredentials("OAUTH_REDIRECT_URI is not configured.")
        self.client_id = client_id
        self.client_secret = client_secret
        self.redirect_uri = redirect_uri.rstrip("/")
        self.credentials: Optional[Credentials] = None

    @staticmethod
    def _fernet() -> Fernet:
        key = Config.OAUTH_ENCRYPTION_KEY
        if not key:
            raise InvalidCredentials(
                "OAUTH_ENCRYPTION_KEY is missing. Generate a Fernet key and add it to Render environment variables."
            )
        try:
            return Fernet(key.encode("ascii"))
        except Exception as exc:
            raise InvalidCredentials("OAUTH_ENCRYPTION_KEY is invalid; it must be a Fernet key.") from exc

    @classmethod
    def encrypt_credentials(cls, credentials: Credentials) -> str:
        payload = credentials.to_json().encode("utf-8")
        return cls._fernet().encrypt(payload).decode("ascii")

    @classmethod
    def decrypt_credentials(cls, encrypted: str) -> Credentials:
        try:
            raw = cls._fernet().decrypt(encrypted.encode("ascii"))
            return Credentials.from_authorized_user_info(json.loads(raw), cls.OAUTH_SCOPE)
        except InvalidToken as exc:
            raise InvalidCredentials(
                "Stored Google credentials could not be decrypted. Check that OAUTH_ENCRYPTION_KEY has not changed."
            ) from exc
        except InvalidCredentials:
            raise
        except Exception as exc:
            raise InvalidCredentials(f"Stored Google credentials are invalid: {exc}") from exc

    def _new_flow(self) -> Flow:
        return Flow.from_client_config(
            {"web": {"client_id": self.client_id, "client_secret": self.client_secret,
                     "auth_uri": self.AUTH_ENDPOINT, "token_uri": self.TOKEN_ENDPOINT,
                     "redirect_uris": [self.redirect_uri]}},
            scopes=self.OAUTH_SCOPE,
        )

    def GetAuthUrl(self, telegram_user_id: int, account_name: str = "default") -> str:
        flow = self._new_flow()
        flow.redirect_uri = self.redirect_uri
        authorization_url, state = flow.authorization_url(
            access_type="offline", include_granted_scopes="true", prompt="consent",
            state=secrets.token_urlsafe(32),
        )
        self._pending_flows[state] = (int(telegram_user_id), str(account_name or "default").strip().lower()[:32], flow)
        return authorization_url

    @classmethod
    def complete_callback(cls, code: str, state: str):
        item = cls._pending_flows.pop(state, None)
        if not item:
            raise AuthCodeInvalidError("The authorization session expired. Please run /login again.")
        telegram_user_id, account_name, flow = item
        try:
            flow.fetch_token(code=code)
        except Exception as exc:
            raise AuthCodeInvalidError("Google OAuth token exchange failed.") from exc
        credentials = flow.credentials
        if not credentials or not credentials.refresh_token:
            raise InvalidCredentials(
                "Google did not return a refresh token. Revoke this app's access in Google Account settings and run /login again."
            )
        return telegram_user_id, account_name, credentials

    def load_credentials(self, encrypted: str) -> None:
        self.credentials = self.decrypt_credentials(encrypted)

    def authorize(self):
        if not self.credentials:
            raise InvalidCredentials("No OAuth credentials loaded. Use /login first.")
        if self.credentials.expired:
            if not self.credentials.refresh_token:
                raise InvalidCredentials("OAuth credentials expired and no refresh token is available. Run /login again.")
            try:
                self.credentials.refresh(Request())
            except Exception as exc:
                raise InvalidCredentials("Google authorization expired or was revoked. Please run /login again.") from exc
        return build(self.API_SERVICE_NAME, self.API_VERSION,
                     credentials=self.credentials, cache_discovery=False)
