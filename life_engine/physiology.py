"""Persistent sleep/wake drive. Timings are pet-simulator design choices, not animal physiology measurements."""
LABELS = {"alert":"精神充足", "drowsy":"困倦", "fatigued":"疲惫", "sleeping":"熟睡", "waking":"被唤醒 · 仍想休息"}


def initial(now=0):
    return {"mode":"alert", "since":now, "sleep_seconds":0, "wake_until":0,
            "noise_wake_probability":.45, "last_wake_probability":None,
            "last_wake_reason":None, "reason":"精力充足，愿意观察与互动"}


def transition(r, mode, now, reason):
    if r["mode"] != mode:
        r["mode"],r["since"] = mode,now
    r["reason"] = reason


def advance(r, s, now, behavior):
    mode=r["mode"]
    safe=s["security"]>=.3 and s["stress"]<=.75
    if mode=="sleeping":
        if behavior=="sleep":r["sleep_seconds"]+=1
        if r["sleep_seconds"]>=300 and s["sleep_pressure"]<=.18 and s["energy"]>=.72:
            transition(r,"alert",now,"已经睡足，逐渐恢复精神")
            r["sleep_seconds"]=0
        return
    if mode=="waking":
        if now>=r["wake_until"] and safe:
            if s["sleep_pressure"]>.25 or s["energy"]<.65:
                transition(r,"sleeping",now,"只是短暂被叫醒，困意仍在，继续睡眠")
            else:transition(r,"fatigued",now,"醒来后先安静休息，恢复精力")
        return
    elapsed=now-r["since"]
    if mode=="alert":
        if s["energy"]<.3:
            transition(r,"fatigued",now,"活动消耗较大，需要持续休息")
        elif s["sleep_pressure"]>=.58:
            transition(r,"drowsy",now,"困意累积，好奇心下降，准备入睡")
    elif mode=="drowsy":
        if elapsed>=90 and safe and s["sleep_pressure"]>=.5:
            r["sleep_seconds"]=0
            transition(r,"sleeping",now,"困倦持续一段时间，在安全环境中入睡")
        elif elapsed>=120 and s["sleep_pressure"]<.35 and s["energy"]>.65:
            transition(r,"alert",now,"困意消退，恢复精神")
        elif s["energy"]<.2:
            transition(r,"fatigued",now,"困倦且精力不足，优先恢复身体")
    elif mode=="fatigued":
        if elapsed>=90 and safe and s["sleep_pressure"]>=.5:
            r["sleep_seconds"]=0
            transition(r,"sleeping",now,"疲惫与困意累积，转入持续睡眠")
        elif elapsed>=120 and s["energy"]>=.68:
            transition(r,"drowsy" if s["sleep_pressure"]>=.4 else "alert",now,
                       "体力恢复，但仍有困意" if s["sleep_pressure"]>=.4 else "休息充分，恢复精神")


def disturb(r, s, traits, event, now, rng):
    """One seeded probability draw per noise event, never per simulation frame."""
    if r["mode"] not in ("sleeping","waking"):return None
    kind=event["type"]
    probability=0.0
    if kind=="touch":probability=1.0
    elif kind in ("noise","motion","utterance"):
        deep=r["sleep_seconds"]>=60 and s["sleep_pressure"]>.45
        probability=r["noise_wake_probability"]*(.15+.85*event["intensity"]**2)
        probability*=(.5+.5*event["suddenness"])*(.5+.5*traits["sensitivity"])
        probability*=.55 if deep else 1
    r["last_wake_probability"]=probability
    wakes=probability>=1 or (probability>0 and rng.random()<probability)
    if wakes:
        r["last_wake_reason"]="触摸" if kind=="touch" else "声音" if kind in ("noise","utterance") else "身体摇晃"
        transition(r,"waking",now,"被刺激短暂唤醒，困意没有消失，稍后继续休息")
        r["wake_until"]=now+30
    return {"woke":wakes,"wake_probability":round(probability,4)}


def forced_behavior(r, s, now):
    mode=r["mode"]
    if mode=="sleeping":return "sleep"
    if mode in ("waking","drowsy","fatigued"):
        if s["security"]<.28 or s["stress"]>.8:return "withdraw"
        if mode=="waking" and now<r["since"]+6:return "observe"
        return "rest"
    return None


def snapshot(r, now):
    return {**r,"label":LABELS[r["mode"]],"elapsed":max(0,now-r["since"]),
            "wake_remaining":max(0,r["wake_until"]-now) if r["mode"]=="waking" else 0,
            "curiosity_gain":1 if r["mode"]=="alert" else .12 if r["mode"]=="drowsy" else .05}
