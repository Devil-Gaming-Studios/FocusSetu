"""Optional Redis read-through shared snapshots; no account IDs or auth tokens."""
import json
from community import call
import supabase_store
KEY="focussetu:v3:community-cache"
TTL=8

def read(db=call):
    if not supabase_store.configured():return None
    try:
        raw=db("GET",KEY)
        if raw:
            result=json.loads(raw)
            if isinstance(result,dict) and isinstance(result.get("players"),list) and isinstance(result.get("posts"),list):return result
    except (RuntimeError,ValueError,TypeError):pass
    return None

def write(result,db=call):
    if not supabase_store.configured():return
    try:db("SET",KEY,json.dumps({"players":result["players"],"posts":result["posts"]}),"EX",TTL)
    except (RuntimeError,ValueError,TypeError,KeyError):pass

def invalidate(db=call):
    try:db("DEL",KEY)
    except RuntimeError:pass
