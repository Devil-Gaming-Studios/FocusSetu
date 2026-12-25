"""Small privacy-preserving budget guard for public shared Sarvam credits."""
import hashlib,hmac,ipaddress,os,threading,time
from community import call,PREFIX
import supabase_store
class QuotaExceeded(Exception): pass
LOCK=threading.Lock()
memory={}
SCRIPT="""local g=tonumber(redis.call('GET',KEYS[1]) or '0')
local c=tonumber(redis.call('GET',KEYS[2]) or '0')
if g>=tonumber(ARGV[1]) or c>=tonumber(ARGV[2]) or redis.call('EXISTS',KEYS[3])==1 then return 0 end
redis.call('INCR',KEYS[1]); redis.call('EXPIRE',KEYS[1],86400)
redis.call('INCR',KEYS[2]); redis.call('EXPIRE',KEYS[2],86400)
redis.call('SET',KEYS[3],'1','EX',20)
return 1"""
def client_digest(ip,key):
    try: client=str(ipaddress.ip_address(str(ip).split(",")[0].strip()))
    except ValueError: client="unknown"
    return hmac.new(key.encode(),client.encode(),hashlib.sha256).hexdigest()[:32]
def reserve(ip,key,now=None,db=call):
    now=time.time() if now is None else now
    day=int(now//86400)
    ident=client_digest(ip,key)
    g=PREFIX+"ai:global:"+str(day);c=PREFIX+"ai:client:"+str(day)+":"+ident;s=PREFIX+"ai:gap:"+ident
    if db is call and supabase_store.configured():
        if supabase_store.rpc("focussetu_reserve_ai",{"p_client":ident}) is not True:raise QuotaExceeded("Shared AI limit reached. Wait 20 seconds or try tomorrow; manual quests still work.")
        return
    configured=bool((os.getenv("UPSTASH_REDIS_REST_URL") or os.getenv("KV_REST_API_URL")) and (os.getenv("UPSTASH_REDIS_REST_TOKEN") or os.getenv("KV_REST_API_TOKEN")))
    if configured:
        # Atomically reserve before calling the model. Fail closed if Redis fails.
        if db("EVAL",SCRIPT,3,g,c,s,30,5)!=1:raise QuotaExceeded("Shared AI limit reached. Wait 20 seconds or try tomorrow; manual quests still work.")
        return
    # Local development or unconfigured DB: strictly bounded per instance,
    # not a global cap across serverless cold starts.
    with LOCK:
        for k,(_,expiry) in list(memory.items()):
            if expiry<=now: memory.pop(k,None)
        gv=memory.get(g,(0,0))[0];cv=memory.get(c,(0,0))[0]
        if gv>=8 or cv>=2 or s in memory:raise QuotaExceeded("Temporary shared AI limit reached. Try later or add quests manually.")
        memory[g]=(gv+1,(day+1)*86400);memory[c]=(cv+1,(day+1)*86400);memory[s]=(1,now+20)
