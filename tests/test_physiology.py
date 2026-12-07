import json
import unittest
from life_engine.model import Creature
from life_engine import physiology


class PhysiologyTests(unittest.TestCase):
    def pet(self,mode="sleeping",seed=42):
        p=Creature('0','companion',seed)
        p.state.update(energy=.35,sleep_pressure=.85)
        physiology.transition(p.physiology,mode,0,'测试身体状态')
        p.behavior='sleep' if mode=='sleeping' else 'rest'
        return p

    def event(self,kind,**kw):
        return dict(type=kind,source='owner' if kind=='touch' else 'environment',
                    intensity=kw.get('intensity',.5),duration=kw.get('duration',2),
                    suddenness=kw.get('suddenness',.5),novelty=1)

    def test_drowsiness_suppresses_curiosity_and_leads_to_stable_sleep(self):
        p=self.pet('drowsy');p.state['exploration']=1
        for now in range(1,90):
            p.step(now,1)
            self.assertEqual(p.behavior,'rest')
            self.assertEqual(p.physiology['mode'],'drowsy')
        p.step(90,1)
        self.assertEqual(p.behavior,'sleep')
        for now in range(91,301):
            p.step(now,1)
            self.assertEqual(p.behavior,'sleep')
            self.assertEqual(p.expression['eyes']['mode'],'asleep')

    def test_touch_wakes_without_clearing_sleep_debt_then_resumes_sleep(self):
        p=self.pet();debt=p.state['sleep_pressure'];p.step(1,1)
        result=p.receive(self.event('touch'),2,1)
        self.assertTrue(result['woke']);self.assertEqual(p.physiology['mode'],'waking')
        self.assertEqual(p.behavior,'observe')
        self.assertGreater(p.state['sleep_pressure'],debt-.01)
        for now in range(3,32):
            p.step(now,1)
            self.assertNotIn(p.behavior,('play','explore','socialize','sleep'))
        p.step(32,1)
        self.assertEqual(p.behavior,'sleep')
        self.assertEqual(p.expression['eyes']['mode'],'asleep')

    def test_ignored_noise_has_no_face_sound_or_accumulated_load(self):
        p=self.pet();p.physiology['noise_wake_probability']=0;p.step(1,0)
        sequence=p.voice.sequence;before=dict(p.state)
        for now in range(2,25):
            result=p.receive(self.event('noise',intensity=1,suddenness=1,duration=120),now,1)
            self.assertTrue(result['ignored_sleep']);self.assertFalse(result['woke'])
        self.assertEqual(p.active,[]);self.assertEqual(p.voice.sequence,sequence)
        self.assertEqual(p.state,before);self.assertEqual(p.expression['eyes']['mode'],'asleep')

    def test_noise_probability_depends_on_volume_and_sleep_depth(self):
        def chance(volume,deep):
            p=self.pet();p.physiology['sleep_seconds']=100 if deep else 0
            return physiology.disturb(p.physiology,p.state,p.traits,self.event('noise',intensity=volume),1,p.rng)['wake_probability']
        self.assertLess(chance(.1,False),chance(.9,False))
        self.assertLess(chance(.9,True),chance(.9,False))
        results=[]
        for seed in range(100):
            p=self.pet(seed=seed)
            results.append(p.receive(self.event('noise',intensity=1,suddenness=1),1,1)['woke'])
        self.assertGreater(sum(results),0);self.assertLess(sum(results),100)

    def test_sleep_naturally_recovers_then_remains_alert(self):
        p=self.pet();woke=None
        for now in range(1,1501):
            p.step(now,.8)
            if p.physiology['mode']=='alert':woke=now;break
        self.assertIsNotNone(woke);self.assertGreaterEqual(woke,300)
        for now in range(woke+1,woke+121):
            p.step(now,1)
            self.assertEqual(p.physiology['mode'],'alert')
            self.assertNotEqual(p.behavior,'sleep')

    def test_fatigue_recovers_gradually_and_charge_does_not_erase_sleep_debt(self):
        p=self.pet('fatigued');p.state.update(energy=.2,sleep_pressure=.2)
        for now in range(1,121):p.step(now,1)
        self.assertEqual(p.physiology['mode'],'fatigued')
        self.assertEqual(p.behavior,'rest')
        p=self.pet('drowsy');p.receive(self.event('charge',intensity=1,duration=60),1,0)
        for now in range(2,65):p.step(now,0)
        self.assertGreater(p.state['energy'],.9)
        self.assertEqual(p.physiology['mode'],'drowsy')
        self.assertGreater(p.state['sleep_pressure'],.8)

    def test_checkpoint_preserves_phase_wake_timer_and_probability_stream(self):
        p=self.pet();p.receive(self.event('touch'),5,.5)
        q=Creature.restore(json.loads(json.dumps(p.checkpoint())))
        self.assertEqual(p.physiology,q.physiology)
        for now in range(6,80):p.step(now,.5);q.step(now,.5)
        self.assertEqual(p.snapshot(),q.snapshot())
        old=p.checkpoint();del old['fields']['physiology']
        migrated=Creature.restore(old)
        self.assertEqual(migrated.physiology['mode'],'sleeping')


if __name__=='__main__':unittest.main()
