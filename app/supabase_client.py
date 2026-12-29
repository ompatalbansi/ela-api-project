import os
import threading

from dotenv import load_dotenv
from supabase import Client, create_client


load_dotenv()


class SupabaseConfigurationError(RuntimeError):
    pass


_SUPABASE_LOCK = threading.Lock()
_SUPABASE_CLIENT: Client | None = None


def get_supabase_client() -> Client:
    global _SUPABASE_CLIENT

    if _SUPABASE_CLIENT is not None:
        return _SUPABASE_CLIENT

    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise SupabaseConfigurationError(
            "Set SUPABASE_URL and SUPABASE_SECRET_KEY "
            "(or SUPABASE_SERVICE_ROLE_KEY)."
        )

    with _SUPABASE_LOCK:
        if _SUPABASE_CLIENT is None:
            _SUPABASE_CLIENT = create_client(url, key)

    return _SUPABASE_CLIENT
