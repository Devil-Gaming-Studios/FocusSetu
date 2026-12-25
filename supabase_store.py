"""Server-only Supabase PostgREST transport for restricted FocusSetu RPCs."""
import json
import os
import urllib.error
import urllib.request
from urllib.parse import urlsplit

def settings():
    return (os.getenv("SUPABASE_URL","").strip(),
            (os.getenv("SUPABASE_SECRET_KEY") or os.getenv("SUPABASE_SERVICE_ROLE_KEY","")).strip())

def configured():
    return any(settings())

def rpc(name, payload):
    url,key=settings()
    parts=urlsplit(url)
    if (parts.scheme!="https" or not parts.hostname or not parts.hostname.endswith(".supabase.co")
            or parts.username or parts.password or parts.port or parts.path not in ("","/")
            or parts.query or parts.fragment or not key):
        raise RuntimeError("Shared Supabase database configuration is incomplete.")
    # New secret keys are NOT JWTs: use apikey only. Legacy service_role JWT
    # also uses the Bearer header. Never forward browser authorization.
    headers={"Content-Type":"application/json","apikey":key,"Accept":"application/json"}
    if key.startswith("eyJ"): headers["Authorization"]="Bearer "+key
    elif not key.startswith("sb_secret_"): raise RuntimeError("Shared Supabase database configuration is invalid.")
    if name not in ("focussetu_snapshot","focussetu_mutate","focussetu_reserve_ai"):
        raise RuntimeError("Unknown database operation.")
    req=urllib.request.Request(url.rstrip("/")+"/rest/v1/rpc/"+name,data=json.dumps(payload).encode(),headers=headers,method="POST")
    try:
        with urllib.request.urlopen(req,timeout=8) as response:
            return json.loads(response.read(500000))
    except (urllib.error.URLError,TimeoutError,ValueError,TypeError):
        # Do not expose database response bodies, internal errors or headers.
        raise RuntimeError("Shared Supabase database temporarily unavailable.") from None
