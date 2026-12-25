import unittest,json
from community import community, identity, validate_stats, PREFIX
class FakeRedis:
    def __init__(self): self.values={};self.hashes={};self.sorted={};self.sets={}
    def __call__(self, command,*args):
        if command=="SET":
            key,value,*flags=args
            if "NX" in flags and key in self.values:return None
            self.values[key]=value;return "OK"
        if command=="GET":return self.values.get(args[0])
        if command=="DEL":self.values.pop(args[0],None);self.sets.pop(args[0],None);return 1
        if command=="HSET":self.hashes.setdefault(args[0],{})[args[1]]=args[2];return 1
        if command=="HMGET":return [self.hashes.get(args[0],{}).get(x) for x in args[1:]]
        if command=="HDEL":self.hashes.get(args[0],{}).pop(args[1],None);return 1
        if command=="ZADD":self.sorted.setdefault(args[0],{})[args[2]]=args[1];return 1
        if command=="ZREVRANGE":return sorted(self.sorted.get(args[0],{}),key=lambda x:self.sorted[args[0]][x],reverse=True)[args[1]:args[2]+1]
        if command=="ZREM":self.sorted.get(args[0],{}).pop(args[1],None);return 1
        if command=="ZREMRANGEBYRANK":return 0
        if command=="SADD":self.sets.setdefault(args[0],set()).add(args[1]);return 1
        if command=="SCARD":return len(self.sets.get(args[0],[]))
        if command=="SMEMBERS":return list(self.sets.get(args[0],[]))
        if command=="SREM":self.sets.get(args[0],set()).discard(args[1]);return 1
        if command=="EXPIRE":return 1
        raise ValueError(command)
class CommunityTests(unittest.TestCase):
    def setUp(self):
        self.db=FakeRedis();self.a="a"*64;self.b="b"*64
    def publish(self,token,name,minutes,goals,action="publish",**extra):
        return community({"action":action,"token":token,"nickname":name,"minutes":minutes,"goals":goals,**extra},self.db)
    def test_two_players_and_ranks(self):
        self.publish(self.a,"Hero A",30,4);self.publish(self.b,"Hero B",40,1)
        rows=community(None,self.db)["players"];self.assertEqual([r["nickname"] for r in rows],["Hero B","Hero A"])
        self.assertEqual(rows[1]["level"],2);self.assertEqual(rows[1]["xp"],200)
        self.assertNotIn("owner",json.dumps(rows));self.assertNotIn(self.a,json.dumps(rows))
    def test_post_ownership_and_delete(self):
        self.publish(self.a,"Hero A",30,4,action="post",status="Quest cleared!")
        p=community(None,self.db)["posts"][0];self.assertEqual(p["status"],"Quest cleared!")
        self.assertNotIn("owner",p)
        with self.assertRaises(ValueError):community({"action":"removePost","token":self.b,"postId":p["postId"]},self.db)
        community({"action":"removePost","token":self.a,"postId":p["postId"]},self.db);self.assertEqual(community(None,self.db)["posts"],[])
    def test_opt_out(self):
        self.publish(self.a,"Hero A",20,2)
        self.db.values.pop(PREFIX+"rate:"+identity(self.a)[0])
        self.publish(self.a,"Hero A",20,2,action="post",status="Hi")
        community({"action":"remove","token":self.a},self.db)
        self.assertEqual(community(None,self.db),{"players":[],"posts":[]})
    def test_validation_and_rate_limits(self):
        with self.assertRaises(ValueError):self.publish(self.a,"<script>",10,1)
        with self.assertRaises(ValueError):self.publish(self.a,"Hero A",-1,1)
        self.publish(self.a,"Hero A",10,1)
        with self.assertRaises(ValueError):self.publish(self.a,"Hero A",10,1)
