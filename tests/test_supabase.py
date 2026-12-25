import json
import os
import unittest
from unittest.mock import patch,MagicMock
from community import supabase_community,identity,community
from rate_limit import reserve,QuotaExceeded
from supabase_store import rpc

class SupabaseTests(unittest.TestCase):
    def test_transport(self):
        response=MagicMock()
        response.__enter__.return_value.read.return_value=b'{"players":[],"posts":[]}'
        with patch.dict(os.environ,{"SUPABASE_URL":"https://example.supabase.co","SUPABASE_SECRET_KEY":"sb_secret_mock"}),patch("supabase_store.urllib.request.urlopen",return_value=response) as call:
            self.assertEqual(rpc("focussetu_snapshot",{}),{"players":[],"posts":[]})
            req=call.call_args.args[0]
            self.assertEqual(req.full_url,"https://example.supabase.co/rest/v1/rpc/focussetu_snapshot")
            self.assertEqual(req.get_header("Apikey"),"sb_secret_mock")
            self.assertIsNone(req.get_header("Authorization"))
    def test_legacy_transport(self):
        response=MagicMock();response.__enter__.return_value.read.return_value=b'true'
        with patch.dict(os.environ,{"SUPABASE_URL":"https://example.supabase.co","SUPABASE_SECRET_KEY":"","SUPABASE_SERVICE_ROLE_KEY":"eyJfake"}),patch("supabase_store.urllib.request.urlopen",return_value=response) as call:
            self.assertTrue(rpc("focussetu_reserve_ai",{"p_client":"a"*32}))
            self.assertEqual(call.call_args.args[0].get_header("Authorization"),"Bearer eyJfake")
    def test_community_fields(self):
        token="a"*64;owner,player=identity(token)
        db=MagicMock(return_value={"players":[],"posts":[],"playerId":player})
        data={"token":token,"action":"post","nickname":"Hero","minutes":10,"goals":3,"status":"Quest complete","secretText":"private"}
        result=supabase_community(data,rpc=db)
        name,payload=db.call_args.args
        self.assertEqual(name,"focussetu_mutate");self.assertEqual(payload["p_owner"],owner);self.assertEqual(payload["p_player"],player)
        self.assertNotIn(token,json.dumps(payload));self.assertNotIn("private",json.dumps(payload));self.assertEqual(result["playerId"],player)
        self.assertEqual(len(payload["p_post"]),32)
    def test_ownership_error(self):
        with self.assertRaisesRegex(ValueError,"not owned"):
            supabase_community({"action":"removePost","token":"b"*64,"postId":"c"*32},rpc=lambda *_:{"error":"Post not found or not owned by this browser."})
    def test_quota(self):
        with patch("supabase_store.configured",return_value=True),patch("supabase_store.rpc",return_value=False) as db:
            with self.assertRaises(QuotaExceeded):reserve("127.0.0.1","fake")
            self.assertEqual(db.call_args.args[0],"focussetu_reserve_ai")
            self.assertEqual(len(db.call_args.args[1]["p_client"]),32)
        with patch("supabase_store.configured",return_value=True),patch("supabase_store.rpc",side_effect=RuntimeError("unavailable")):
            with self.assertRaises(RuntimeError):reserve("127.0.0.1","fake")
    def test_partial_config_fails_closed(self):
        with patch.dict(os.environ,{"SUPABASE_URL":"https://example.supabase.co","SUPABASE_SECRET_KEY":"","SUPABASE_SERVICE_ROLE_KEY":""}):
            with self.assertRaises(RuntimeError):community()
            with self.assertRaises(RuntimeError):reserve("127.0.0.1","fake")
