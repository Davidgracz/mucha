from harness import *
import aiohttp
async def main():
    os.environ["MUCHA_DASHBOARD_PASSWORD"]="test-only"
    def tw(cfg,st): st(cfg.web_ui,"port",18765)
    c,g,d=make(9,tweak=tw)
    for i in (21,22): await g._move(g.humans[i], g.voice_channels[0])
    for t in range(60):
        await clock.advance(5); await IDLE(c)
        if t%3==2: await VOICE(c)
    x=real_time.time(); s=await c._console_snapshot(); print("snapshot ms",round(1000*(real_time.time()-x)),"KB",len(json.dumps(s,default=str))//1024)
    print("personality match",s["personality_state"]["traits"].keys()==c.brain.personality_state_diagnostics()["traits"].keys(),"sleep",s["sleep"]["state"],"circ",s["circadian"]["state"],"goal",s["goal_state"].get("motivation")==c.brain._goal_motivation,"tick",c.brain.tick_count)
    print("autobio shown",len(s["autobiographical_memory"]["recent"]),"actions",[m["action"] for m in s["autobiographical_memory"]["recent"]][:12])
    await c.web_ui.start()
    async with aiohttp.ClientSession() as h:
        for p in ("/","/autonomy","/config","/api/state","/api/config","/api/system","/public","/api/public/state","/neuromap","/health"):
            async with h.get("http://127.0.0.1:18765"+p,allow_redirects=False) as r: 
                t=await r.text(); print("anon",p,r.status,len(t),"LEAKS user names" if 'U1' in t else "")
    await c.web_ui.stop()
asyncio.run(main())
