"""Deterministic one-second simulation clock with SQLite experiment records."""
import csv
import io
import json
import random
import sqlite3
import uuid
from datetime import datetime, timezone

from .model import Creature, EVENTS, PRESETS, STATES, TRAITS
from .eyes import EYE_MODES, EYE_STYLES
from .language import simulated_features, validate_features
from .voice import KINDS, synthesize
from .mind import Mind

SCENARIOS = {
    "quiet": {"name":"安静独处 · 5 分钟", "description":"没有外部输入，观察自主行为与需求变化。", "events":[]},
    "bonding": {"name":"主人与温和互动", "description":"主人出现，三轮温和抚摸，然后离开。", "events":[
        (5,"owner_arrive",.6,1),(15,"touch",.3,8),(45,"touch",.3,8),(80,"touch",.3,8),(110,"owner_leave",.6,1)]},
    "habituation": {"name":"重复无害声音", "description":"每隔 30 秒播放同一轻声，比较熟悉度和评价变化。", "events":[
        (t,"noise",.25,3) for t in range(5,300,30)]},
    "overload": {"name":"从轻触到过度刺激", "description":"主人轻触，然后强烈持续触摸，最后恢复。", "events":[
        (3,"owner_arrive",.6,1),(10,"touch",.25,8),(40,"touch",.95,25),(75,"quiet",.5,1)]},
    "recovery": {"name":"惊吓与恢复", "description":"突发强声，安静后观察恢复幅度与速度。", "events":[
        (15,"noise",.95,8),(30,"quiet",.5,1)]},
    "attention": {"name":"注意保持与紧急打断", "description":"新物体、轻触和突发声音竞争注意；观察目标与行为是否一致。", "events":[
        {"at":3,"type":"novelty","x":-.8,"y":.1,"duration":22,"intensity":.4},
        {"at":5,"type":"touch","duration":6,"intensity":.15},
        {"at":14,"type":"noise","x":.8,"y":-.2,"duration":8,"intensity":1,"suddenness":1}]},
    "prediction": {"name":"重复节奏与预期落差", "description":"轻触后常有招呼；多轮后故意省略招呼。只训练事件时序，不代表词义理解。", "events":[
        item for t in (3,28,53,78,103,128) for item in ([(t,"touch",.25,2),(t+5,"owner_arrive",.4,1)] if t<128 else [(t,"touch",.25,2)])]},
    "language": {"name":"晚安词样实验（合成示范）", "description":"人工构造的同一声学模板与睡前标签，验证流程；实际录音请在声音实验台添加。", "events":[
        {"at":t,"type":"utterance","label":"晚安","mode":"simulated","context":"rest","intensity":.3}
        for t in (3,18,33,48,63,78)]},
}


def number(value, low, high, label):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not low<=value<=high:
        raise ValueError(f"{label}必须在 {low}～{high} 之间")
    return value


def validate_event(data):
    kind = data.get("type")
    if kind not in EVENTS:
        raise ValueError("未知刺激类型")
    source = data.get("source","owner")
    if source not in ("owner","stranger","environment","self"):
        raise ValueError("未知刺激来源")
    result={"type":kind,"source":source,
            "intensity":number(data.get("intensity",.5),0,1,"强度"),
            "duration":int(number(data.get("duration",5),1,120,"持续时间")),
            "novelty":number(data.get("novelty",.8),0,1,"新奇度"),
            "suddenness":number(data.get("suddenness",.5),0,1,"突然程度")}
    for key in ("x","y"): result[key]=number(data.get(key,0),-1,1,"目标位置")
    if "pet_id" in data: result["pet_id"]=str(data["pet_id"])
    if kind=="utterance":
        label=data.get("label","")
        if not isinstance(label,str) or len(label)>24: raise ValueError("词样标签最多 24 字")
        mode=data.get("mode","simulated")
        context=data.get("context","none")
        if mode not in ("simulated","microphone") or context not in ("none","rest","play","greet","touch"):
            raise ValueError("话语模式或情境无效")
        features=data.get("features")
        if features is None and mode=="simulated": features=simulated_features(label or "未知示范")
        result.update(label=label.strip(),mode=mode,context=context,features=validate_features(features))
    return result


