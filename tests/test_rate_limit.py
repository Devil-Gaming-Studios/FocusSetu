import unittest,os
from unittest.mock import patch
from rate_limit import reserve,QuotaExceeded,memory,client_digest
class RateTests(unittest.TestCase):
    def test_local_budget(self):
        memory.clear()
        with patch.dict(os.environ,{},clear=True):
            reserve("127.0.0.1","secret",now=100)
            with self.assertRaises(QuotaExceeded):reserve("127.0.0.1","secret",now=101)
            reserve("127.0.0.1","secret",now=121)
            with self.assertRaises(QuotaExceeded):reserve("127.0.0.1","secret",now=142)
    def test_shared_atomic_call(self):
        captured=[]
        def db(*args):captured.append(args);return 1
        with patch.dict(os.environ,{"UPSTASH_REDIS_REST_URL":"https://example.test","UPSTASH_REDIS_REST_TOKEN":"fake"},clear=True):
            reserve("127.0.0.1","secret",db=db)
            self.assertEqual(captured[0][0],"EVAL");self.assertNotIn("127.0.0.1",str(captured));self.assertNotIn("secret",str(captured))
            with self.assertRaises(QuotaExceeded):reserve("127.0.0.1","secret",db=lambda *args:0)
    def test_hash_changes_with_key(self):self.assertNotEqual(client_digest("127.0.0.1","a"),client_digest("127.0.0.1","b"))
