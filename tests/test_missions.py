import unittest
from cyberforge.missions import Missions, validate

class MissionTests(unittest.TestCase):
    def test_server_score_and_replay(self):
        s=validate({"title":"Test","stages":[{"evidence":"E","question":"Q","choices":[{"id":"a","label":"A","points":10,"feedback":"OK"},{"id":"b","label":"B","points":0,"feedback":"Bad"}]}]})
        engine=Missions({"test":s})
        state=engine.start("test")
        self.assertNotIn("points",state["choices"][0])
        result=engine.decide(state["session"],0,"a")
        self.assertEqual(result["score"],100)
        with self.assertRaises(ValueError):
            engine.decide(state["session"],0,"a")
