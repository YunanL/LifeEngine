import io
import json
import math
import struct
import tempfile
import unittest
import wave
from pathlib import Path

from life_engine.language import Language, simulated_features
from life_engine.mind import Mind
from life_engine.model import Creature
from life_engine.simulation import Simulation
from life_engine.voice import Voice, synthesize, KINDS, VOICE_RANGES


class DevelopmentTests(unittest.TestCase):
    def setUp(self): self.sim=Simulation(':memory:')
    def tearDown(self): self.sim.db.close()

    def test_voice_identity_bounds_and_waveform(self):
        a,b,c=Voice('one'),Voice('one'),Voice('two')
        self.assertEqual(a.profile,b.profile)
        self.assertNotEqual(a.profile,c.profile)
        for key,(low,high) in VOICE_RANGES.items(): self.assertTrue(low<=a.profile[key]<=high)
        for kind in ('greet','coo','inquire','alarm'):
            left=a.utter(kind,1);right=b.utter(kind,1)
            data=synthesize(a.profile,left)
            self.assertEqual(data,synthesize(b.profile,right))
            with wave.open(io.BytesIO(data)) as sound:
                self.assertEqual(sound.getframerate(),16000)
                values=struct.unpack('<'+'h'*sound.getnframes(),sound.readframes(sound.getnframes()))
                self.assertGreater(max(abs(v) for v in values),300)
                self.assertLessEqual(max(abs(v) for v in values),int(.38*32767)+1)

    def test_stimulus_speaks_immediately_while_paused(self):
        p=self.sim.pets[0];profile=dict(p.voice.profile);now=self.sim.time
        first=self.sim.event({'type':'touch','source':'owner','intensity':.2})
        self.assertEqual(self.sim.time,now)
        self.assertEqual(p.voice.last['kind'],'coo')
        self.assertEqual(p.expression['voice'],p.voice.last)
        self.assertEqual(first['pets'][0]['voice']['last']['id'],p.voice.last['id'])
        command_id=p.voice.last['id']
        self.sim.event({'type':'play','source':'owner','intensity':.2})
        self.assertEqual(p.voice.last['kind'],'chirp')
        self.assertEqual(p.voice.last['id'],command_id+1)
        self.assertEqual(p.voice.profile,profile)
        data=self.sim.audio(p.id,p.voice.last['id'])
        with wave.open(io.BytesIO(data)) as sound:
            values=struct.unpack('<'+'h'*sound.getnframes(),sound.readframes(sound.getnframes()))
            self.assertGreater(max(abs(v) for v in values),300)

    def test_stimulus_sound_uses_threat_and_ignores_self(self):
        p=self.sim.pets[0];p.traits['boldness']=.1
        self.sim.event({'type':'noise','intensity':1,'suddenness':1})
        self.assertEqual(p.voice.last['kind'],'alarm')
        self.sim.event({'type':'noise','intensity':.02,'suddenness':.1})
        self.assertEqual(p.voice.last['kind'],'inquire')
        previous=p.voice.last['id']
        self.sim.event({'type':'voice_echo','source':'self'})
        self.sim.event({'type':'touch','source':'self'})
        self.assertEqual(p.voice.last['id'],previous)

    def test_repeated_touch_calls_vary_inside_a_fixed_voice_range(self):
        voice=Voice('varied-coo');profile=dict(voice.profile)
        commands=[voice.utter('coo',i) for i in range(24)]
        means=[sum(s['contour'][len(s['contour'])//2] for s in command['syllables'])/len(command['syllables']) for command in commands]
        self.assertGreater(max(means)-min(means),.15)
        self.assertGreater(len({c['duration'] for c in commands}),18)
        self.assertGreater(len({len(c['syllables']) for c in commands}),1)
        for command in commands:
            self.assertEqual(command['synthesis_version'],2)
            low,high=command['frequency_range_hz']
            self.assertGreaterEqual(low,profile['pitch_min'])
            self.assertLessEqual(high,profile['pitch_max'])
            for syllable in command['syllables']:
                self.assertTrue(all(.66<=v<=1.10 for v in syllable['contour']))
        self.assertEqual(voice.profile,profile)
        first=synthesize(profile,commands[0]);second=synthesize(profile,commands[1])
        self.assertNotEqual(first,second)
        self.assertEqual(first,synthesize(profile,commands[0]))
        legacy={'id':1,'kind':'coo','gain':.7,'syllables':[{'contour':[.75,.85,.7],'duration':.3,'gap':.1,'vowel':1}]}
        self.assertTrue(synthesize(profile,legacy).startswith(b'RIFF'))

    def test_self_feedback_is_not_external_learning(self):
        pet=self.sim.pets[0];before=dict(pet.state)
        self.sim.event({'type':'touch','source':'self','intensity':1})
        self.assertEqual(pet.state,before)
        self.assertEqual(pet.habituation,{})
        self.sim.event({'type':'utterance','source':'self','label':'晚安'})
        self.assertEqual(pet.language.phrases,{})
        self.assertEqual(pet.language.ignored_self,1)

    def test_attention_holds_then_urgent_noise_interrupts(self):
        self.sim.event({'type':'novelty','intensity':.65,'duration':25,'x':-.8})
        self.sim.step(1)
        self.sim.event({'type':'touch','intensity':.05,'duration':3})
        self.sim.step(1)
        self.assertEqual(self.sim.pets[0].mind.attention['target'],'novelty')
        self.sim.event({'type':'noise','intensity':1,'suddenness':1,'duration':8,'x':.9})
        self.sim.step(1)
        self.assertEqual(self.sim.pets[0].mind.attention['target'],'noise')

    def test_sequence_prediction_and_omission(self):
        self.sim.scenario_start('prediction');self.sim.step(160)
        mind=self.sim.pets[0].mind
        self.assertGreaterEqual(mind.transitions['touch']['owner_arrive']['count'],4)
        self.assertGreaterEqual(mind.prediction['missed'],1)
        self.assertTrue(mind.losses)

    def test_repair_stops_after_two_attempts(self):
        p=self.sim.pets[0]
        p.mind.phrase_heard(0,0)
        for now in range(1,30):p.mind.tick(p.state,p.traits,now,'idle')
        self.assertEqual(p.mind.repair['attempts'],2)
        self.assertEqual(p.mind.repair['stage'],'cooldown')
        self.assertEqual(len(p.mind.voice_requests),2)

    def test_explicit_feedback_changes_choice_values_once(self):
        self.sim.event({'type':'touch'});self.sim.step(1)
        p=self.sim.pets[0];d=p.mind.last_choice
        self.sim.learn({'action':'feedback','pet_id':p.id,'decision_id':d['id'],'reward':1})
        self.assertGreater(p.mind.bonus(d['action']),0)
        counts={k:v['count'] for k,v in p.mind.values.items()}
        self.sim.learn({'action':'consolidate','pet_id':p.id})
        self.assertEqual(counts,{k:v['count'] for k,v in p.mind.values.items()})
        with self.assertRaises(ValueError):self.sim.learn({'action':'feedback','pet_id':p.id,'decision_id':d['id'],'reward':1})

    def test_frozen_model_does_not_learn_until_explicit_unfreeze(self):
        self.sim.step(1);p=self.sim.pets[0]
        self.sim.learn({'action':'configure','pet_id':p.id,'frozen':True})
        self.sim.learn({'action':'feedback','pet_id':p.id,'decision_id':p.mind.last_choice['id'],'reward':1})
        self.assertEqual(p.mind.values,{})
        with self.assertRaises(ValueError):self.sim.learn({'action':'consolidate','pet_id':p.id})
        self.sim.learn({'action':'configure','pet_id':p.id,'frozen':False})
        self.sim.learn({'action':'consolidate','pet_id':p.id})
        self.assertEqual(len(p.mind.values),1)

    def test_skills_need_repeated_positive_evidence_and_can_interrupt(self):
        p=self.sim.pets[0];m=p.mind;m.last_context='touch'
        for now in range(3):
            m.decision('touch',now);m.feedback(m.last_choice['id'],1,now)
        self.sim.event({'type':'touch'})
        self.assertIsNotNone(m.skill_execution)
        m.tick(p.state,p.traits,2,'touch')
        self.assertEqual(m.skill_execution['stage'],'respond')
        p.state['stress']=.9;m.tick(p.state,p.traits,3,'touch')
        self.assertIsNone(m.skill_execution)

    def test_language_acoustic_learning_and_context_are_separate(self):
        data={'type':'utterance','label':'晚安','mode':'simulated','context':'none','pet_id':'0'}
        for _ in range(6):self.sim.event(data)
        p=self.sim.pets[0]
        self.assertEqual(len(p.language.phrases),1)
        self.assertGreater(p.language.last['confidence'],.5)
        self.assertIsNone(p.language.intent())
        for _ in range(4):self.sim.event({**data,'context':'rest'})
        self.assertEqual(p.language.intent()['context'],'rest')
        voice_before=dict(p.voice.profile)
        self.sim.vocalize({'pet_id':'0','kind':'phrase','phrase_id':'p1'})
        self.assertEqual(p.voice.profile,voice_before)
        self.assertTrue(self.sim.audio('0',p.voice.last['id']).startswith(b'RIFF'))

    def test_microphone_and_simulated_templates_do_not_mix(self):
        f=simulated_features('hello');language=Language()
        language.hear(f,'hello','none',0,.5,True,'simulated')
        result=language.hear(f,'','none',1,.5,True,'microphone')
        self.assertIsNone(result['phrase_id'])

    def test_ambiguous_acoustic_templates_have_low_recognition_confidence(self):
        f=simulated_features('same sound');language=Language()
        for label in ('word one','word two'):
            for i in range(8):language.hear(f,label,'none',i,.5,True,'microphone')
        result=language.hear(f,'','none',10,.5,True,'microphone')
        self.assertLess(result['confidence'],.1)

    def test_invalid_multi_parameter_edit_does_not_partially_apply(self):
        old=self.sim.randomness
        with self.assertRaises(ValueError):
            self.sim.edit({'randomness':.9,'pet_id':'0','traits':{'curiosity':2}})
        self.assertEqual(self.sim.randomness,old)

    def test_unlabelled_unknown_does_not_create_false_word(self):
        self.sim.event({'type':'utterance','label':'','mode':'microphone','features':simulated_features('unknown')})
        self.assertEqual(self.sim.pets[0].language.phrases,{})

    def test_repeated_unlabelled_microphone_pattern_can_be_discovered_without_meaning(self):
        example={'type':'utterance','label':'','mode':'microphone','features':simulated_features('a repeated sound'),'pet_id':'0'}
        for _ in range(3):self.sim.event(example)
        language=self.sim.pets[0].language
        self.assertEqual(len(language.phrases),1)
        self.assertEqual(language.phrases['p1']['count'],3)
        self.assertEqual(language.phrases['p1']['contexts'],{})
        self.assertIsNone(language.intent())
        self.sim.learn({'action':'rename_phrase','pet_id':'0','phrase_id':'p1','label':'晚安'})
        self.assertEqual(language.phrases['p1']['label'],'晚安')

    def test_candidates_bounded_and_keep_voice_identity(self):
        p=self.sim.pets[0];profile=dict(p.voice.profile)
        self.sim.learn({'action':'search','pet_id':p.id})
        self.assertEqual(len(p.mind.candidates),12)
        for c in p.mind.candidates:
            self.assertIsNone(c['estimated_score'])
            for v in c['style'].values():self.assertTrue(.65<=v<=1.25)
        self.sim.learn({'action':'apply','pet_id':p.id,'candidate_id':0})
        self.assertEqual(p.voice.profile,profile)

    def test_twins_benchmark_is_separate_and_causal(self):
        before=json.dumps([p.checkpoint() for p in self.sim.pets],sort_keys=True)
        self.sim.learn({'action':'experiment'})
        self.assertEqual(before,json.dumps([p.checkpoint() for p in self.sim.pets],sort_keys=True))
        reports=self.sim.experiment_report['reports']
        self.assertNotEqual(reports[0]['choice'],reports[1]['choice'])
        self.assertTrue(all(r['test_accuracy']==1 for r in reports))

    def test_learned_values_change_actual_arbitration_and_disable_restores_baseline(self):
        baseline=Creature('0','independent',42)
        learned=Creature('0','independent',42)
        for p in (baseline,learned):p.mind.last_context='touch'
        for trial in range(12):
            for action in ('play','observe'):
                now=trial*2+(action=='observe')
                learned.mind.decision(action,now)
                learned.mind.feedback(learned.mind.last_choice['id'],1 if action=='play' else -1,now)
        baseline.choose(40,0);learned.choose(40,0)
        self.assertEqual(learned.behavior,'play')
        self.assertNotEqual(baseline.behavior,learned.behavior)
        learned.mind.enabled=False;learned.until=0;learned.choose(41,0)
        self.assertEqual(learned.behavior,baseline.behavior)

    def test_policy_rollback_preserves_experiences_and_voice(self):
        self.sim.step(1);p=self.sim.pets[0]
        original=dict(p.voice.profile)
        self.sim.learn({'action':'feedback','pet_id':'0','decision_id':p.mind.last_choice['id'],'reward':1})
        self.assertTrue(p.mind.values)
        self.sim.learn({'action':'rollback','pet_id':'0'})
        self.assertFalse(p.mind.values)
        self.assertEqual(len(p.mind.feedback_records),1)
        self.assertEqual(p.voice.profile,original)

    def test_checkpoint_restores_random_streams_voice_words_and_rated_alias(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'state.sqlite3'
            a=Simulation(path)
            a.event({'type':'utterance','label':'晚安','context':'rest'})
            a.step(20);a.vocalize({'kind':'greet'})
            a.checkpoint();saved=a.snapshot();a.db.close()
            b=Simulation(path)
            self.assertEqual(b.snapshot(),saved)
            d=b.pets[0].mind.last_choice
            b.learn({'action':'feedback','pet_id':'0','decision_id':d['id'],'reward':1})
            self.assertTrue(b.pets[0].mind.last_choice['rated'])
            b.checkpoint()
            c=Simulation(path)
            b.step(60);c.step(60)
            self.assertEqual(b.snapshot(),c.snapshot())
            b.db.close();c.db.close()


if __name__=='__main__':unittest.main()
