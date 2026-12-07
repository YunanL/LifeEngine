"""Two display eyes and one vibration motor: parameterized virtual body only."""
import random
from .eyes import eye_appearance, auto_mode


class VirtualBody:
    def __init__(self, seed):
        self.rng = random.Random(seed + 2000)
        self.x, self.y = 0.0, 0.0
        self.target_x, self.target_y = 0.0, 0.0
        self.next_blink = 6
        self.blink_id = 0
        self.eye_mode = "auto"
        self.eye_style = "organic"
        self.last_now = 0
        self.held_mode = None
        self.pose_until = 0
        self.reaction_mode = None
        self.reaction_until = 0
        self.reaction_id = 0

    def appearance(self,state,traits,behavior,owner):
        mode=self.eye_mode
        if mode=="auto":
            desired=self.reaction_mode if self.reaction_mode and self.last_now<self.reaction_until else auto_mode(state,traits,behavior,owner)
            if behavior=="sleep":desired="asleep"
            urgent=desired in ("asleep","startled","tinyeyes","pinpoint","annoyed","wary")
            if not self.held_mode or self.last_now>=self.pose_until or (urgent and desired!=self.held_mode):
                self.held_mode=desired;self.pose_until=self.last_now+12
            mode=self.held_mode
        result=eye_appearance(state,traits,behavior,owner,mode,self.eye_style)
        result['mode_control']=self.eye_mode
        result['reaction_id']=self.reaction_id
        return result

    def react(self,event,appraisal,state,traits,behavior,owner,now):
        kind=event['type'];threat=appraisal['threat']
        if kind=='noise' and event['suddenness']>.8 and event['intensity']>.65: mode='tinyeyes'
        elif threat>.45 or state['stress']>.65: mode='pinpoint'
        elif kind=='novelty': mode='dilated' if state['security']>.6 and state['stress']<.5 and event['novelty']>.8 else 'asymmetric'
        elif kind=='play': mode='dilated' if event['intensity']<.8 and state['security']>.55 else 'wary' if state['security']<.48 else 'excited'
        elif kind=='touch': mode='affectionate' if state['trust']>.55 else 'happy'
        elif kind=='owner_arrive': mode='dilated' if state['trust']>.5 else 'curious'
        elif kind in ('motion','utterance'): mode='asymmetric'
        elif kind=='bedtime': mode='sleepy'
        elif kind in ('quiet','charge'): mode='neutral'
        else: return
        self.last_now=now;self.reaction_mode=mode;self.reaction_until=now+12
        self.held_mode=mode;self.pose_until=now+12;self.reaction_id+=1

    def refresh_eyes(self, expression, state, traits, behavior, owner):
        expression["eyes"].update(self.appearance(state,traits,behavior,owner))
        expression["eyes"]["openness"] = round((expression["eyes"]["left"]["openness"]+expression["eyes"]["right"]["openness"])/2,3)

    def update(self, state, traits, behavior, now, randomness, owner, attention=None):
        s, p, b = state, traits, behavior
        self.last_now=now
        amplitude = (.25+.75*p["expressiveness"])*(.4+.6*s["arousal"])
        # Attention moves with inertia. Random saccades only occur during visual activity.
        tx,ty = (0.0, -.05) if owner and b in ("touch","socialize") else (self.target_x,self.target_y)
        if b in ("observe","explore","idle") and now%4==0:
            tx = self.rng.uniform(-1,1)*randomness*(.3+.7*p["curiosity"])
            ty = self.rng.uniform(-.4,.4)*randomness
        if b in ("sleep","rest"):
            tx,ty = 0,.18
        elif attention:
            tx,ty=attention["x"],attention["y"]
        self.target_x,self.target_y = tx,ty
        self.x += max(-.18,min(.18,(tx-self.x)*.45))
        self.y += max(-.12,min(.12,(ty-self.y)*.45))
        openness = .72+.25*s["arousal"]-.22*s["sleep_pressure"]
        if b=="sleep": openness = 0
        elif b=="rest": openness = .30
        elif b=="touch": openness = .48+.15*s["stress"]
        elif b=="withdraw": openness = .97
        blink = now>=self.next_blink and b!="sleep"
        if blink:
            self.blink_id += 1
            self.next_blink = now+round(6+6*(1-s["arousal"])+randomness*self.rng.uniform(-1,2))
        eyes = {"gaze_x":round(self.x,3),"gaze_y":round(self.y,3),
                "openness":round(max(0,min(1,openness)),3),
                "pupil_size":round(.40+.25*s["arousal"]+.10*s["security"],3),
                "blink_id":self.blink_id,"blink_duration_ms":190,
                "label":"闭眼" if b=="sleep" else "半睁休息" if b=="rest" else "警觉张眼" if b=="withdraw" else "柔和注视" if b=="touch" else "关注主人" if b=="socialize" else "缓慢扫视"}
        eyes.update(self.appearance(s,p,b,owner))
        eyes["openness"] = round((eyes["left"]["openness"]+eyes["right"]["openness"])/2,3)
        pattern, strength, on_ms, off_ms = "安静",0,0,1000
        if b=="touch" and s["stress"]<.55:
            pattern,strength,on_ms,off_ms = "舒适呼噜", .20*amplitude,240,560
        elif b=="play":
            pattern,strength,on_ms,off_ms = "兴奋短脉冲", .45*amplitude,110,390
        elif b=="withdraw":
            pattern,strength,on_ms,off_ms = "警觉双脉冲", .40*amplitude,90,1710
        elif b=="socialize" and owner and s["social"]>.3:
            pattern,strength,on_ms,off_ms = "轻触式招呼", .25*amplitude,130,1870
        segments = ([{"duration_ms":on_ms,"intensity":round(strength,3)},
                     {"duration_ms":off_ms,"intensity":0}] if strength else [{"duration_ms":1000,"intensity":0}])
        if pattern=="警觉双脉冲":
            segments = [{"duration_ms":90,"intensity":round(strength,3)}, {"duration_ms":110,"intensity":0},
                        {"duration_ms":90,"intensity":round(strength*.75,3)}, {"duration_ms":1710,"intensity":0}]
        return {"eyes":eyes,"vibration":{"pattern":pattern,"peak":round(strength,3),"segments":segments,
                "period_ms":sum(x["duration_ms"] for x in segments),
                "duty_cycle":round(sum(x["duration_ms"] for x in segments if x["intensity"]>0)/sum(x["duration_ms"] for x in segments),3)},
                "amplitude":round(amplitude,3)}
