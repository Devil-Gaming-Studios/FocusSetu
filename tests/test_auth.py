import session_auth as auth
import base64,json,os,time,unittest
from unittest.mock import patch,MagicMock
from community_cache import read,write,invalidate

UID="11111111-1111-4111-8111-111111111111"
def jwt(exp=None):
    data=base64.urlsafe_b64encode(json.dumps({"sub":UID,"exp":exp or time.time()+300}).encode()).decode().rstrip("=")
    return "fakehead."+data+".fakesig"

class AuthTests(unittest.TestCase):
    def setUp(self):auth.CACHE.clear()
    def test_lru_metadata_and_fresh_writes(self):
        token=jwt()
        with patch("session_auth.request",return_value={"id":UID,"email_confirmed_at":"yes"}) as req:
            self.assertEqual(auth.verify(token),UID);self.assertEqual(auth.verify(token),UID)
            self.assertEqual(req.call_count,1)
            self.assertEqual(auth.verify(token,fresh=True),UID);self.assertEqual(req.call_count,2)
            self.assertNotIn(token,str(auth.CACHE))
            auth.forget(token);self.assertFalse(auth.CACHE)
    def test_expired_never_cached(self):
        with patch("session_auth.request") as req:
            with self.assertRaises(auth.AuthError):auth.verify(jwt(time.time()-1))
            req.assert_not_called()
    def test_unconfirmed_user(self):
        with patch("session_auth.request",return_value={"id":UID}):
            with self.assertRaises(auth.AuthError):auth.verify(jwt())
    def test_cookie_properties(self):
        with patch.dict(os.environ,{"VERCEL":"1"}):
            values=auth.cookie_headers(jwt(),"refresh_abc",30)
            self.assertTrue(all("HttpOnly" in v and "Secure" in v and "SameSite=Lax" in v and "__Host-" in v for _,v in values))
            self.assertIn("Max-Age=0",auth.cookie_headers()[0][1])
    def test_origin(self):
        with patch.dict(os.environ,{"FOCUSSETU_ORIGIN":"https://focussetu.vercel.app"}):
            self.assertTrue(auth.valid_origin({"Origin":"https://focussetu.vercel.app"}))
            self.assertFalse(auth.valid_origin({"Origin":"https://fake.example"}))
            self.assertFalse(auth.valid_origin({"Origin":"https://focussetu.vercel.app","Sec-Fetch-Site":"cross-site"}))
    def test_account_token(self):
        self.assertEqual(len(auth.user_token(UID)),64)
        self.assertEqual(len(auth.public_id(UID)),24)
        self.assertNotIn(UID,auth.user_token(UID))
    def test_session_cookie_not_json(self):
        token=jwt()
        with patch("session_auth.verify",return_value=UID):
            response,cookies=auth.session_result({"access_token":token,"refresh_token":"refresh_abc"})
            self.assertNotIn(token,json.dumps(response));self.assertNotIn("refresh_abc",json.dumps(response));self.assertEqual(len(cookies),2)

class CacheTests(unittest.TestCase):
    def test_redis_read_write_and_invalidation(self):
        db=MagicMock(return_value='{"players":[],"posts":[]}')
        with patch("supabase_store.configured",return_value=True):
            self.assertEqual(read(db),{"players":[],"posts":[]})
            write({"players":[],"posts":[],"playerId":"private"},db)
            self.assertNotIn("private",str(db.call_args))
            invalidate(db);self.assertEqual(db.call_args.args[0],"DEL")
    def test_unavailable_cache_falls_back(self):
        with patch("supabase_store.configured",return_value=True):
            self.assertIsNone(read(MagicMock(side_effect=RuntimeError("offline"))))

class ConfirmationOAuthTests(unittest.TestCase):
    def setUp(self):auth.RESEND.clear()
    def test_resend_throttle(self):
        with patch("session_auth.confirmation_enabled",return_value=True),patch("session_auth.request",return_value={}) as req:
            payload={"action":"resend","email":"qa@example.com"}
            out,_=auth.action(payload,{"Host":"localhost:8000"})
            self.assertFalse(out["authenticated"])
            self.assertEqual(req.call_args.args[1],{"email":"qa@example.com","type":"signup"})
            with self.assertRaisesRegex(auth.AuthError,"60 seconds"):auth.action(payload,{"Host":"localhost:8000"})
            self.assertEqual(req.call_count,1)
    def test_otp_gated(self):
        payload={"action":"verify","email":"qa@example.com","code":"123456"}
        with patch("session_auth.otp_enabled",return_value=False),patch("session_auth.request") as req:
            with self.assertRaises(auth.AuthError):auth.action(payload,{})
            req.assert_not_called()
        with patch("session_auth.otp_enabled",return_value=True),patch("session_auth.request",return_value={}) as req,patch("session_auth.session_result",return_value=({"authenticated":True},[])):
            auth.action(payload,{})
            req.assert_called_once_with("verify",{"email":"qa@example.com","token":"123456","type":"email"})
    def test_oauth_pkce_cookie_and_exchange(self):
        from urllib.parse import urlsplit,parse_qs
        with patch.dict(os.environ,{"VERCEL":"1","FOCUSSETU_GITHUB_OAUTH":"1","SUPABASE_URL":"https://example.supabase.co","SUPABASE_PUBLISHABLE_KEY":"sb_publishable_test"}):
            data,headers=auth.oauth_start({})
            query=parse_qs(urlsplit(data["redirect"]).query)
            self.assertEqual(query["redirect_to"],["https://focussetu.vercel.app/api/oauth-callback"])
            self.assertEqual(query["scopes"],["read:user user:email"])
            cookie=headers[0][1];self.assertIn("HttpOnly",cookie);self.assertIn("Secure",cookie)
            encoded=cookie.split(";")[0];verifier=encoded.split("=",1)[1]
            self.assertNotIn(verifier,data["redirect"])
            with patch("session_auth.request",return_value={}) as req,patch("session_auth.session_result",return_value=({"authenticated":True},[])):
                out=auth.oauth_callback("abcde12345678",{"Cookie":encoded})
                req.assert_called_once_with("token?grant_type=pkce",{"auth_code":"abcde12345678","code_verifier":verifier})
                self.assertIn("Max-Age=0",out[-1][1])
                with self.assertRaises(auth.AuthError):auth.oauth_callback("abcde12345678",{})

class ImmediateSignupTests(unittest.TestCase):
    def test_signup_without_email_confirmation(self):
        auth.RESEND.clear()
        with patch("session_auth.confirmation_enabled",return_value=False),patch("session_auth.request",return_value={"access_token":"fake"}) as req,patch("session_auth.session_result",return_value=({"authenticated":True},[])):
            result,_=auth.action({"action":"signup","email":"hello@example.com","password":"test-password"}, {})
            self.assertTrue(result["authenticated"])
            req.assert_called_once_with("signup",{"email":"hello@example.com","password":"test-password"})
            with self.assertRaises(auth.AuthError):auth.action({"action":"resend","email":"hello@example.com"},{})
