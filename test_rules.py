import unittest
from rules import AlarmGate,Detection,evaluate

class RulesTest(unittest.TestCase):
    person=Detection("person",(0,0,90,100),7)
    head=Detection("nohardhat",(30,1,60,20))
    zone=(0,0,100,100)
    def test_owner_and_region(self):
        self.assertEqual(evaluate([self.person,self.head],[],self.zone),{(7,"kask")})
        self.assertFalse(evaluate([self.person,self.head],[],(101,0,200,200)))
        other=Detection("person",(5,0,95,100),8)
        self.assertFalse(evaluate([self.person,other,self.head],[],self.zone))
    def test_apron_requires_visible_torso(self):
        points=[[(20,30),(60,30),(20,65),(60,65)]]
        self.assertFalse(evaluate([self.person],[],self.zone))
        self.assertEqual(evaluate([self.person],points,self.zone),{(7,"onluk")})
        self.assertFalse(evaluate([self.person,Detection("apron",(20,20,70,80))],points,self.zone))
    def test_voice_timing(self):
        gate=AlarmGate()
        active={(7,"kask")}
        self.assertEqual([gate.update(active,t)[1] for t in range(6)],[[],[],[],["kask"],[],[]])
        self.assertFalse(gate.update(set(),6)[0])
        self.assertFalse(gate.update(active,15)[0])
        self.assertFalse(gate.update(active,23)[0])
    def test_two_people_do_not_share_timer(self):
        gate=AlarmGate()
        for t in range(3):
            gate.update({(7,"gozluk")},t)
        self.assertFalse(gate.update({(8,"gozluk")},3)[0])
    def test_cable_and_gear_together(self):
        gate=AlarmGate()
        active={("alan","kablo"),(7,"eldiven")}
        for t in range(4):
            confirmed,phrases=gate.update(active,t)
        self.assertEqual(confirmed,active)
        self.assertEqual(phrases,["eldiven","kablo"])

if __name__=="__main__":
    unittest.main()
