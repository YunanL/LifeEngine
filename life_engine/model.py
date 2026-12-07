"""Experimental artificial-life model; all coefficients are engineering hypotheses."""
from __future__ import annotations

import math
import random
from collections import deque
from .body import VirtualBody
from .mind import Mind
from .language import Language
from .voice import Voice
from .eyes import eye_appearance
from . import physiology

TRAITS = {
    "curiosity": ("好奇倾向", "新奇信息的吸引力与探索需求增长"),
    "sociability": ("社交倾向", "互动需求增长及主动关注主人的倾向"),
    "boldness": ("大胆程度", "未知刺激的威胁评价与接近意愿"),
    "activity": ("活跃倾向", "活动偏好与能量消耗"),
    "sensitivity": ("刺激敏感度", "对外界刺激的反应幅度"),
    "patience": ("耐心", "单调耐受和持续互动的耐受"),
    "playfulness": ("玩耍倾向", "玩耍的吸引力与满足程度"),
    "adaptability": ("适应速度", "安全经验的习惯化及压力恢复"),
    "expressiveness": ("表达倾向", "眼神、叫声和振动的表达幅度"),
    "persistence": ("专注持久度", "注意恢复与行为保持时间"),
}
STATES = {
    "energy": ("能量", "活动资源；休息恢复、活动消耗", "#67d5a4"),
    "exploration": ("探索需求", "未满足的信息获取需求", "#b9a5ff"),
    "social": ("社交需求", "未满足的互动需求，并非亲密程度", "#eda4cb"),
    "security": ("安全感", "环境可预测、可应对的估计", "#8cc8fa"),
    "arousal": ("唤醒度", "当前清醒、兴奋或警觉程度", "#f3c77d"),
    "comfort": ("舒适度", "身体与感官的舒适程度", "#a9db9b"),
    "stress": ("压力", "刺激负担的累积，恢复需要时间", "#f68d8d"),
    "boredom": ("无聊程度", "单调积累，观察、探索和玩耍可缓解", "#aab6c8"),
    "attention": ("注意资源", "用于持续处理刺激的资源", "#83d4d6"),
    "sleep_pressure": ("睡眠压力", "清醒积累，睡眠消退", "#bdaed3"),
    "mood": ("愉悦度", "近期评价与身体状态形成的缓慢情绪基调", "#f0af85"),
    "trust": ("主人信任", "主人相关安全经验形成的长期估计", "#d1ca8b"),
    "familiarity": ("主人熟悉度", "共同相处与互动累积，变化较慢", "#a6b9eb"),
}
PRESETS = {
    "adventurer": ("好奇冒险型", [.92,.50,.85,.85,.48,.35,.80,.75,.75,.55]),
    "companion": ("温和亲近型", [.50,.92,.52,.42,.62,.80,.65,.65,.65,.72]),
    "observer": ("谨慎观察型", [.78,.35,.20,.30,.88,.75,.35,.30,.35,.85]),
    "independent": ("安静独立型", [.35,.18,.65,.22,.30,.85,.25,.65,.25,.80]),
    "playful": ("活泼顽皮型", [.80,.78,.65,.95,.65,.20,.98,.60,.95,.25]),
    "sensitive": ("敏感慢热型", [.55,.60,.22,.35,.95,.65,.40,.20,.70,.65]),
}
EVENTS = {
    "owner_arrive": "主人出现", "owner_leave": "主人离开", "touch": "触摸",
    "noise": "环境声音", "novelty": "新奇物体", "motion": "身体摇晃",
    "play": "邀请玩耍", "quiet": "恢复安静", "charge": "补充电量",
    "utterance":"听到话语", "bedtime":"睡前情境", "voice_echo":"自身声音回传",
}
BEHAVIORS = {"idle":"发呆", "observe":"观察", "explore":"探索", "rest":"休息",
             "sleep":"睡眠", "socialize":"关注主人", "touch":"回应触摸",
             "play":"玩耍", "withdraw":"回避刺激"}


def clamp(x):
    return max(0.0, min(1.0, x))


def preset_traits(key):
    return dict(zip(TRAITS, PRESETS[key][1]))


