"""Supabase Auth via server-only transport. Browser receives HttpOnly cookies only."""
import base64, hashlib, json, os, re, threading, time, urllib.error, urllib.request, uuid
from collections import OrderedDict
from http.cookies import SimpleCookie
from urllib.parse import urlsplit, urlencode

class AuthError(Exception): pass
class AuthUnavailable(Exception): pass
CACHE=OrderedDict()
LOCK=threading.Lock()
MAX_CACHE=256
CACHE_TTL=20
RESEND=OrderedDict()
RESEND_TTL=60

def settings():
    url=os.getenv("SUPABASE_URL","").strip().rstrip("/")
    key=(os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv("SUPABASE_ANON_KEY") or "").strip()
    return url,key

def confirmation_enabled():return os.getenv("FOCUSSETU_REQUIRE_EMAIL_CONFIRMATION","0")=="1"

def github_enabled():return os.getenv("FOCUSSETU_GITHUB_OAUTH","")=="1"

def otp_enabled():return confirmation_enabled() and os.getenv("FOCUSSETU_OTP_CONFIRMATION","")=="1"

def configured():
    url,key=settings()
    try: parts=urlsplit(url)
    except ValueError: return False
    return bool(parts.scheme=="https" and parts.hostname and parts.hostname.endswith(".supabase.co") and not parts.username and not parts.password and not parts.port and not parts.path and not parts.query and not parts.fragment and (key.startswith("sb_publishable_") or key.startswith("eyJ")))

def site_origin(headers=None):
    val=os.getenv("FOCUSSETU_ORIGIN") or ("https://focussetu.vercel.app" if os.getenv("VERCEL") else "http://"+(headers.get("Host","127.0.0.1:8000") if headers else "127.0.0.1:8000"))
    return val.rstrip("/")

def valid_origin(headers):
    return headers.get("Origin")==site_origin(headers) and headers.get("Sec-Fetch-Site","same-origin") in ("same-origin","none")

def request(path, payload=None, access=None, method=None):
    if not configured(): raise AuthUnavailable("Sign-in service is not configured yet.")
    url,key=settings()
    headers={"apikey":key,"Accept":"application/json","Content-Type":"application/json"}
    if access: headers["Authorization"]="Bearer "+access
    elif key.startswith("eyJ"): headers["Authorization"]="Bearer "+key
    req=urllib.request.Request(url+"/auth/v1/"+path,data=json.dumps(payload).encode() if payload is not None else None,headers=headers,method=method)
    try:
        with urllib.request.urlopen(req,timeout=10) as r:
            body=r.read(100000)
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as ex:
        try: code=json.loads(ex.read(4096)).get("error_code","")
        except (ValueError,TypeError):code=""
        if code=="email_not_confirmed":raise AuthError("Email not confirmed. Open the confirmation instructions from your latest email, or request a new message." if confirmation_enabled() else "This existing account is awaiting confirmation. Ask the project owner to recover it without changing your password or data.") from None
        if ex.code==429 or code in ("over_email_send_rate_limit","over_request_rate_limit"):raise AuthError("Email or request limit reached. Wait before trying again; repeated requests may extend the wait.") from None
        if path.startswith("verify") and ex.code in (400,401,403,422):raise AuthError("Verification code is invalid or expired. Check the latest email, or request a new code.") from None
        if path.startswith("token?grant_type=password") and ex.code in (400,401,403,422):raise AuthError("Email or password is incorrect. Check both, or use Forgot password.") from None
        if path.startswith("signup") and ex.code in (400,401,403,422):raise AuthError("Could not create account. If you already registered, sign in or use Forgot password; otherwise check your email and password.") from None
        if path=="user" and method=="PUT" and ex.code in (400,401,403,422):raise AuthError("Password could not be updated. Choose a different strong password or request a fresh reset link.") from None
        if ex.code in (400,401,403,422):raise AuthError("Unable to complete this request. Try again or contact support.") from None
        raise AuthUnavailable("Sign-in service temporarily unavailable.") from None
    except (ValueError,TimeoutError,urllib.error.URLError):
        raise AuthUnavailable("Sign-in service temporarily unavailable.") from None

def email_address(payload):
    email=payload.get("email")
    if not isinstance(email,str) or not 3<=len(email)<=254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email):raise ValueError("Enter a valid email address.")
    return email.strip().lower()

def credentials(payload):
    email=email_address(payload);password=payload.get("password")
    if not isinstance(password,str) or not 8<=len(password)<=128:raise ValueError("Password must be 8–128 characters.")
    return {"email":email,"password":password}

def throttle_email(email):
    key=digest(email);now=time.monotonic()
    with LOCK:
        if RESEND.get(key,0)>now:raise AuthError("Please wait at least 60 seconds before requesting another email.")
        RESEND[key]=now+RESEND_TTL;RESEND.move_to_end(key)
        while len(RESEND)>MAX_CACHE:RESEND.popitem(last=False)

def digest(token):return hashlib.sha256(token.encode()).hexdigest()
def user_token(uid):return digest("focussetu-account-v1:"+str(uuid.UUID(uid)))
def public_id(uid):return digest("public:"+user_token(uid))[:24]

