"""Original parameterized eye poses. Reference projects are listed in EYES.md."""
EYE_STYLES = {
    "organic": {"name":"圆瞳生物眼", "description":"眼白与圆形虹膜，保留生物感。"},
    "robo": {"name":"几何点阵眼", "description":"圆角发光块，用轮廓和眼睑表达。"},
    "creature": {"name":"竖瞳小怪物", "description":"大虹膜与竖瞳，适合非拟人宠物。"},
}

# openness, lid tilt, lower-lid lift, left/right scale, pupil symbol.
EYE_MODES = {
    "neutral": {"name":"平静", "description":"放松地注视前方", "pose":[1,0,0,1,1,"round"]},
    "curious": {"name":"好奇", "description":"双眼不对称地睁大，注意新信息", "pose":[1.10,0,0,.85,1.15,"round"]},
    "focused": {"name":"专注", "description":"收窄眼睑，凝视同一目标", "pose":[.65,0,0,1,1,"round"]},
    "happy": {"name":"开心", "description":"下眼睑抬起，形成笑眼", "pose":[1,0,.68,1,1,"round"]},
    "excited": {"name":"兴奋", "description":"双眼张大，瞳孔呈星形", "pose":[1.2,0,0,1,1,"star"]},
    "affectionate": {"name":"亲近", "description":"柔和眯眼，小心形瞳孔", "pose":[.95,0,.32,1,1,"heart"]},
    "sleepy": {"name":"困倦", "description":"上眼睑下垂，保留少量视野", "pose":[.38,0,0,1,1,"round"]},
    "asleep": {"name":"睡眠", "description":"双眼闭合为轻弧", "pose":[0,0,0,1,1,"round"]},
    "startled": {"name":"惊讶", "description":"圆睁眼睛，瞳孔缩小", "pose":[1.3,0,0,1,1,"small"]},
    "wary": {"name":"警觉", "description":"略微收紧上眼睑，关注威胁", "pose":[.85,.16,0,1,1,"small"]},
    "annoyed": {"name":"不耐烦", "description":"内侧眼睑压低，表达刺激过量", "pose":[.66,.42,0,1,1,"round"]},
    "sad": {"name":"低落", "description":"外侧眼睑低垂，表达较低愉悦", "pose":[.70,-.36,0,1,1,"round"]},
    "shy": {"name":"害羞", "description":"轻轻眯眼，向下避开视线", "pose":[.65,-.1,.20,1,1,"round"]},
    "bored": {"name":"无聊", "description":"半睁眼，动作和注视幅度减小", "pose":[.48,0,0,1,1,"round"]},
    "confused": {"name":"疑惑", "description":"一高一低的眼睑，轻微侧看", "pose":[.88,-.1,0,.62,1.15,"round"]},
    "playful": {"name":"顽皮", "description":"不对称笑眼，主动准备玩耍", "pose":[1,0,.48,.8,1.05,"round"]},
    "wink": {"name":"单眼眨眼", "description":"左眼闭合、右眼保持注视；仅手动预览", "pose":[1,0,0,0,1,"round"]},
    "asymmetric": {"name":"大小眼", "description":"新事物让它拿不准，一只眼缩小、一只眼认真观察", "pose":[1,0,0,1,1,"round"], "eye_scale":[.52,1], "pupil_scale":1},
    "tinyeyes": {"name":"豆豆眼", "description":"被突然的强刺激吓懵，两只眼变得特别小", "pose":[1,0,0,1,1,"round"], "eye_scale":[.24,.24], "pupil_scale":1},
    "dilated": {"name":"瞳孔放大", "description":"看到喜欢的人或玩具，安全又兴奋地投入关注", "pose":[1,0,0,1,1,"round"], "pupil_scale":2.5},
    "pinpoint": {"name":"紧缩瞳孔", "description":"面对不确定威胁，收紧瞳孔、集中警戒", "pose":[1,.12,0,1,1,"small"], "pupil_scale":.48},
    "skeptical": {"name":"审视", "description":"一侧眼睑压低，谨慎地判断目标", "pose":[.70,.20,0,.55,1.2,"round"]},
}


def auto_mode(s, p, behavior, owner):
    if behavior=="sleep": return "asleep"
    if behavior=="rest" or s["sleep_pressure"]>.72: return "sleepy"
    if s["stress"]>.6: return "annoyed" if s["comfort"]<.5 else "wary"
    if s["arousal"]>.72 and s["security"]<.62: return "startled"
    if behavior=="withdraw" or s["security"]<.48: return "wary"
    if s["mood"]<.32: return "sad"
    if behavior=="touch": return "affectionate" if s["trust"]>.55 else "happy"
    if behavior=="play": return "dilated" if s["arousal"]>.8 and s["security"]>.6 else "excited" if s["arousal"]>.55 else "playful"
    if owner and s["trust"]<.4 and p["boldness"]<.35: return "shy"
    if behavior=="socialize": return "happy" if s["mood"]>.6 else "neutral"
    if s["boredom"]>.6: return "bored"
    if behavior=="explore": return "curious"
    if behavior=="observe":
        if s["exploration"]>.6 and s["security"]<.65: return "asymmetric"
        if s["attention"]<.35: return "skeptical"
        return "focused" if p["persistence"]>.7 else "curious"
    return "neutral"


def eye_appearance(state, traits, behavior, owner, mode="auto", style="organic"):
    resolved = auto_mode(state,traits,behavior,owner) if mode=="auto" else mode
    definition = EYE_MODES[resolved]
    openness,tilt,bottom,left,right,pupil = definition["pose"]
    # State still modulates a pose. Sleep and wink intentionally permit full closure.
    gain = .85+.15*state["arousal"]
    eye = lambda scale,index: {"openness":round(min(1,openness*scale*gain),3),"lid_tilt":tilt,
                         "lower_lid":bottom,"pupil_shape":pupil,
                         "eye_scale":definition.get("eye_scale",[1,1])[index],"pupil_scale":definition.get("pupil_scale",1)}
    return {"mode":resolved,"mode_control":mode,"style":style,"label":definition["name"],
            "description":definition["description"],"left":eye(left,0),"right":eye(right,1)}