class Creature:
    def __init__(self, identifier, preset, seed, traits=None):
        self.id, self.preset = identifier, preset
        self.name = PRESETS[preset][0]
        self.traits = preset_traits(preset)
        self.traits.update(traits or {})
        self.rng = random.Random(seed)
        self.body = VirtualBody(seed)
        self.mind = Mind(seed)
        self.language = Language()
        self.voice = Voice(f"{seed}:{preset}:{identifier}")
        self.state = dict(zip(STATES, [.78,.45,.35,.75,.35,.75,.12,.18,.80,.15,.62,.35,.10]))
        self.physiology = physiology.initial()
        self.owner = False
        self.habituation = {}
        self.touch_preference = .5
        self.active = []
        self.behavior = "idle"
        self.until = 0
        self.reason = "等待首次行为仲裁"
        self.scores = {}
        self.noise = 0.0
        self.gaze = 0.0
        self.expression = self.body.update(self.state,self.traits,self.behavior,0,0,self.owner)
        self.expression["voice"]=self.voice.last
        self.last_appraisal = None
        self.history = deque(maxlen=600)
        self.records = deque(maxlen=40)
        self.record(0)

    def add(self, key, amount):
        self.state[key] = clamp(self.state[key] + amount)

    def receive(self, event, now, randomness):
        s, p = self.state, self.traits
        before = dict(s)
        kind, intensity = event["type"], event["intensity"]
        if event["source"]=="self" or kind=="voice_echo":
            self.mind.log(now,"self","自声／自身振动已归因，未更新外界需求和语言模型",event=kind)
            return {"time":now,"type":kind,"label":EVENTS[kind],"novelty":0,"threat":0,
                    "social_value":0,"load":0,"known":1,"gain":0,"delta":{},"ignored_self":True}
        wake = physiology.disturb(self.physiology,s,p,event,now,self.rng)
        if wake and not wake["woke"] and self.physiology["mode"]=="sleeping":
            # Unnoticed input cannot also produce a startled face, voice or active load.
            if kind=="charge":
                self.active.append({"event":dict(event),"remaining":event["duration"],"threat":0,"gain":1,"social_value":0})
            elif kind=="quiet":
                self.active=[a for a in self.active if a["event"]["type"] not in ("noise","motion","novelty")]
            if kind=="owner_arrive":self.owner=True
            elif kind=="owner_leave":self.owner=False
            appraisal={"time":now,"type":kind,"label":EVENTS[kind],"novelty":0,
                       "threat":0,"social_value":0,"load":0,"known":0,"gain":0,
                       "delta":{},"ignored_sleep":True,**wake}
            self.last_appraisal=appraisal;self.records.appendleft(appraisal)
            return appraisal
        if wake and wake["woke"]:
            self.behavior="observe";self.until=now+6
            self.add("arousal",.08)
            self.body.reaction_mode=None;self.body.held_mode=None
        key = kind + ":" + event["source"]
        known = self.habituation.get(key, 0)
        novelty = event["novelty"] * (1 - known)
        jitter = 1 + randomness * .22 * self.rng.uniform(-1, 1)
        gain = (.45 + p["sensitivity"]) * jitter
        threat = intensity * (.25 + .75 * event["suddenness"]) * (1 - .7*p["boldness"])
        threat *= (1 - .55*known) * (1 + .25*s["stress"])
        social_value = 0.0
        load = intensity * gain
        if kind == "owner_arrive":
            self.owner = True
            threat *= .25 * (1 - s["trust"])
            social_value = intensity * (.25 + .75*s["trust"])
            self.add("security", .08*social_value)
            self.add("mood", .08*social_value*p["sociability"])
            self.add("arousal", .10*social_value)
        elif kind == "owner_leave":
            self.owner = False
            self.active = [a for a in self.active if a["event"]["type"] not in ("touch", "play") or a["event"]["source"] != "owner"]
            self.add("social", .08*p["sociability"])
        elif kind in ("noise", "motion", "novelty"):
            if kind == "novelty":
                threat *= .5
            self.add("security", -.23*threat*gain)
            self.add("stress", .18*threat*gain)
            self.add("arousal", .22*load)
            self.add("attention", -.09*load)
            self.add("exploration", .17*novelty*p["curiosity"]*(1 if self.physiology["mode"]=="alert" else .12))
        elif kind in ("touch", "play"):
            familiar = s["trust"] if event["source"] == "owner" else .12
            # Gentle predictable contact can be positive; grabbing/overload is aversive.
            social_value = (1 - intensity*.6) * (.25 + .75*familiar)
            threat *= .4 + .6*(1-familiar)
            self.add("arousal", .08*load)
        elif kind == "quiet":
            self.active = [a for a in self.active if a["event"]["type"] not in ("noise", "motion", "novelty")]
            self.add("security", .02)
            threat, load = 0, 0
        elif kind == "charge":
            threat, load = 0, 0
        elif kind=="utterance":
            threat=0
            self.add("arousal",.025*gain)
        elif kind=="bedtime":
            threat=0
            self.add("sleep_pressure",.08)
            self.add("comfort",.02)
        if kind in ("bedtime","play","owner_arrive","touch"):
            self.language.associate({"bedtime":"rest","play":"play","owner_arrive":"greet","touch":"touch"}[kind],now,self.mind.enabled and not self.mind.frozen)
        if kind in ("touch", "play", "noise", "motion", "novelty", "charge"):
            self.active.append({"event":dict(event), "remaining":event["duration"],
                                "threat":threat, "gain":gain, "social_value":social_value})
        # Learn safe familiarity only for non-threatening exposures. Harsh exposures do not train fear away.
        if kind in ("noise", "motion", "novelty", "touch", "play") and threat < .35:
            self.habituation[key] = clamp(known + .04*(.2+p["adaptability"])*(1-known))
        appraisal = {"time":now, "type":kind, "label":EVENTS[kind], "novelty":novelty,
                     "threat":threat, "social_value":social_value, "load":load,
                     "known":known, "gain":gain,
                     "delta":{k:round(s[k]-before[k],5) for k in s if abs(s[k]-before[k])>.000001}}
        if wake:appraisal.update(wake)
        self.last_appraisal = appraisal
        self.records.appendleft(appraisal)
        had_expectation=self.mind.expectation is not None
        self.mind.external(event,appraisal,now)
        if had_expectation:
            self.add("arousal",.025*self.mind.prediction["surprise"])
            appraisal["prediction_surprise"]=self.mind.prediction["surprise"]
            appraisal["delta"]={k:round(s[k]-before[k],5) for k in s if abs(s[k]-before[k])>.000001}
            self.until=min(self.until,now+2)
        if self.physiology["mode"]=="alert":
            self.body.react(event,appraisal,s,p,self.behavior,self.owner,now)
        else:
            self.body.last_now=now;self.body.reaction_mode=None
            self.body.held_mode="wary" if threat>.45 else "sleepy"
            self.body.pose_until=now+12;self.body.reaction_id+=1
        self.expression["eyes"]["physiology_mode"]=self.physiology["mode"]
        self.body.refresh_eyes(self.expression,s,p,self.behavior,self.owner)
        # Stimulus responses are immediate, including while the simulator is paused.
        # They use the same fixed voice profile and are never fed back as demonstrations.
        voice_kind = {
            "owner_arrive":"greet", "owner_leave":"inquire", "noise":"alarm",
            "motion":"inquire", "novelty":"inquire", "touch":"coo", "play":"chirp",
            "quiet":"coo", "charge":"coo", "utterance":"inquire", "bedtime":"sleep",
        }.get(kind)
        if voice_kind:
            if threat>.45 and kind in ("noise","motion","novelty","touch","play"):
                voice_kind="alarm"
            elif kind=="noise" and threat<.25:
                voice_kind="inquire"
            self.voice.utter(voice_kind,now,s["arousal"],gain=self.mind.style["vocal_gain"]*(1 if self.physiology["mode"]=="alert" else .45))
            self.expression["voice"]=self.voice.last
            self.mind.log(now,"intent","外界刺激触发即时叫声，不作为学习示范或奖励",voice_id=self.voice.sequence)
        return appraisal

    def step(self, now, randomness):
        s, p = self.state, self.traits
        # Slow correlated noise: variability has continuity; no independent random animations.
        self.noise = .88*self.noise + randomness*.018*self.rng.uniform(-1,1)
        self.add("exploration", .0015*(.2+p["curiosity"])*(1 if self.physiology["mode"]=="alert" else .08))
        self.add("social", .0012*(.1+p["sociability"]))
        self.add("boredom", .0017*(1.2-p["patience"])*(1 if self.behavior in ("idle","rest") else .2))
        self.add("sleep_pressure", -.0008 if self.behavior == "sleep" else .0003)
        self.add("security", (.82-s["security"])*.005*(.3+p["adaptability"]))
        self.add("stress", -.0022*(.3+p["adaptability"])*s["security"])
        self.add("comfort", (.78-s["comfort"])*.003)
        self.add("arousal", ((.2+.2*p["activity"])-s["arousal"])*.015 + self.noise*.12)
        self.add("attention", .002*(.3+p["persistence"])-s["stress"]*.001)
        if self.owner:
            self.add("familiarity", .000018*(1-s["familiarity"]))
        # Active stimulus effects integrate per simulated second; duration has real meaning.
        for a in self.active:
            e, threat, gain = a["event"], a["threat"], a["gain"]
            intensity, kind = e["intensity"], e["type"]
            if kind in ("touch", "play"):
                overload = max(0, intensity-(.50+.25*p["patience"])) * gain
                overload += max(0,.30-s["attention"])*.6
                benefit = a["social_value"] * (1-s["stress"]*.5)
                quality = benefit - 2*overload - threat*.4
                self.add("comfort", .012*quality)
                self.add("social", -.014*max(0,quality))
                self.add("stress", .018*overload - .007*max(0,quality))
                self.add("security", .004*quality)
                self.add("attention", -.003*intensity*gain)
                if e["source"] == "owner":
                    self.add("trust", .0007*quality)
                    self.add("familiarity", .00025*max(0,quality))
                    self.touch_preference = clamp(self.touch_preference + .0009*quality)
            elif kind in ("noise", "motion", "novelty"):
                self.add("stress", .005*threat*gain)
                self.add("security", -.003*threat*gain)
                self.add("comfort", -.004*intensity*gain if kind == "motion" else -.001*intensity)
                self.add("attention", -.002*intensity*gain)
            elif kind == "charge":
                self.add("energy", .012*intensity)
            a["remaining"] -= 1
        self.active = [a for a in self.active if a["remaining"] > 0]
        previous_behavior=self.behavior
        self.mind.tick(s,p,now,self.behavior)
        previous_phase=self.physiology["mode"]
        physiology.advance(self.physiology,s,now,self.behavior)
        if previous_phase!=self.physiology["mode"]:
            self.body.reaction_mode=None;self.body.held_mode=None
            self.body.pose_until=0;self.body.reaction_id+=1
        self.choose(now, randomness)
        self.feedback()
        target = clamp(.18+.32*s["comfort"]+.27*s["security"]+.16*s["energy"]-.35*s["stress"]-.10*s["boredom"])
        self.add("mood", (target-s["mood"])*.025)
        self.gaze += ((self.noise*12 if self.behavior in ("observe","explore") else 0)-self.gaze)*.2
        target=self.mind.attention if self.mind.attention["target"]!="internal" else None
        self.expression = self.body.update(s,p,self.behavior,now,randomness,self.owner,target)
        self.expression["eyes"]["physiology_mode"]=self.physiology["mode"]
        if self.physiology["mode"]=="alert" and self.body.eye_mode=="auto" and self.mind.repair["stage"]=="waiting" and self.behavior not in ("sleep","rest","withdraw"):
            self.expression["eyes"].update(eye_appearance(s,p,self.behavior,self.owner,"confused",self.body.eye_style))
            self.expression["eyes"]["mode_control"]="auto"
            self.expression["eyes"]["openness"]=round((self.expression["eyes"]["left"]["openness"]+self.expression["eyes"]["right"]["openness"])/2,3)
        style=self.mind.style
        for segment in self.expression["vibration"]["segments"]:
            segment["intensity"]=round(min(.6,segment["intensity"]*style["pulse_scale"]),3)
        self.expression["vibration"]["peak"]=max(x["intensity"] for x in self.expression["vibration"]["segments"])
        requested=self.mind.voice_requests.pop(0) if self.mind.voice_requests else None
        natural={"touch":"coo","play":"chirp","withdraw":"alarm","socialize":"greet"}.get(self.behavior) if previous_behavior!=self.behavior else None
        phrase=None
        last_heard=self.language.last
        if last_heard and last_heard.get("phrase_id") and last_heard["confidence"]>.4 and now-last_heard["time"]<=2:
            phrase=self.language.phrases[last_heard["phrase_id"]]
            requested="phrase"
        if (requested or natural) and now-self.voice.last_time>=10 and self.behavior not in ("sleep","rest") and s["energy"]>.18:
            kind="alarm" if s["stress"]>.65 else requested or natural
            self.voice.utter(kind,now,s["arousal"],phrase if kind=="phrase" else None,style["vocal_gain"])
            self.mind.log(now,"intent","产生受限声带发声意图；自声不会作为主人示范",voice_id=self.voice.sequence)
        self.expression["voice"]=self.voice.last
        self.record(now)

    def choose(self, now, randomness):
        s,p = self.state,self.traits
        forced=physiology.forced_behavior(self.physiology,s,now)
        if forced:
            if self.behavior!=forced:self.mind.decision(forced,now)
            self.behavior=forced;self.until=now+1
            self.scores={forced:1.0}
            self.reason=f"{physiology.LABELS[self.physiology['mode']]}：{self.physiology['reason']}"
            return
        kinds = {a["event"]["type"] for a in self.active}
        scores = {
            "idle": .22+.22*p["patience"]+.15*(1-p["activity"]),
            "observe": .22+.28*s["exploration"]+.18*p["curiosity"]+.15*(1-s["security"]),
            "explore": .10*p["curiosity"]+(s["exploration"]*.65+s["boredom"]*.4+p["curiosity"]*.25)*s["energy"]*s["security"],
            "rest": (1-s["energy"])*.85+s["stress"]*.35+(1-s["attention"])*.4+.12*(1-p["activity"]),
            "sleep": s["sleep_pressure"]*.9+(1-s["energy"])*.7-.35*s["arousal"],
            "withdraw": (1-s["security"])*.85+s["stress"]*.7,
        }
        if self.owner:
            scores["socialize"] = (s["social"]*.75+p["sociability"]*.25)*(.4+.6*s["trust"])
        if self.mind.expectation:
            scores["observe"]+=.10*self.mind.expectation["confidence"]
        if self.mind.repair["stage"]=="waiting":
            scores["observe"]+=.10
        if s["security"]>.65 and s["stress"]<.3:
            scores.pop("withdraw",None)
        if "touch" in kinds:
            scores["touch"] = (.38+.28*p["sociability"]+.25*self.touch_preference)*s["comfort"]*(1-.7*s["stress"])
            if self.mind.attention["target"] not in ("touch","internal"):
                scores["touch"]*=.55
        if "play" in kinds or s["security"]>.6 and s["energy"]>.35:
            scores["play"] = (p["playfulness"]*.36+s["boredom"]*.4+(.3 if "play" in kinds else 0))*s["energy"]*(1-s["stress"])
        intent=self.language.intent()
        if intent and self.language.last and now-self.language.last["time"]<12:
            action={"rest":"rest","play":"play","greet":"socialize","touch":"touch"}.get(intent["context"])
            if action in scores: scores[action]+=.18*intent["confidence"]
        for action in scores:
            scores[action]+=self.mind.bonus(action)
        execution=self.mind.skill_execution
        if execution and execution["action"] in scores: scores[execution["action"]]+=.12
        # Feasibility and safety take precedence over stochastic selection.
        if s["energy"]<.15:
            scores = {k:v for k,v in scores.items() if k in ("sleep","rest","withdraw")}
        elif s["security"]<.3 or s["stress"]>.75:
            scores = {k:v for k,v in scores.items() if k in ("withdraw","rest","observe")}
        if s["sleep_pressure"]<.30 and s["energy"]>.25:
            scores.pop("sleep",None)
        scores.pop("sleep",None)
        urgent = s["energy"]<.12 or s["security"]<.28 or s["stress"]>.8
        self.scores = {k:round(v,4) for k,v in sorted(scores.items(),key=lambda x:-x[1])}
        if not urgent and now<self.until and self.behavior in scores:
            return
        if urgent:
            chosen = "rest" if s["energy"]<.12 else "withdraw"
        elif randomness == 0:
            chosen = max(scores,key=scores.get)
        else:
            temp = .025+.14*randomness
            top = max(scores.values())
            weights = [math.exp((v-top)/temp) for v in scores.values()]
            chosen = self.rng.choices(list(scores),weights=weights)[0]
        self.behavior = chosen
        self.mind.decision(chosen,now)
        duration = (5+12*p["persistence"])*self.mind.style["gaze_hold"]
        if chosen in ("rest","sleep"):
            duration *= 2
        self.until = now+max(3,round(duration*(1+randomness*self.rng.uniform(-.25,.25))))
        drivers = sorted({"探索需求":s["exploration"],"社交需求":s["social"] if self.owner else 0,
                          "恢复需求":1-s["energy"],"压力":s["stress"],"无聊":s["boredom"],
                          "安全需求":1-s["security"]}.items(),key=lambda x:-x[1])[:2]
        self.reason = "、".join(f"{k} {v:.0%}" for k,v in drivers)+f"；{BEHAVIORS[chosen]}评分 {scores.get(chosen,0):.2f}，保持至 {self.until}s"

    def feedback(self):
        p,s,b = self.traits,self.state,self.behavior
        self.add("energy", -.00025*(.5+p["activity"]))
        if b in ("rest","sleep"):
            self.add("energy", .0012 if b=="sleep" else .0008)
            self.add("attention", .004)
            self.add("arousal", -.006)
        elif b=="explore":
            self.add("energy", -.0008)
            self.add("exploration", -.009*(.4+p["curiosity"]))
            self.add("boredom", -.007)
            self.add("attention", -.0015)
        elif b=="observe":
            self.add("exploration", -.002)
            self.add("boredom", -.0015)
        elif b=="play":
            self.add("energy", -.0012)
            self.add("boredom", -.012*(.3+p["playfulness"]))
            self.add("comfort", .0015)
        elif b=="socialize" and self.owner:
            self.add("social", -.005*(.3+p["sociability"]))
            self.add("comfort", .001)
        elif b=="withdraw":
            # Retreat only helps once the intrusive stimulus has stopped.
            if not any(a["event"]["type"] in ("noise","motion","touch") for a in self.active):
                self.add("security", .003)
                self.add("stress", -.003)

    def record(self, now):
        self.history.append({"time":now, **{k:round(v,5) for k,v in self.state.items()}, "behavior":self.behavior})

    def snapshot(self):
        s = self.state
        return {"id":self.id,"name":self.name,"preset":self.preset,"traits":self.traits,
                "state":s,"owner":self.owner,"behavior":self.behavior,"reason":self.reason,
                "scores":self.scores,"expression":self.expression,"until":self.until,
                "physiology":physiology.snapshot(self.physiology,self.history[-1]["time"] if self.history else 0),
                "mind":self.mind.snapshot(),"voice":self.voice.snapshot(),"language":self.language.snapshot(),
                "pad":{"pleasure":2*s["mood"]-1,"arousal":2*s["arousal"]-1,
                       "dominance":2*(.65*s["security"]+.35*self.traits["boldness"])-1},
                "memory":{"habituation":self.habituation,"touch_preference":self.touch_preference},
                "appraisal":self.last_appraisal,"records":list(self.records),"history":list(self.history),
                "active":[{"label":EVENTS[a["event"]["type"]],"remaining":a["remaining"]} for a in self.active]}

    def checkpoint(self):
        excluded={"rng","body","mind","voice","language","history","records"}
        return {"fields":{k:v for k,v in self.__dict__.items() if k not in excluded},
                "rng":self.rng.getstate(),"body":{k:v for k,v in self.body.__dict__.items() if k!="rng"},
                "body_rng":self.body.rng.getstate(),"mind":{k:v for k,v in self.mind.__dict__.items() if k!="rng"},
                "mind_rng":self.mind.rng.getstate(),"voice":self.voice.__dict__,"language":self.language.__dict__,
                "history":list(self.history),"records":list(self.records)}

    @classmethod
    def restore(cls,data):
        def tuples(value): return tuple(tuples(v) for v in value) if isinstance(value,list) else value
        fields=data["fields"]
        pet=cls(fields["id"],fields["preset"],42)
        pet.__dict__.update(fields)
        if "physiology" not in fields:
            now=data["history"][-1]["time"] if data["history"] else 0
            pet.physiology=physiology.initial(now)
            if pet.behavior=="sleep":
                physiology.transition(pet.physiology,"sleeping",now,"恢复上次保存的睡眠，继续休息")
            else:physiology.advance(pet.physiology,pet.state,now,pet.behavior)
        pet.rng.setstate(tuples(data["rng"]))
        pet.body.__dict__.update(data["body"]);pet.body.rng.setstate(tuples(data["body_rng"]))
        pet.mind.__dict__.update(data["mind"]);pet.mind.rng.setstate(tuples(data["mind_rng"]))
        if pet.mind.last_choice:
            pet.mind.last_choice=next((d for d in pet.mind.decisions if d["id"]==pet.mind.last_choice["id"]),pet.mind.last_choice)
        pet.voice.__dict__.update(data["voice"]);pet.language.__dict__.update(data["language"])
        pet.history=deque(data["history"],maxlen=600);pet.records=deque(data["records"],maxlen=40)
        return pet