def claims(token):
    if not isinstance(token,str) or not 20<=len(token)<=3800 or token.count(".")!=2:raise AuthError("Sign in to continue.")
    try:
        segment=token.split(".")[1]
        data=json.loads(base64.urlsafe_b64decode(segment+"="*(-len(segment)%4)))
        exp=data["exp"];uid=str(uuid.UUID(data["sub"]))
        if type(exp) not in (int,float) or exp<=time.time():raise ValueError()
        return uid,exp
    except (ValueError,KeyError,TypeError,UnicodeError,AttributeError):raise AuthError("Your session expired. Sign in again.") from None

def verify(access, fresh=False):
    uid,exp=claims(access);key=digest(access);now=time.time()
    # Unverified JWT contents only used for expiry precheck; every cache entry
    # originally came from an Auth-server-verified token.
    if not fresh:
        with LOCK:
            cached=CACHE.get(key)
            if cached and cached[1]>now and cached[0]==uid:
                CACHE.move_to_end(key);return uid
            CACHE.pop(key,None)
    user=request("user",access=access)
    if user.get("id")!=uid or not user.get("email_confirmed_at"):raise AuthError("Verify your email and sign in.")
    with LOCK:
        CACHE[key]=(uid,min(exp,now+CACHE_TTL));CACHE.move_to_end(key)
        while len(CACHE)>MAX_CACHE:CACHE.popitem(last=False)
    return uid

def forget(access):
    if access:
        with LOCK:CACHE.pop(digest(access),None)

def cookie_names():
    prefix="__Host-" if os.getenv("VERCEL") or os.getenv("FOCUSSETU_ORIGIN","").startswith("https://") else ""
    return prefix+"fs-access",prefix+"fs-refresh"

def cookies(headers):
    names=cookie_names()
    try:
        parsed=SimpleCookie();parsed.load(headers.get("Cookie",""))
        return tuple(parsed[n].value if n in parsed else "" for n in names)
    except (ValueError,TypeError):return "",""

def cookie_headers(access="",refresh="",ttl=0):
    result=[];secure="; Secure" if cookie_names()[0].startswith("__Host-") else ""
    for name,value,age in zip(cookie_names(),(access,refresh),(ttl,2592000 if refresh else 0)):
        if value and not re.fullmatch(r"[A-Za-z0-9_.~-]{1,3800}",value):raise AuthUnavailable("Invalid sign-in session.")
        result.append(("Set-Cookie",f"{name}={value}; Path=/; HttpOnly; SameSite=Lax; Max-Age={max(0,int(age))}"+secure))
    return result

def session_result(data):
    access=data.get("access_token");refresh=data.get("refresh_token")
    if not access or not refresh:raise AuthError("Verify your email and then sign in.")
    uid=verify(access,fresh=True);_,exp=claims(access)
    return {"authenticated":True,"playerId":public_id(uid)},cookie_headers(access,refresh,min(3600,exp-time.time()))

def oauth_cookie(value="",age=0):
    secure="; Secure" if cookie_names()[0].startswith("__Host-") else ""
    name=("__Host-" if secure else "")+"fs-pkce"
    return ("Set-Cookie",f"{name}={value}; Path=/; HttpOnly; SameSite=Lax; Max-Age={age}"+secure)

def oauth_start(headers):
    if not github_enabled() or not configured():raise AuthUnavailable("GitHub login is not configured.")
    import secrets
    verifier=secrets.token_urlsafe(48)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    url,_=settings()
    query=urlencode({"provider":"github","redirect_to":site_origin(headers)+"/api/oauth-callback","code_challenge":challenge,"code_challenge_method":"s256","scopes":"read:user user:email"})
    return {"redirect":url+"/auth/v1/authorize?"+query},[oauth_cookie(verifier,600)]

def oauth_callback(code,headers):
    if not github_enabled() or not re.fullmatch(r"[A-Za-z0-9_-]{10,200}",code or ""):raise AuthError("Invalid login callback.")
    name=("__Host-" if cookie_names()[0].startswith("__Host-") else "")+"fs-pkce"
    try:
        jar=SimpleCookie();jar.load(headers.get("Cookie",""));verifier=jar[name].value
    except (KeyError,ValueError):raise AuthError("GitHub login session expired. Try again.") from None
    if not re.fullmatch(r"[A-Za-z0-9_-]{43,128}",verifier):raise AuthError("Invalid login verifier.")
    _,out=session_result(request("token?grant_type=pkce",{"auth_code":code,"code_verifier":verifier}))
    return out+[oauth_cookie()]

def recovery_cookie(name,value="",age=0):
    secure="; Secure" if cookie_names()[0].startswith("__Host-") else ""
    key=("__Host-" if secure else "")+"fs-recovery-"+name
    if value and not re.fullmatch(r"[A-Za-z0-9_.~-]{1,3800}",value):raise AuthError("Invalid recovery session.")
    return ("Set-Cookie",f"{key}={value}; Path=/; HttpOnly; SameSite=Lax; Max-Age={age}"+secure)

