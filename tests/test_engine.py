import json
import tempfile
import unittest
from pathlib import Path

from life_engine.model import Creature
from life_engine.body import VirtualBody
from life_engine.eyes import EYE_MODES, EYE_STYLES, eye_appearance
from life_engine.simulation import Simulation


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.sim = Simulation(Path(self.tmp.name)/"test.sqlite3")

    def tearDown(self):
        self.sim.db.close()
        self.tmp.cleanup()

    def test_seed_reproduces_states_choices_and_body(self):
        def experiment():
            self.sim.reset({"seed":17,"randomness":.7,"ambient":True})
            self.sim.scenario_start("bonding")
            self.sim.step(150)
            return self.sim.snapshot()["pets"]
        self.assertEqual(experiment(),experiment())

    def test_personalities_interpret_same_sound_differently(self):
        self.sim.reset({"randomness":0,"presets":["adventurer","observer"]})
        self.sim.event({"type":"noise","intensity":.9,"suddenness":1,"source":"environment"})
        bold,cautious = self.sim.pets
        self.assertLess(bold.state["stress"],cautious.state["stress"])
        self.assertGreater(bold.state["security"],cautious.state["security"])

    def test_gentle_contact_and_overload_have_different_outcomes(self):
        def interact(intensity):
            self.sim.reset({"randomness":0,"presets":["companion"]})
            self.sim.event({"type":"touch","intensity":intensity,"duration":25,"source":"owner","suddenness":.1})
            self.sim.step(25)
            return dict(self.sim.pets[0].state),self.sim.pets[0].touch_preference
        gentle,gentle_pref=interact(.25)
        harsh,harsh_pref=interact(.98)
        self.assertGreater(gentle["comfort"],harsh["comfort"])
        self.assertGreater(gentle["trust"],harsh["trust"])
        self.assertGreater(gentle_pref,harsh_pref)

    def test_safe_repetition_reduces_appraised_novelty(self):
        self.sim.reset({"randomness":0})
        event={"type":"noise","intensity":.2,"source":"environment","suddenness":.2}
        self.sim.event(event)
        first=self.sim.pets[0].last_appraisal["novelty"]
        for _ in range(15): self.sim.event(event)
        self.assertLess(self.sim.pets[0].last_appraisal["novelty"],first)

    def test_long_run_bounded_states_and_body_channels(self):
        self.sim.reset({"randomness":1,"ambient":True})
        for _ in range(6): self.sim.step(300)
        for pet in self.sim.pets:
            for value in pet.state.values(): self.assertTrue(0<=value<=1)
            self.assertEqual(set(pet.expression),{"eyes","vibration","amplitude","voice"})
            self.assertLessEqual(pet.expression["vibration"]["duty_cycle"],.5)
        data=json.loads(self.sim.export_json())
        self.assertEqual(len(data["frames"]),4*1801)
        self.assertTrue(self.sim.export_csv().startswith(b'\xef\xbb\xbf'))

    def test_low_energy_prevents_exploration(self):
        p=Creature("a","adventurer",42)
        p.state["energy"]=.05
        p.state["exploration"]=1
        p.step(1,1)
        self.assertEqual(p.behavior,"rest")
        self.assertEqual(p.expression["vibration"]["peak"],0)

    def test_quiet_ends_noise_but_does_not_erase_stress(self):
        self.sim.event({"type":"noise","intensity":1,"duration":100})
        before=self.sim.pets[0].state["stress"]
        self.sim.event({"type":"quiet"})
        self.assertEqual(self.sim.pets[0].active,[])
        self.assertEqual(self.sim.pets[0].state["stress"],before)

    def test_duration_and_validation(self):
        self.sim.event({"type":"touch","duration":2})
        self.sim.step(1)
        self.assertEqual(self.sim.pets[0].active[0]["remaining"],1)
        self.sim.step(1)
        self.assertEqual(self.sim.pets[0].active,[])
        with self.assertRaises(ValueError): self.sim.event({"type":"noise","intensity":float('nan')})
        with self.assertRaises(ValueError): self.sim.reset({"presets":[]})

    def test_body_maps_behavior_to_eyes_and_vibration(self):
        p=Creature("a","companion",42)
        output=p.body.update(p.state,p.traits,"touch",1,.35,True)
        self.assertEqual(output["vibration"]["pattern"],"舒适呼噜")
        self.assertGreater(output["vibration"]["peak"],0)
        quiet=p.body.update(p.state,p.traits,"sleep",2,.35,True)
        self.assertEqual(quiet["eyes"]["openness"],0)
        self.assertEqual(quiet["vibration"]["peak"],0)
        soft=VirtualBody(42).update(p.state,{**p.traits,"expressiveness":0},"play",1,0,False)
        strong=VirtualBody(42).update(p.state,{**p.traits,"expressiveness":1},"play",1,0,False)
        self.assertGreater(strong["vibration"]["peak"],soft["vibration"]["peak"])

    def test_eye_preview_preserves_state_behavior_and_motor(self):
        p=self.sim.pets[0]
        state=dict(p.state)
        vibration=dict(p.expression["vibration"])
        behavior=p.behavior
        rng_state=p.body.rng.getstate()
        for style in EYE_STYLES:
            for mode in EYE_MODES:
                self.sim.edit({"pet_id":p.id,"eye_mode":mode,"eye_style":style})
                eyes=p.expression["eyes"]
                self.assertEqual(eyes["mode"],mode)
                self.assertEqual(eyes["style"],style)
                self.assertTrue(0<=eyes["left"]["openness"]<=1)
                self.assertTrue(0<=eyes["right"]["openness"]<=1)
        self.assertEqual(p.state,state)
        self.assertEqual(p.behavior,behavior)
        self.assertEqual(p.expression["vibration"],vibration)
        self.assertEqual(p.body.rng.getstate(),rng_state)
        self.sim.step(1)
        self.assertEqual(p.expression["eyes"]["mode_control"],"skeptical")
        self.sim.edit({"pet_id":p.id,"eye_mode":"auto"})
        self.assertEqual(p.expression["eyes"]["mode_control"],"auto")

    def test_eye_automatic_contexts_and_validation(self):
        p=self.sim.pets[0]
        for behavior,mode in (("sleep","asleep"),("rest","sleepy"),("touch","happy"),("explore","curious")):
            output=eye_appearance(p.state,p.traits,behavior,False)
            self.assertEqual(output["mode"],mode)
        wink=eye_appearance(p.state,p.traits,"idle",False,"wink")
        self.assertEqual(wink["left"]["openness"],0)
        self.assertGreater(wink["right"]["openness"],0)
        before=dict(p.traits)
        with self.assertRaises(ValueError):
            self.sim.edit({"pet_id":p.id,"eye_mode":"unknown","traits":{"curiosity":0}})
        self.assertEqual(p.traits,before)

    def test_stimulus_expression_is_immediate_and_held(self):
        p=self.sim.pets[0]
        self.sim.event({'type':'novelty','novelty':.5,'intensity':.2})
        self.assertEqual(p.expression['eyes']['mode'],'asymmetric')
        reaction=p.expression['eyes']['reaction_id']
        for _ in range(8):
            self.sim.step(1)
            self.assertEqual(p.expression['eyes']['mode'],'asymmetric')
        self.sim.event({'type':'noise','intensity':1,'suddenness':1})
        self.assertEqual(p.expression['eyes']['mode'],'tinyeyes')
        self.assertGreater(p.expression['eyes']['reaction_id'],reaction)
        self.assertLess(p.expression['eyes']['left']['eye_scale'],.3)

    def test_new_eye_shapes_and_slower_blink_cadence(self):
        p=self.sim.pets[0]
        eyes=eye_appearance(p.state,p.traits,'idle',False,'asymmetric')
        self.assertLess(eyes['left']['eye_scale'],eyes['right']['eye_scale'])
        large=eye_appearance(p.state,p.traits,'idle',False,'dilated')
        small=eye_appearance(p.state,p.traits,'idle',False,'pinpoint')
        self.assertGreater(large['left']['pupil_scale'],2)
        self.assertLess(small['left']['pupil_scale'],.6)
        body=VirtualBody(42)
        for now in range(1,121):body.update(p.state,p.traits,'idle',now,0,False)
        self.assertLessEqual(body.blink_id,16)


if __name__=="__main__":
    unittest.main()
