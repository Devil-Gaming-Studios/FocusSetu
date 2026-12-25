"""Durable, opt-in community using server-only Upstash Redis REST credentials."""
import hashlib,json,os,re,time,uuid,urllib.request,urllib.error
import supabase_store
PREFIX="focussetu:v2:"
RANK=PREFIX+"rank"
PLAYERS=PREFIX+"players"
FEED=PREFIX+"feed"
def call(*parts):
    url=os.environ.get("UPSTASH_REDIS_REST_URL") or os.environ.get("KV_REST_API_URL","")
    token=os.environ.get("UPSTASH_REDIS_REST_TOKEN") or os.environ.get("KV_REST_API_TOKEN","")
    if not url or not token: raise RuntimeError("Shared database is not configured. Local quests and timer still work.")
    if not url.startswith("https://"): raise RuntimeError("Shared database connection is invalid.")
    req=urllib.request.Request(url.rstrip("/"),data=json.dumps(parts).encode(),headers={"Content-Type":"application/json","Authorization":"Bearer "+token})
    try:
        with urllib.request.urlopen(req,timeout=8) as response: result=json.loads(response.read(500000))
        if "error" in result: raise RuntimeError("Database temporarily unavailable.")
        return result.get("result")
    except (ValueError,urllib.error.URLError,TimeoutError): raise RuntimeError("Shared database temporarily unavailable.") from None

def identity(token):
    if not isinstance(token,str) or not re.fullmatch(r"[a-f0-9]{64}",token):raise ValueError("Invalid browser player credential.")
    return hashlib.sha256(("owner:"+token).encode()).hexdigest(),hashlib.sha256(("public:"+token).encode()).hexdigest()[:24]

def validate_stats(data,public):
    nickname=data.get("nickname","")
    if not isinstance(nickname,str) or not re.fullmatch(r"[\w .-]{1,24}",nickname.strip(),flags=re.UNICODE):raise ValueError("Nickname: 1–24 letters, digits, spaces, dots, hyphens or underscores.")
    nickname=nickname.strip()
    mins=data.get("minutes")
    goals=data.get("goals")
    if type(mins) is not int or not 0<=mins<=525600 or type(goals) is not int or not 0<=goals<=30:raise ValueError("Invalid recorded focus minutes or goal count.")
    return {"playerId":public,"nickname":nickname,"minutes":mins,"goals":goals,"xp":goals*50,"level":1+goals//4}

def snapshot(db):
    ids=db("ZREVRANGE",RANK,0,49) or []
    entries=db("HMGET",PLAYERS,*ids) if ids else []
    players=[json.loads(x) for x in entries or [] if x]
    posts=[]
    for post_id in db("ZREVRANGE",FEED,0,19) or []:
        payload=db("GET",PREFIX+"post:"+post_id)
        if payload:
            p=json.loads(payload);p.pop("owner",None);posts.append(p)
    return {"players":players,"posts":posts}

def supabase_community(data=None,rpc=supabase_store.rpc):
    if data is None:
        return rpc("focussetu_snapshot",{})
    if not isinstance(data,dict):raise ValueError("Expected an object.")
    action=data.get("action")
    if action not in ("publish","remove","post","removePost"):raise ValueError("Unknown community action.")
    owner,public=identity(data.get("token"))
    stats={"nickname":None,"minutes":None,"goals":None}
    status=None;post_id=None
    if action in ("publish","post"):
        stats=validate_stats(data,public)
    if action=="post":
        status=data.get("status","")
        if not isinstance(status,str) or len(status)>160:raise ValueError("Status is limited to 160 characters.")
        status=status.strip()
        if any(ord(c)<32 for c in status):raise ValueError("Status may not contain control characters.")
        post_id=uuid.uuid4().hex
    elif action=="removePost":
        post_id=data.get("postId")
        if not isinstance(post_id,str) or not re.fullmatch(r"[a-f0-9]{32}",post_id):raise ValueError("Invalid post.")
    result=rpc("focussetu_mutate",{"p_action":action,"p_owner":owner,"p_player":public,
        "p_nickname":stats["nickname"],"p_minutes":stats["minutes"],"p_goals":stats["goals"],
        "p_status":status,"p_post":post_id})
    if not isinstance(result,dict):raise RuntimeError("Unexpected database response.")
    if "error" in result:raise ValueError(result["error"])
    return result

def community(data=None,db=call):
    if db is call and supabase_store.configured():return supabase_community(data)
    if data is None:return snapshot(db)
    if not isinstance(data,dict):raise ValueError("Expected an object.")
    action=data.get("action")
    if action not in ("publish","remove","post","removePost"):raise ValueError("Unknown community action.")
    owner,public=identity(data.get("token"))
    # Credential-only authorization; server stores a digest, never the token.
    if action in ("publish","post"):
        stats=validate_stats(data,public)
        if action=="post":
            status=data.get("status","")
            if not isinstance(status,str) or len(status)>160:raise ValueError("Status is limited to 160 characters.")
            status=status.strip()
            if any(ord(c)<32 for c in status):raise ValueError("Status may not contain control characters.")
        if not db("SET",PREFIX+"rate:"+owner,"1","NX","EX",5):raise ValueError("Please wait five seconds between updates.")
        if action=="publish":
            db("HSET",PLAYERS,public,json.dumps(stats,ensure_ascii=False))
            db("ZADD",RANK,stats["minutes"]*100+stats["goals"],public)
        else:
            if (db("SCARD",PREFIX+"owned:"+owner) or 0)>=50:raise ValueError("You can keep up to 50 posts. Delete an older post first.")
            post_id=uuid.uuid4().hex
            p={**stats,"postId":post_id,"owner":owner,"status":status,"timestamp":int(time.time())}
            db("SET",PREFIX+"post:"+post_id,json.dumps(p,ensure_ascii=False),"EX",2592000)
            db("ZADD",FEED,time.time(),post_id)
            db("SADD",PREFIX+"owned:"+owner,post_id)
            db("EXPIRE",PREFIX+"owned:"+owner,2592000)
            # Feed index bounded to 200 latest records; post content expires in 30 days.
            db("ZREMRANGEBYRANK",FEED,0,-201)
    elif action=="remove":
        db("HDEL",PLAYERS,public)
        db("ZREM",RANK,public)
        for post_id in db("SMEMBERS",PREFIX+"owned:"+owner) or []:
            db("DEL",PREFIX+"post:"+post_id)
            db("ZREM",FEED,post_id)
        db("DEL",PREFIX+"owned:"+owner)
    else:
        post_id=data.get("postId")
        if not isinstance(post_id,str) or not re.fullmatch(r"[a-f0-9]{32}",post_id):raise ValueError("Invalid post.")
        record=db("GET",PREFIX+"post:"+post_id)
        if not record or json.loads(record).get("owner")!=owner:raise ValueError("Post not found or not owned by this browser.")
        db("DEL",PREFIX+"post:"+post_id);db("ZREM",FEED,post_id);db("SREM",PREFIX+"owned:"+owner,post_id)
    return {**snapshot(db),"playerId":public}