class Simulation:
    def __init__(self, db_path):
        self.db = sqlite3.connect(db_path,check_same_thread=False)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, created TEXT, config TEXT);
        CREATE TABLE IF NOT EXISTS stimuli(run_id TEXT, time INTEGER, data TEXT);
        CREATE TABLE IF NOT EXISTS episodes(run_id TEXT, pet_id TEXT, time INTEGER, data TEXT);
        CREATE TABLE IF NOT EXISTS frames(run_id TEXT, pet_id TEXT, time INTEGER, data TEXT);
        CREATE INDEX IF NOT EXISTS frames_run ON frames(run_id);
        CREATE TABLE IF NOT EXISTS runtime(id INTEGER PRIMARY KEY, data TEXT);
        """)
        saved=self.db.execute("SELECT data FROM runtime WHERE id=1").fetchone()
        if saved:
            data=json.loads(saved[0])
            if data.get("version")!=2: raise ValueError("存档版本不兼容，请保留数据库并使用新的 --db 路径")
            self.__dict__.update(data["fields"])
            def tuples(v): return tuple(tuples(x) for x in v) if isinstance(v,list) else v
            self.rng=random.Random();self.rng.setstate(tuples(data["rng"]))
            self.pets=[Creature.restore(p) for p in data["pets"]]
        else: self.reset({})

    def checkpoint(self):
        excluded={"db","pets","rng"}
        data={"version":2,"fields":{k:v for k,v in self.__dict__.items() if k not in excluded},
              "rng":self.rng.getstate(),"pets":[p.checkpoint() for p in self.pets]}
        self.db.execute("INSERT OR REPLACE INTO runtime VALUES(1,?)",(json.dumps(data,ensure_ascii=False),))
        self.db.commit()

    def reset(self, data):
        seed = int(number(data.get("seed",42),0,2147483647,"种子"))
        randomness = number(data.get("randomness",.35),0,1,"随机程度")
        presets = data.get("presets",["adventurer","companion","observer","independent"])
        if not isinstance(presets,list) or not 1<=len(presets)<=6 or any(k not in PRESETS for k in presets):
            raise ValueError("请选择 1～6 个有效性格")
        self.seed,self.randomness = seed,randomness
        self.ambient = bool(data.get("ambient",False))
        self.rng = random.Random(seed+1000)
        self.run_id = uuid.uuid4().hex[:12]
        self.time = 0
        self.pets = [Creature(str(i),k,seed) for i,k in enumerate(presets)]
        self.queue = []
        self.scenario = None
        self.events = []
        self.experiment_report=None
        self.learning_report=None
        self.config = {"seed":seed,"randomness":randomness,"presets":presets,"ambient":self.ambient}
        self.db.execute("INSERT INTO runs VALUES(?,?,?)",(self.run_id,datetime.now(timezone.utc).isoformat(),json.dumps(self.config)))
        for pet in self.pets:
            self.save_frame(pet)
        self.checkpoint()
        return self.snapshot()

    def save_frame(self, pet):
        self.db.execute("INSERT INTO frames VALUES(?,?,?,?)",(self.run_id,pet.id,self.time,json.dumps({"state":pet.state,"behavior":pet.behavior,"traits":pet.traits,"expression":pet.expression,"attention":pet.mind.attention,"plasticity":pet.mind.plasticity,"physiology":pet.physiology},ensure_ascii=False)))

    def event(self, data, origin="manual", _defer=False):
        event = validate_event(data)
        targets=[self.get_pet(event["pet_id"])] if "pet_id" in event else self.pets
        if event["type"]=="utterance" and event["label"]:
            for pet in targets:
                if event["source"]=="owner" and pet.mind.enabled and not pet.mind.frozen and len(pet.language.phrases)>=24 and not any(p["label"]==event["label"] and p["mode"]==event["mode"] for p in pet.language.phrases.values()):
                    raise ValueError("每个个体最多 24 个词样")
        entry = {"time":self.time,"origin":origin,**event}
        self.events.append(entry)
        self.db.execute("INSERT INTO stimuli VALUES(?,?,?)",(self.run_id,self.time,json.dumps(entry,ensure_ascii=False)))
        for pet in targets:
            appraisal = pet.receive(event,self.time,self.randomness)
            if event["type"]=="utterance" and not appraisal.get("ignored_sleep"):
                heard=pet.language.hear(event["features"],event["label"],event["context"],self.time,
                    pet.mind.plasticity,pet.mind.enabled and not pet.mind.frozen,event["mode"],event["source"])
                if not heard.get("ignored"): pet.mind.phrase_heard(heard["confidence"],self.time)
            self.db.execute("INSERT INTO episodes VALUES(?,?,?,?)",(self.run_id,pet.id,self.time,json.dumps({"stimulus":event,"appraisal":appraisal,"state":pet.state},ensure_ascii=False)))
        if not _defer:
            self.checkpoint()
            return self.snapshot()

    def step(self, seconds):
        seconds = int(number(seconds,1,300,"步进秒数"))
        for _ in range(seconds):
            self.time += 1
            while self.queue and self.queue[0]["at"]<=self.time:
                event = self.queue.pop(0)
                self.event(event,"scenario",True)
            if self.ambient and self.rng.random()<.008:
                self.event({"type":self.rng.choice(["noise","novelty"]),"source":"environment",
                            "intensity":self.rng.uniform(.1,.5),"duration":3,"suddenness":.3},"ambient",True)
            for pet in self.pets:
                pet.step(self.time,self.randomness)
                if pet.behavior=="sleep" and self.time%60==0 and pet.mind.enabled and not pet.mind.frozen:
                    pet.mind.consolidate()
                self.save_frame(pet)
        self.checkpoint()
        return self.snapshot()

    def scenario_start(self, key):
        if key not in SCENARIOS:
            raise ValueError("未知实验场景")
        self.scenario = key
        self.queue=[]
        for item in SCENARIOS[key]["events"]:
            if isinstance(item,dict):
                source="owner" if item["type"] in ("touch","utterance","bedtime","owner_arrive","owner_leave","play") else "environment"
                self.queue.append({"source":source,**item,"at":self.time+item["at"]})
            else:
                t,kind,intensity,duration=item
                self.queue.append({"at":self.time+t,"type":kind,"intensity":intensity,"duration":duration,
                    "source":"owner" if kind in ("touch","owner_arrive","owner_leave") else "environment",
                    "novelty":.8,"suddenness":1 if key=="recovery" else .4})
        self.queue.sort(key=lambda e:e["at"])
        self.checkpoint()
        return self.snapshot()

    def edit(self, data):
        randomness=number(data.get("randomness",self.randomness),0,1,"随机程度")
        ambient=data.get("ambient",self.ambient)
        if not isinstance(ambient,bool): raise ValueError("环境开关必须为布尔值")
        pet=None
        if "pet_id" in data:
            pet=self.get_pet(data["pet_id"])
            traits,state=data.get("traits",{}),data.get("state",{})
            if not isinstance(traits,dict) or not isinstance(state,dict): raise ValueError("参数必须为对象")
            for values,allowed,label in ((traits,TRAITS,"性格"),(state,STATES,"状态")):
                for key,value in values.items():
                    if key not in allowed: raise ValueError(f"未知{label}参数")
                    number(value,0,1,key)
            body_settings=data.get("physiology",{})
            if not isinstance(body_settings,dict):raise ValueError("身体节律参数必须为对象")
            for key,value in body_settings.items():
                if key!="noise_wake_probability":raise ValueError("未知身体节律参数")
                number(value,0,1,key)
            mode,style=data.get("eye_mode",pet.body.eye_mode),data.get("eye_style",pet.body.eye_style)
            if mode!="auto" and mode not in EYE_MODES: raise ValueError("未知眼睛表情")
            if style not in EYE_STYLES: raise ValueError("未知眼睛风格")
        self.randomness,self.ambient=randomness,ambient
        if pet:
            pet.traits.update(traits);pet.state.update(state)
            pet.physiology.update(body_settings)
            pet.body.eye_mode,pet.body.eye_style=mode,style
            pet.body.refresh_eyes(pet.expression,pet.state,pet.traits,pet.behavior,pet.owner)
        self.record_operation("edit",data)
        return self.snapshot()

    def get_pet(self, identifier):
        pet=next((p for p in self.pets if p.id==str(identifier)),None)
        if pet is None: raise ValueError("个体不存在")
        return pet

    def vocalize(self,data):
        pet=self.get_pet(data.get("pet_id","0"))
        kind=data.get("kind","greet")
        if kind not in KINDS: raise ValueError("未知叫声")
        phrase=pet.language.phrases.get(data.get("phrase_id")) if kind=="phrase" else None
        if kind=="phrase" and phrase is None: raise ValueError("请先选择已示范的词样")
        pet.voice.utter(kind,self.time,pet.state["arousal"],phrase,pet.mind.style["vocal_gain"])
        pet.expression["voice"]=pet.voice.last
        pet.mind.log(self.time,"preview","手动试听：不计为外界刺激或学习奖励",voice_id=pet.voice.sequence)
        self.record_operation("vocalize",data)
        return self.snapshot()

    def audio(self,pet_id,command_id):
        pet=self.get_pet(pet_id)
        command=next((c for c in pet.voice.history if str(c["id"])==str(command_id)),None)
        if command is None: raise ValueError("叫声已过期，请重新试听")
        return synthesize(pet.voice.profile,command)

    def record_operation(self,action,data):
        self.db.execute("INSERT INTO stimuli VALUES(?,?,?)",(self.run_id,self.time,json.dumps({"origin":action,"changes":data},ensure_ascii=False)))
        self.checkpoint()

    def learn(self,data):
        action=data.get("action")
        if action=="experiment":
            # Separate synthetic teacher benchmark. It never resets the active creature.
            reports=[]
            for preferred in ("observe","play"):
                model=Mind(17)
                model.last_context="touch"
                for trial in range(12):
                    for behavior in ("observe","play"):
                        now=trial*2+(behavior=="play")
                        model.decision(behavior,now)
                        model.feedback(model.last_choice["id"],1 if behavior==preferred else -1,now)
                values={b:model.bonus(b) for b in ("observe","play")}
                choice=max(values,key=values.get)
                reports.append({"teacher_prefers":preferred,"choice":choice,"values":values,
                                "test_accuracy":1.0 if choice==preferred else 0.0,"feedback_samples":24})
            self.experiment_report={"label":"合成教师台架测试，非真人效果证据","reports":reports,
                                    "baseline_note":"固定同一动作在两位相反偏好的教师上平均命中率为 50%","current_run_unchanged":True}
        else:
            pet=self.get_pet(data.get("pet_id","0"));mind=pet.mind
            if action=="feedback":
                reward=number(data.get("reward"),-1,1,"反馈")
                if reward not in (-1,1): raise ValueError("请选择明确的喜欢或不合适；无反馈不训练")
                mind.feedback(data.get("decision_id"),reward,self.time)
            elif action=="configure":
                for key in ("enabled","frozen"):
                    if key in data and not isinstance(data[key],bool): raise ValueError("学习开关需要布尔值")
                if "enabled" in data: mind.enabled=data["enabled"]
                if "frozen" in data: mind.frozen=data["frozen"]
            elif action=="consolidate": self.learning_report=mind.consolidate()
            elif action=="search": mind.search()
            elif action=="apply":
                candidate=next((c for c in mind.candidates if c["id"]==data.get("candidate_id")),None)
                if candidate is None: raise ValueError("候选不存在")
                mind.save_policy()
                mind.style=dict(candidate["style"]);mind.style_version+=1
            elif action=="rollback": mind.rollback()
            elif action=="rename_phrase":
                phrase=pet.language.phrases.get(data.get("phrase_id"))
                label=data.get("label","")
                if not phrase or not isinstance(label,str) or not 1<=len(label.strip())<=24: raise ValueError("请选择词样并填写 1～24 字标签")
                if any(p["id"]!=phrase["id"] and p["label"]==label.strip() and p["mode"]==phrase["mode"] for p in pet.language.phrases.values()):
                    raise ValueError("同模式已有这个标签")
                phrase["label"]=label.strip()
            else: raise ValueError("未知学习操作")
        self.record_operation("learning",data)
        return self.snapshot()

    def snapshot(self):
        return {"run_id":self.run_id,"time":self.time,"seed":self.seed,"randomness":self.randomness,
                "ambient":self.ambient,"scenario":self.scenario,"pending":len(self.queue),
                "pets":[p.snapshot() for p in self.pets],"events":self.events[-100:],
                "experiment_report":self.experiment_report,"learning_report":self.learning_report}

    def export_json(self):
        result = {"schema_version":2,"run_id":self.run_id,"initial_config":self.config,"snapshot":self.snapshot()}
        for table in ("stimuli","episodes","frames"):
            rows = self.db.execute(f"SELECT * FROM {table} WHERE run_id=?",(self.run_id,)).fetchall()
            columns = [col[0] for col in self.db.execute(f"SELECT * FROM {table} LIMIT 0").description]
            result[table] = [{k:json.loads(v) if k=="data" else v for k,v in zip(columns,row)} for row in rows]
        return json.dumps(result,ensure_ascii=False).encode()

    def export_csv(self):
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["run_id","pet_id","time","behavior",*STATES,"attention_target","voice_kind","voice_id","plasticity"])
        for pet_id,time,data in self.db.execute("SELECT pet_id,time,data FROM frames WHERE run_id=? ORDER BY time,pet_id",(self.run_id,)):
            frame = json.loads(data)
            command=frame.get("expression",{}).get("voice",{})
            writer.writerow([self.run_id,pet_id,time,frame["behavior"],*[frame["state"][k] for k in STATES],
                             frame.get("attention",{}).get("target",""),command.get("kind",""),command.get("id",""),frame.get("plasticity","")])
        return output.getvalue().encode("utf-8-sig")
