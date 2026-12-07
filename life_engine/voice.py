"""Original bounded animal-like synthesizer. No TTS, voice cloning, or audio assets."""
import hashlib
import io
import math
import random
import struct
import wave

KINDS = {"greet":"短促招呼", "inquire":"疑问上扬", "coo":"舒适低鸣",
         "chirp":"兴奋啾叫", "alarm":"警觉短叫", "sleep":"困倦轻鸣", "phrase":"已学词样"}
VOICE_RANGES = {"pitch_center":(145,400),"brightness":(.12,.55),"nasality":(.1,.8),
                "breath":(.03,.18),"roughness":(.1,.45),"vibrato_hz":(3,7),
                "formant_scale":(.8,1.3),"tempo":(.85,1.2)}

# Frequency ratios, duration seconds and weighted syllable counts. Identity stays fixed.
CALL_VARIATION = {
    "coo": ((.66,1.10),(.28,.65),(1,1,2,2,3)),
    "greet": ((.80,1.38),(.20,.44),(1,2,2,3)),
    "inquire": ((.76,1.52),(.23,.56),(1,1,2)),
    "chirp": ((1.00,1.78),(.12,.30),(2,2,3,4)),
    "alarm": ((1.18,1.80),(.13,.27),(1,2,2,3)),
    "sleep": ((.65,.93),(.30,.65),(1,1,2)),
    "phrase": ((.65,1.80),(.20,.45),(1,)),
}


def stable_seed(value):
    return int.from_bytes(hashlib.sha256(str(value).encode()).digest()[:4],"big")


