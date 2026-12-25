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
