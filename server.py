#!/usr/bin/env python3
"""Local Life Engine lab; optional USB display support uses PySerial."""
import argparse
import json
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from life_engine.model import BEHAVIORS, EVENTS, PRESETS, STATES, TRAITS, preset_traits
from life_engine.simulation import SCENARIOS, Simulation
from life_engine.eyes import EYE_MODES, EYE_STYLES
from life_engine.voice import KINDS, VOICE_RANGES
from life_engine.device import DisplayBridge
from life_engine.speaker import ComputerSpeaker

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8766)
    parser.add_argument("--db",default=str(ROOT/"data"/"lifeengine.sqlite3"))
    args = parser.parse_args()
    Path(args.db).parent.mkdir(parents=True,exist_ok=True)
    sim = Simulation(args.db)
    lock = threading.Lock()
    device = DisplayBridge()
    speaker = ComputerSpeaker()
    device_lock = threading.Lock()

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self,*a,**kw):
            super().__init__(*a,directory=str(ROOT/"web"),**kw)

        def reply(self,data,status=200,mime="application/json; charset=utf-8",attachment=None):
            body = data if isinstance(data,bytes) else json.dumps(data,ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            if attachment:
                self.send_header("Content-Disposition",f'attachment; filename="{attachment}"')
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            route = urlparse(self.path).path
            if route=="/api/speaker/status":
                return self.reply(speaker.status())
            if route=="/api/device/status":
                return self.reply(device.status())
            with lock:
                if route=="/api/meta":
                    return self.reply({"traits":TRAITS,"states":STATES,"behaviors":BEHAVIORS,"events":EVENTS,
                                       "eye_modes":EYE_MODES,"eye_styles":EYE_STYLES,"voice_kinds":KINDS,"voice_ranges":VOICE_RANGES,
                                       "presets":{k:{"name":v[0],"traits":preset_traits(k)} for k,v in PRESETS.items()},
                                       "scenarios":{k:{"name":v["name"],"description":v["description"]} for k,v in SCENARIOS.items()}})
                if route=="/api/state":
                    return self.reply(sim.snapshot())
                if route=="/api/voice.wav":
                    query=parse_qs(urlparse(self.path).query)
                    try:
                        if query.get("run",[sim.run_id])[0]!=sim.run_id:
                            raise ValueError("实验已经切换，请重新试听")
                        return self.reply(sim.audio(query.get("pet_id",["0"])[0],query.get("command_id",[""])[0]),mime="audio/wav")
                    except ValueError as error:
                        return self.reply({"error":str(error)},400)
                if route=="/api/export.json":
                    return self.reply(sim.export_json(),mime="application/json; charset=utf-8",attachment=f"lifeengine-{sim.run_id}.json")
                if route=="/api/export.csv":
                    return self.reply(sim.export_csv(),mime="text/csv; charset=utf-8",attachment=f"lifeengine-{sim.run_id}.csv")
            if route.startswith("/api/"):
                return self.reply({"error":"接口不存在"},404)
            super().do_GET()

        def do_POST(self):
            try:
                # Browser cross-origin requests must not mutate the local lab.
                origin = self.headers.get("Origin")
                if origin and origin not in (f"http://localhost:{args.port}",f"http://127.0.0.1:{args.port}"):
                    return self.reply({"error":"只允许本地同源操作"},403)
                if self.headers.get_content_type()!="application/json":
                    return self.reply({"error":"需要 JSON 请求"},415)
                route = urlparse(self.path).path
                length = int(self.headers.get("Content-Length",0))
                limit = 80000 if route=="/api/device/frame" else 32768
                if not 0<length<=limit:
                    raise ValueError("请求大小无效")
                data = json.loads(self.rfile.read(length))
                if not isinstance(data,dict):
                    raise ValueError("请求必须是对象")
                if route=="/api/speaker/stop":
                    speaker.stop()
                    return self.reply(speaker.status())
                if route=="/api/speaker/play":
                    volume=data.get('volume',.35)
                    if type(volume) not in (int,float) or not 0<=volume<=.6:
                        raise ValueError('音量无效')
                    with lock:
                        if data.get('run')!=sim.run_id:
                            raise ValueError('实验已经切换，请重新播放')
                        wav=sim.audio(data.get('pet_id','0'),data.get('command_id',''))
                    return self.reply(speaker.play(wav,volume))
                if route=="/api/device/connect":
                    with device_lock:
                        return self.reply(device.connect(data.get('port')))
                if route=="/api/device/disconnect":
                    with device_lock:
                        return self.reply(device.disconnect())
                if route=="/api/device/frame":
                    return self.reply(device.send(data))
                with lock:
                    if route=="/api/reset": result = sim.reset(data)
                    elif route=="/api/step": result = sim.step(data.get("seconds",1))
                    elif route=="/api/event": result = sim.event(data)
                    elif route=="/api/edit": result = sim.edit(data)
                    elif route=="/api/scenario": result = sim.scenario_start(data.get("key"))
                    elif route=="/api/vocalize": result = sim.vocalize(data)
                    elif route=="/api/learn": result = sim.learn(data)
                    else: return self.reply({"error":"接口不存在"},404)
                self.reply(result)
            except (ValueError,TypeError,KeyError) as error:
                self.reply({"error":str(error)},400)

    server = ThreadingHTTPServer(("127.0.0.1",args.port),Handler)
    print(f"Life Engine Lab: http://localhost:{args.port}",flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        device.disconnect()
        speaker.stop()
        sim.db.close()


if __name__=="__main__":
    main()