def recovery_value(headers,name):
    key=("__Host-" if cookie_names()[0].startswith("__Host-") else "")+"fs-recovery-"+name
    try:
        jar=SimpleCookie();jar.load(headers.get("Cookie",""));return jar[key].value
    except (KeyError,ValueError):return ""

def recovery_start(payload,headers):
    import secrets
    email=email_address(payload)
    generic={"authenticated":False,"message":"If an account exists and can receive email, a reset link was requested. Open the latest email in this same browser. Wait before requesting another."}
    try:throttle_email(email)
    except AuthError:return generic,[]
    verifier=secrets.token_urlsafe(48)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    try:
        request("recover?"+urlencode({"redirect_to":site_origin(headers)+"/api/recovery-callback"}),{"email":email,"code_challenge":challenge,"code_challenge_method":"s256"})
    except AuthError:
        # Do not reveal whether an address exists, or if the provider refused delivery.
        return generic,[]
    return generic,[recovery_cookie("verifier",verifier,900),recovery_cookie("access")]

def recovery_callback(code,headers):
    verifier=recovery_value(headers,"verifier")
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,200}",code or "") or not re.fullmatch(r"[A-Za-z0-9_-]{43,128}",verifier):raise AuthError("Recovery link expired. Request another in this browser.")
    data=request("token?grant_type=pkce",{"auth_code":code,"code_verifier":verifier})
    access=data.get("access_token","")
    verify(access,fresh=True);_,expiry=claims(access)
    # Separate cookie: recovery sessions never authorize arcade APIs.
    return cookie_headers()+[recovery_cookie("verifier"),recovery_cookie("access",access,min(600,max(0,int(expiry-time.time()))))]

def recovery_status(headers):
    access=recovery_value(headers,"access")
    if not access:return False
    verify(access,fresh=True)
    return True

def recovery_finish(payload,headers):
    access=recovery_value(headers,"access")
    if not access:raise AuthError("Reset session expired. Request a new link.")
    verify(access,fresh=True)
    password=payload.get("password")
    if not isinstance(password,str) or not 8<=len(password)<=128:raise ValueError("Password must be 8–128 characters.")
    request("user",{"password":password},access,method="PUT")
    try:request("logout?scope=global",{},access)
    except (AuthError,AuthUnavailable):pass
    finally:forget(access)
    return {"authenticated":False,"message":"Password updated. Sign in using your new password."},cookie_headers()+[recovery_cookie("access"),recovery_cookie("verifier")]

def action(payload,headers):
    op=payload.get("action")
    access,refresh=cookies(headers)
    if op=="forgot":return recovery_start(payload,headers)
    if op=="reset":return recovery_finish(payload,headers)
    if op=="cancelRecovery":
        recovery=recovery_value(headers,"access")
        if recovery:
            try:request("logout?scope=local",{},recovery)
            except (AuthError,AuthUnavailable):pass
            forget(recovery)
        return {"authenticated":False},[recovery_cookie("access"),recovery_cookie("verifier")]
    if op=="github":return oauth_start(headers)
    if op=="signin":
        return session_result(request("token?grant_type=password",credentials(payload)))
    if op=="signup":
        # PKCE avoids access/refresh credentials in confirmation redirect.
        # No automatic login after email confirmation; the player signs in.
        import secrets
        verifier=secrets.token_urlsafe(48)
        challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
        fields=credentials(payload);throttle_email(fields["email"])
        if confirmation_enabled():
            data=request("signup?"+urlencode({"redirect_to":site_origin(headers)}),{**fields,"code_challenge":challenge,"code_challenge_method":"s256"})
        else:
            data=request("signup",fields)
        if data.get("access_token"):return session_result(data)
        return {"authenticated":False,"message":"If this address can register, check your latest email and follow the confirmation instructions."},[]
    if op=="verify":
        if not otp_enabled():raise AuthError("Code verification is unavailable. Use the confirmation link from your latest email.")
        email=email_address(payload);token=payload.get("code")
        if not isinstance(token,str) or not re.fullmatch(r"[0-9]{6,8}",token):raise ValueError("Enter the 6–8 digit verification code.")
        return session_result(request("verify",{"email":email,"token":token,"type":"email"}))
    if op=="resend":
        if not confirmation_enabled():raise AuthError("Email confirmation is not required for new accounts.")
        email=email_address(payload);throttle_email(email)
        request("resend?"+urlencode({"redirect_to":site_origin(headers)}),{"email":email,"type":"signup"})
        return {"authenticated":False,"message":"If this account needs confirmation, a new message was requested. Check your latest email."},[]
    if op=="refresh":
        if not refresh:raise AuthError("Sign in to continue.")
        forget(access)
        return session_result(request("token?grant_type=refresh_token",{"refresh_token":refresh}))
    if op=="signout":
        # Prefer revocation on server, then evict local cache and clear browser cookies.
        try:
            if not access and refresh:
                access=request("token?grant_type=refresh_token",{"refresh_token":refresh}).get("access_token","")
            if access:request("logout?scope=local",{},access)
        except (AuthError,AuthUnavailable):pass
        finally:forget(access)
        return {"authenticated":False},cookie_headers()
    raise ValueError("Unknown sign-in action.")
