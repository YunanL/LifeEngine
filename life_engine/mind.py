"""Observable attention, temporal prediction, attribution, repair, feedback and routines."""
import math
import random
from copy import deepcopy


class Mind:
    def __init__(self, seed):
        self.rng=random.Random(seed+5000)
        self.enabled=True
        self.frozen=False
        self.plasticity=.5
        self.attention={"target":"internal","label":"自身节奏","salience":.1,"since":0,"until":0,"x":0,"y":0}
        self.targets={}
        self.transitions={}
        self.previous=None
        self.expectation=None
        self.prediction={"surprise":0,"status":"尚无预期","correct":0,"missed":0}
        self.losses=[]
        self.attributions=[]
        self.repair={"stage":"idle","attempts":0,"deadline":0,"cooldown":0,"label":"暂无待澄清互动"}
        self.voice_requests=[]
        self.last_context="quiet"
        self.context_at=0
        self.decisions=[]
        self.feedback_records=[]
        self.values={}
        self.skills={}
        self.skill_execution=None
        self.candidates=[]
        self.style={"gaze_hold":1.0,"pulse_scale":1.0,"vocal_gain":1.0}
        self.style_version=0
        self.phenotype={"steps":0,"social_steps":0,"observe_steps":0,"rest_steps":0,"switches":0}
        self.consolidations=0
        self.last_choice=None
        self.policy_history=[]
        self.revision=0

    def save_policy(self):
        self.policy_history.append(deepcopy({"values":self.values,"style":self.style,"skills":self.skills}))
        self.policy_history=self.policy_history[-20:]
        self.revision+=1

    def rollback(self):
        if not self.policy_history: raise ValueError("还没有可回滚的策略")
        saved=self.policy_history.pop()
        self.values,self.style,self.skills=saved["values"],saved["style"],saved["skills"]
        self.style_version+=1
        self.revision+=1
        self.skill_execution=None
        self.candidates=[]

    def log(self, now, kind, message, **extra):
        self.attributions.append({"time":now,"kind":kind,"message":message,**extra})
        self.attributions=self.attributions[-60:]

    def external(self, event, appraisal, now):
        kind=event["type"]
        if event["source"]=="self":
            self.log(now,"self","自身发声／振动反馈：不当作主人示范或奖励",event=kind)
            return
        self.last_context=kind
        self.context_at=now
        self.targets[kind]={"target":kind,"label":appraisal["label"],"salience":min(1,.18+appraisal["load"]*.35+appraisal["novelty"]*.18+appraisal["threat"]*.5),
                            "since":now,"until":now+max(6,event["duration"]),"x":event.get("x",0),"y":event.get("y",0)}
        if kind=="owner_leave":
            for key in ("owner_arrive","touch","play"): self.targets.pop(key,None)
        if kind=="quiet":
            for key in ("noise","motion","novelty"): self.targets.pop(key,None)
        if self.expectation:
            expected=self.expectation
            matched=kind==expected["event"] and now<=expected["deadline"]
            self.losses=(self.losses+[(float(matched)-expected["confidence"])**2])[-60:]
            self.prediction["surprise"]=round(1-expected["confidence"] if matched else expected["confidence"],4)
            self.prediction["status"]="预期得到确认" if matched else "出现其他事件，更新判断"
            if matched: self.prediction["correct"]+=1
            self.expectation=None
        if self.previous and 0<now-self.previous["time"]<=45 and self.enabled and not self.frozen:
            key=self.previous["event"]
            cell=self.transitions.setdefault(key,{})
            entry=cell.setdefault(kind,{"count":0,"gap":0.0})
            entry["count"]+=1
            entry["gap"]+=(now-self.previous["time"]-entry["gap"])/entry["count"]
        self.previous={"event":kind,"time":now}
        options=self.transitions.get(kind,{})
        if options:
            key=max(options,key=lambda k:options[k]["count"])
            cell=options[key];confidence=cell["count"]/(sum(v["count"] for v in options.values())+2)
            if cell["count"]>=2:
                self.expectation={"event":key,"confidence":round(confidence,4),"expected_at":round(now+cell["gap"]),
                                  "deadline":now+max(5,round(cell["gap"]*1.8)),"created":now}
                self.prediction["status"]="正在等待学到的下一事件"
        skill=self.skills.get(kind)
        if skill and skill["successes"]>=3 and now>=skill.get("cooldown",0):
            self.skill_execution={"trigger":kind,"start":now,"stage":"orient","action":skill["action"],"responded":False}
            skill["cooldown"]=now+25
            self.log(now,"skill","启动由正反馈保留的回应仪式",trigger=kind)
        self.log(now,"external","外界输入已进入注意与预测系统",event=kind)

    def phrase_heard(self, confidence, now):
        if confidence>=.55:
            self.repair.update(stage="resolved",label="声学模式已辨认；情境含义另行判断",deadline=now+4)
        elif now>=self.repair["cooldown"]:
            if self.repair["stage"]=="waiting":
                self.repair["label"]="收到补充示范，继续辨认"
                self.repair["deadline"]=now+6
            else:
                self.repair.update(stage="waiting",attempts=1,deadline=now+8,label="低置信度：短叫询问，等待更多线索")
                self.voice_requests.append("inquire")

    def tick(self, s, p, now, behavior):
        if now-self.context_at>40: self.last_context="quiet"
        self.plasticity=round(max(.03,min(1,s["energy"]*s["attention"]*(1-s["stress"])*1.5)),4)
        self.targets={k:v for k,v in self.targets.items() if now<=v["until"]+8}
        for value in self.targets.values(): value["salience"]*=.97
        candidates=list(self.targets.values())
        if behavior in ("rest","sleep") or s["energy"]<.15:
            candidates.append({"target":"recovery","label":"恢复与休息","salience":.85,"since":now,"until":now+5,"x":0,"y":.15})
        if candidates:
            best=max(candidates,key=lambda x:x["salience"])
            urgent=best["salience"]>.8 or s["security"]<.3
            if best["target"]==self.attention["target"]:
                self.attention={**best,"since":self.attention["since"]}
            elif urgent or now-self.attention["since"]>=4+6*p["persistence"] or self.attention["target"]=="internal":
                self.attention=dict(best)
        else:
            self.attention={"target":"internal","label":"自身节奏","salience":.1,"since":now,"until":now,"x":0,"y":0}
        if self.expectation and now>self.expectation["deadline"]:
            self.losses=(self.losses+[self.expectation["confidence"]**2])[-60:]
            self.prediction.update(status="预期未发生，结束等待",surprise=self.expectation["confidence"])
            self.prediction["missed"]+=1
            self.expectation=None
        r=self.repair
        if r["stage"]=="waiting" and now>=r["deadline"]:
            if r["attempts"]<2 and s["energy"]>.25 and s["stress"]<.6:
                r.update(attempts=2,deadline=now+8,label="最后一次澄清，随后结束尝试")
                self.voice_requests.append("inquire")
            else:
                r.update(stage="cooldown",cooldown=now+45,label="未获可靠线索，停止询问并恢复活动")
        elif r["stage"]=="resolved" and now>=r["deadline"]:
            r.update(stage="idle",label="本次辨认结束")
        execution=self.skill_execution
        if execution:
            elapsed=now-execution["start"]
            if s["stress"]>.65 or s["energy"]<.15:
                self.log(now,"skill","恢复需求打断仪式")
                self.skill_execution=None
            elif elapsed>=7:
                self.skill_execution=None
            else:
                execution["stage"]="orient" if elapsed<2 else "respond" if elapsed<4 else "wait"
                if execution["stage"]=="respond" and not execution["responded"]:
                    self.voice_requests.append("coo" if execution["trigger"]=="touch" else "greet")
                    execution["responded"]=True
        self.phenotype["steps"]+=1
        if behavior in ("touch","socialize"): self.phenotype["social_steps"]+=1
        if behavior in ("observe","explore"): self.phenotype["observe_steps"]+=1
        if behavior in ("rest","sleep"): self.phenotype["rest_steps"]+=1

    def bonus(self, action):
        if not self.enabled: return 0
        entry=self.values.get(f"{self.last_context}:{action}")
        if not entry: return 0
        return .65*entry["mean"]*entry["count"]/(entry["count"]+2)

    def decision(self, action, now):
        self.phenotype["switches"]+=1
        record={"id":f"d{len(self.decisions)+1}-{now}","time":now,"action":action,"context":self.last_context,
                "style":dict(self.style),"rated":False}
        self.decisions.append(record)
        self.decisions=self.decisions[-100:]
        self.last_choice=record

    def feedback(self, decision_id, reward, now):
        record=next((d for d in self.decisions if d["id"]==decision_id),None)
        if not record: raise ValueError("找不到待评价的动作")
        if record["rated"]: raise ValueError("这个动作已经评价过")
        if now-record["time"]>120: raise ValueError("动作超过 120 秒，反馈归属不可靠，请评价新动作")
        record["rated"]=True
        sample={**record,"reward":reward,"time_feedback":now,"weight":self.plasticity,"used":False}
        self.feedback_records.append(sample)
        self.feedback_records=self.feedback_records[-300:]
        if self.enabled and not self.frozen:
            self._learn(sample)
        return sample

    def _learn(self, sample):
        if sample["used"]: return
        self.save_policy()
        key=f'{sample["context"]}:{sample["action"]}'
        cell=self.values.setdefault(key,{"count":0,"weight":0.0,"mean":0.0})
        weight=sample["weight"]
        cell["count"]+=1
        cell["mean"]+=(sample["reward"]-cell["mean"])*weight/(cell["weight"]+weight)
        cell["weight"]+=weight
        sample["used"]=True
        if sample["reward"]>0:
            skill=self.skills.setdefault(sample["context"],{"successes":0,"action":sample["action"],"cooldown":0})
            if skill["action"]==sample["action"]: skill["successes"]+=1
        else:
            skill=self.skills.get(sample["context"])
            if skill and skill["action"]==sample["action"]: skill["successes"]=max(0,skill["successes"]-1)

    def consolidate(self):
        if not self.enabled or self.frozen: raise ValueError("学习已关闭或冻结")
        old=[s for s in self.feedback_records if s["used"]]
        def loss(samples):
            return sum((self.values.get(f'{s["context"]}:{s["action"]}',{"mean":0})["mean"]-s["reward"])**2 for s in samples)/len(samples) if samples else None
        old_loss=loss(old)
        count=0
        for sample in self.feedback_records:
            if not sample["used"]: self._learn(sample);count+=1
        self.consolidations+=1
        return {"new_samples":count,"retained_cells":len(self.values),"replay_loss":loss([s for s in self.feedback_records if s["used"]]),
                "old_loss_before":old_loss,"old_loss_after":loss(old),"note":"历史反馈回放只用于训练集检查，不是留出泛化评估；旧样本不重复计数"}

    def search(self):
        self.candidates=[]
        rated=[s for s in self.feedback_records if s["used"]]
        for i in range(12):
            style={k:round(max(.65,min(1.25,v+self.rng.uniform(-.2,.2))),3) for k,v in self.style.items()}
            nearest=sorted(rated,key=lambda s:sum((style[k]-s["style"][k])**2 for k in style))[:8]
            score=sum(s["reward"] for s in nearest)/len(nearest) if nearest else None
            self.candidates.append({"id":i,"style":style,"estimated_score":score,"evidence":len(nearest),
                                    "status":"历史近邻外推，需真实验证" if nearest else "无评价数据，仅几何候选"})
        return self.candidates

    def snapshot(self):
        return {"attention":self.attention,"expectation":self.expectation,"prediction":self.prediction,
                "prediction_loss":round(sum(self.losses)/len(self.losses),4) if self.losses else None,
                "attributions":self.attributions[-20:],"repair":self.repair,"plasticity":self.plasticity,
                "learning_enabled":self.enabled,"frozen":self.frozen,"values":self.values,
                "feedback":self.feedback_records[-30:],"decision":self.last_choice,
                "skills":self.skills,"skill_execution":self.skill_execution,"candidates":self.candidates,
                "style":self.style,"style_version":self.style_version,"phenotype":self.phenotype,
                "consolidations":self.consolidations,"transitions":self.transitions,
                "revision":self.revision,"rollback_available":bool(self.policy_history)}
