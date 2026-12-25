import os
import threading
import unittest
import json
import urllib.request, urllib.error
from unittest.mock import patch, MagicMock
from http.server import ThreadingHTTPServer
from app import Handler, sarvam_extract

class HTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = "http://127.0.0.1:" + str(cls.server.server_port)
        cls.worker = threading.Thread(target=cls.server.serve_forever,daemon=True)
        cls.worker.start()
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.worker.join()
    def call(self,path,payload=None):
        req = urllib.request.Request(self.base+path,data=json.dumps(payload).encode() if payload is not None else None,headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(req) as response:
            return response.status, response.read()
    def test_demo_to_plan(self):
        status, body = self.call("/api/demo")
        demo = json.loads(body)
        self.assertEqual(status,200)
        self.assertEqual(demo["source"],"sample-fixture")
        status, body = self.call("/api/plan",{"tasks":demo["tasks"],"settings":{"start":"00:01","end":"23:59","days":7,"chunk":25}})
        plan=json.loads(body)
        self.assertEqual(status,200)
        self.assertGreater(plan["scheduledMinutes"],0)
    def test_entrypoint(self):
        status, body=self.call("/")
        self.assertEqual(status,200)
        self.assertIn(b"FocusSetu",body)
        self.assertNotIn(b"Indus API key",body)
        self.assertNotIn(b'type="password"',body)
        _, js=self.call("/app.js")
        self.assertNotIn(b"apiKey",js)
    def test_bad_request(self):
        with self.assertRaises(urllib.error.HTTPError) as e:
            self.call("/api/plan",{"tasks":[]})
        self.assertEqual(e.exception.code,400)
    def test_mock_model_contract(self):
        fake={"choices":[{"message":{"content":json.dumps({"tasks":[{"title":"पढ़ाई","minutes":45,"priority":"high","due":"","note":"Estimate"}]})}}]}
        response=MagicMock()
        response.__enter__.return_value.read.return_value=json.dumps(fake).encode()
        with patch("app.urllib.request.urlopen",return_value=response) as urlopen:
            out=sarvam_extract("पढ़ाई करना","fake-test-key")
        req=urlopen.call_args.args[0]
        payload=json.loads(req.data)
        self.assertEqual(req.full_url,"https://api.sarvam.ai/v2/chat/completions")
        self.assertEqual(payload["model"],"sarvam-105b")
        self.assertEqual(payload["response_format"]["type"],"json_schema")
        self.assertEqual(req.get_header("Api-subscription-key"),"fake-test-key")
        self.assertEqual(out["tasks"][0]["title"],"पढ़ाई")
    def test_shared_server_key_is_default(self):
        expected={"tasks":[],"source":"sarvam-105b","model":"sarvam-105b"}
        with patch.dict(os.environ,{"SARVAM_API_KEY":"fake-server-key"}), patch("app.reserve") as reserve, patch("app.sarvam_extract",return_value=expected) as model:
            status,body=self.call("/api/health")
            self.assertTrue(json.loads(body)["serverKeyConfigured"])
            self.assertNotIn(b"fake-server-key",body)
            status,body=self.call("/api/extract",{"text":"Read a page","apiKey":"ignored-client-key"})
            self.assertEqual(status,200);model.assert_called_once_with("Read a page","fake-server-key");reserve.assert_called_once()
    def test_no_visitor_key_fallback(self):
        with patch.dict(os.environ,{"SARVAM_API_KEY":""}), patch("app.sarvam_extract") as model:
            with self.assertRaises(urllib.error.HTTPError) as e:
                self.call("/api/extract",{"text":"Read","apiKey":"fake-client-key"})
            self.assertEqual(e.exception.code,503)
            model.assert_not_called()
    def test_shared_quota_rejected_before_model(self):
        from rate_limit import QuotaExceeded
        with patch.dict(os.environ,{"SARVAM_API_KEY":"fake"}), patch("app.reserve",side_effect=QuotaExceeded("AI limit reached")), patch("app.sarvam_extract") as model:
            with self.assertRaises(urllib.error.HTTPError) as e:self.call("/api/extract",{"text":"Read"})
            self.assertEqual(e.exception.code,429);model.assert_not_called()
    def test_invalid_model_contract(self):
        fake={"choices":[{"message":{"content":json.dumps({"tasks":[{"title":"Oops","minutes":-10,"priority":"high","due":"","note":""}]})}}]}
        response=MagicMock()
        response.__enter__.return_value.read.return_value=json.dumps(fake).encode()
        with patch("app.urllib.request.urlopen",return_value=response):
            with self.assertRaises(RuntimeError):sarvam_extract("test","fake-test-key")

if __name__=="__main__":unittest.main()
