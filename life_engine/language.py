"""Small supervised acoustic-template experiment, not ASR or general language understanding."""
import math
from .voice import stable_seed


def validate_features(data):
    if not isinstance(data,dict): raise ValueError("声音特征必须为对象")
    result={}
    for key in ("pitch","energy"):
        values=data.get(key)
        if not isinstance(values,list) or len(values)!=12 or any(isinstance(x,bool) or not isinstance(x,(int,float)) or not math.isfinite(x) or not 0<=x<=1 for x in values):
            raise ValueError("声音需要 12 帧归一化音高与能量特征")
        result[key]=values
    for key,low,high in (("duration",.1,5),("syllables",1,6)):
        value=data.get(key)
        if isinstance(value,bool) or not isinstance(value,(int,float)) or not low<=value<=high:
            raise ValueError("声音时长或音节数无效")
        result[key]=value
    result["syllables"]=int(result["syllables"])
    return result


def simulated_features(label):
    seed=stable_seed(label)
    count=min(6,max(1,len(label)))
    return {"pitch":[.3+.4*((seed>>(i%8))%13)/12 for i in range(12)],
            "energy":[.25+.65*abs(math.sin((i+.5)*math.pi*count/12)) for i in range(12)],
            "duration":min(3,.34*count+.15),"syllables":count}


def distance(a,b):
    contour=sum((x-y)**2 for key in ("pitch","energy") for x,y in zip(a[key],b[key]))/24
    return math.sqrt(contour)+.12*abs(a["duration"]-b["duration"])/max(a["duration"],b["duration"])


class Language:
    def __init__(self):
        self.phrases={}
        self.last=None
        self.pending=None
        self.ignored_self=0
        self.discovery=[]

    def hear(self, features, label, context, now, plasticity, enabled, mode="microphone", source="owner"):
        if source=="self":
            self.ignored_self+=1
            return {"ignored":True,"reason":"自身播放不进入语言学习"}
        features=validate_features(features)
        candidates=[(distance(features,p),p) for p in self.phrases.values() if p["mode"]==mode]
        candidates.sort(key=lambda x:x[0])
        match=candidates[0] if candidates else None
        # Labels are supplied by the experimenter. Recognition does not get the label as a hint.
        recognized=match[1] if match and match[0]<.25 else None
        confidence=max(0,1-match[0]/.3)*min(.95,match[1]["count"]/(match[1]["count"]+2)) if recognized else 0
        if len(candidates)>1:
            confidence*=max(0,min(1,(candidates[1][0]-candidates[0][0])/.12))
        record=next((p for p in self.phrases.values() if p["label"]==label and p["mode"]==mode),None) if label else recognized
        promoted=False
        if enabled and source=="owner":
            if record is None and not label and mode=="microphone" and len(self.phrases)<24:
                clusters=sorted(((distance(features,c),c) for c in self.discovery),key=lambda pair:pair[0])
                cluster=clusters[0][1] if clusters and clusters[0][0]<.15 else None
                if cluster is None:
                    cluster={**features,"count":0}
                    self.discovery.append(cluster);self.discovery=self.discovery[-24:]
                cluster["count"]+=1
                for key in ("pitch","energy"):
                    cluster[key]=[x+(y-x)/cluster["count"] for x,y in zip(cluster[key],features[key])]
                if cluster["count"]>=3:
                    key=f"p{len(self.phrases)+1}"
                    record={"id":key,"label":f"未命名声音 {len(self.phrases)+1}","mode":mode,"count":cluster["count"]-1,
                            "pitch":list(cluster["pitch"]),"energy":list(cluster["energy"]),"duration":cluster["duration"],
                            "syllables":cluster["syllables"],"contexts":{},"errors":[],"confidence":0,
                            "origin":"重复声学聚类候选；尚无词义"}
                    self.phrases[key]=record;self.discovery.remove(cluster)
                    # Promote repeated unlabeled exemplars; future matches still need confidence.
                    promoted=True
            if record is None and label:
                if len(self.phrases)>=24: raise ValueError("实验最多保留 24 个词样")
                key=f"p{len(self.phrases)+1}"
                record={"id":key,"label":label,"mode":mode,"count":0,"pitch":[.5]*12,"energy":[.5]*12,
                        "duration":features["duration"],"syllables":features["syllables"],"contexts":{},"errors":[],"confidence":0}
                self.phrases[key]=record
            if record and (label or confidence>=.6 or promoted):
                error=distance(features,record) if record["count"] else None
                rate=1 if not record["count"] else max(.04,min(.5,plasticity/(record["count"]*.2+1)))
                for key in ("pitch","energy"):
                    record[key]=[round(x+rate*(y-x),5) for x,y in zip(record[key],features[key])]
                record["duration"]+=rate*(features["duration"]-record["duration"])
                record["syllables"]=features["syllables"]
                record["count"]+=1
                if error is not None: record["errors"]=(record["errors"]+[round(error,5)])[-30:]
                record["confidence"]=round(min(.95,record["count"]/(record["count"]+3))*(1-min(.8,sum(record["errors"])/max(1,len(record["errors"])))),4)
                if context!="none": record["contexts"][context]=record["contexts"].get(context,0)+1
                self.pending={"id":record["id"],"time":now} if context=="none" else None
        self.last={"time":now,"label":recognized["label"] if recognized else "未辨认",
                   "phrase_id":recognized["id"] if recognized else None,"confidence":round(confidence,4),
                   "distance":round(match[0],4) if match else None,"mode":mode,
                   "enrolled":record["id"] if record else None,"demonstration_label":label}
        return self.last

    def associate(self, context, now, enabled):
        if enabled and self.pending and 0<=now-self.pending["time"]<=15:
            p=self.phrases.get(self.pending["id"])
            if p: p["contexts"][context]=p["contexts"].get(context,0)+1
            self.pending=None

    def intent(self):
        if not self.last or self.last["confidence"]<.55: return None
        p=self.phrases.get(self.last["phrase_id"])
        if not p or not p["contexts"]: return None
        context=max(p["contexts"],key=p["contexts"].get)
        count=p["contexts"][context]
        confidence=count/(sum(p["contexts"].values())+2)
        return {"context":context,"confidence":round(confidence,4)} if count>=3 and confidence>.5 else None

    def snapshot(self):
        return {"phrases":list(self.phrases.values()),"last":self.last,"ignored_self":self.ignored_self,
                "discovery_candidates":[{"count":c["count"],"duration":c["duration"]} for c in self.discovery],
                "intent":self.intent(),"scope":"少量声学模板与实验上下文关联；不等同于通用语音识别或语义理解"}