class Voice:
    def __init__(self, identity):
        self.seed=stable_seed(identity)
        rng=random.Random(self.seed)
        self.profile={k:round(rng.uniform(*bounds),5) for k,bounds in VOICE_RANGES.items()}
        self.profile.update(seed=self.seed,version=1,pitch_min=round(self.profile["pitch_center"]*.65,2),
                            pitch_max=round(self.profile["pitch_center"]*1.8,2))
        self.sequence=0
        self.last_time=-100
        self.last={"id":0,"kind":"silent","label":"安静","time":0,"syllables":[],"duration":0}
        self.history=[]

    def utter(self, kind, now, arousal=.4, phrase=None, gain=1):
        if kind not in KINDS: raise ValueError("未知叫声")
        self.sequence+=1
        rng=random.Random(self.seed+self.sequence*7919)
        (low,high),duration_range,counts=CALL_VARIATION[kind]
        count=rng.choice(counts)
        syllables=[]
        if phrase:
            count=min(6,max(1,int(phrase["syllables"])))
        for i in range(count):
            # Choose a fresh continuous trajectory, then interpolate it smoothly in synthesis.
            knots=rng.randint(4,7)
            center=rng.uniform(low+(high-low)*.2,high-(high-low)*.15)
            spread=(high-low)*rng.uniform(.35,.9)
            contour=[round(max(low,min(high,rng.uniform(max(low,center-spread*.6),min(high,center+spread*.6)))),4) for _ in range(knots)]
            if kind=="coo":contour[-1]=round(rng.uniform(low,max(low+.01,contour[-1])),4)
            if kind=="inquire":contour[-1]=round(min(high,max(contour[0]+.08,contour[-1])),4)
            duration=rng.uniform(*duration_range)/self.profile["tempo"]
            vowel=rng.choice((0,1,1) if kind in ("coo","sleep") else (0,1,2))
            if phrase:
                # Learned prosody remains tied to its demonstration, with only slight variation.
                curve=phrase["pitch"];confidence=phrase["confidence"]
                positions=[min(len(curve)-1,round((i+j/2)*len(curve)/count)) for j in range(3)]
                contour=[round(max(low,min(high,(1-confidence)*.95+confidence*(.72+curve[pos]*.85)+rng.uniform(-.02,.02))),4) for pos in positions]
                duration=min(.60,max(.12,phrase["duration"]/count*.75))
                vowel=(self.seed+round(phrase["energy"][min(11,i*12//count)]*6)+i)%3
            syllables.append({"contour":contour,"duration":round(duration,3),"gap":round(rng.uniform(.045,.22),3),"vowel":vowel,
                              "attack":round(rng.uniform(.025,.065),4),"release":round(rng.uniform(.08,.18),4),
                              "drift_hz":round(rng.uniform(.6,2.4),4),"drift_depth":round(rng.uniform(.004,.02),5),
                              "vibrato_depth":round(rng.uniform(.002,.012),5),"vibrato_scale":round(rng.uniform(.8,1.2),4),
                              "rough_rate":round(rng.uniform(12,28),3),"amplitude":round(rng.uniform(.78,1.06),4)})
        self.last={"id":self.sequence,"time":now,"kind":kind,"label":KINDS[kind],
                   "phrase_id":phrase.get("id") if phrase else None,"synthesis_version":2,
                   "frequency_range_hz":[round(max(self.profile["pitch_min"],self.profile["pitch_center"]*low),2),
                                         round(min(self.profile["pitch_max"],self.profile["pitch_center"]*high),2)],
                   "syllables":syllables,"gain":round(max(.35,min(1.15,gain))*(.65+.25*arousal)*rng.uniform(.9,1.05),4),
                   "duration":round(sum(s["duration"]+s["gap"] for s in syllables),3)}
        self.last_time=now
        self.history.append(dict(self.last))
        self.history=self.history[-20:]
        return self.last

    def snapshot(self):
        return {"profile":self.profile,"last":self.last,"history":self.history}


def synthesize(profile, command):
    """16kHz mono PCM. Every sample goes through the same immutable voice profile."""
    if command["kind"]=="silent": raise ValueError("尚无叫声，请先试听")
    sr=16000
    rng=random.Random(profile["seed"]+command["id"]*37)
    samples=[]
    organic=command.get("synthesis_version",1)>=2
    phase=0.0
    for syllable in command["syllables"]:
        duration=syllable["duration"]
        total=int(sr*duration)
        formants=[(650,1100),(350,850),(300,2200)][syllable["vowel"]%3]
        harmonics=[]
        for n in range(1,13):
            hz=profile["pitch_center"]*n
            emphasis=sum(math.exp(-((hz-f*profile["formant_scale"])/300)**2) for f in formants)
            harmonics.append((1/n**(2-profile["brightness"])+.12*emphasis)*(1+profile["nasality"]*(n in (2,3))))
        norm=sum(harmonics)
        for i in range(total):
            t=i/sr
            progress=i/max(1,total-1)
            contour=syllable["contour"]
            if organic:
                position=progress*(len(contour)-1)
                segment=min(len(contour)-2,int(position));fraction=position-segment
                blend=fraction*fraction*(3-2*fraction)
                value=contour[segment]+(contour[segment+1]-contour[segment])*blend
                motion=1+syllable['vibrato_depth']*math.sin(2*math.pi*profile['vibrato_hz']*syllable['vibrato_scale']*t)
                motion+=syllable['drift_depth']*math.sin(2*math.pi*syllable['drift_hz']*t)
                f0=profile['pitch_center']*value*motion
                bounds=command['frequency_range_hz'];f0=max(bounds[0],min(bounds[1],f0))
            else:
                value=contour[0]+(contour[1]-contour[0])*progress*2 if progress<.5 else contour[1]+(contour[2]-contour[1])*(progress-.5)*2
                f0=profile["pitch_center"]*value*(1+.008*math.sin(2*math.pi*profile["vibrato_hz"]*t))
            f0=max(profile["pitch_min"],min(profile["pitch_max"],f0))
            phase+=2*math.pi*f0/sr
            raw=sum(w*math.sin(phase*(n+1)) for n,w in enumerate(harmonics) if f0*(n+1)<sr*.45)/norm
            raw*=1-profile["roughness"]*(.18 if organic else .5)*(1+math.sin(2*math.pi*(syllable.get("rough_rate",31))*t))
            raw+=profile["breath"]*.15*rng.uniform(-1,1)
            envelope=min(1,t/.025)*min(1,(duration-t)/.08)
            if organic:
                attack=min(duration*.3,syllable['attack']);release=min(duration*.45,syllable['release'])
                envelope=math.sin(min(1,t/attack)*math.pi/2)**2*math.sin(min(1,(duration-t)/release)*math.pi/2)**2
                envelope*=syllable['amplitude']*(.94+.06*math.sin(math.pi*progress))
            sample=.32*math.tanh(raw*2)*envelope*command["gain"]
            samples.append(struct.pack('<h',round(max(-.38,min(.38,sample))*32767)))
        samples.extend([b'\x00\x00']*int(sr*syllable["gap"]))
    result=io.BytesIO()
    with wave.open(result,'wb') as wav:
        wav.setnchannels(1);wav.setsampwidth(2);wav.setframerate(sr);wav.writeframes(b''.join(samples))
    return result.getvalue()
