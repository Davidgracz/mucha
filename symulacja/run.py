from harness import *
import argparse
from collections import Counter
p=argparse.ArgumentParser(); p.add_argument("--name"); p.add_argument("--seed",type=int,default=67); p.add_argument("--min",type=float,default=60)
p.add_argument("--fatigue",type=float); p.add_argument("--chat",type=float,default=0); p.add_argument("--recall",type=float); p.add_argument("--kill",action="store_true"); p.add_argument("--start",action="store_true"); p.add_argument("--move",type=float,default=300)
a=p.parse_args()
async def main():
    def tw(cfg,st):
        if a.recall is not None: st(cfg.voice,"autobiographical_recall_magnitude",a.recall)
    c,g,d=make(a.seed,fatigue=a.fatigue,tweak=tw)
    if a.kill:
        c.brain.matrix=c.brain.matrix*0; c.connectome.matrix=c.connectome.matrix*0
    R=random.Random(a.seed)
    for i in (21,22,23): await g._move(g.humans[i], g.voice_channels[0 if i<23 else 1])
    if a.start: await g.voice_channels[0].connect()
    win=Counter(); tb=Counter(); margins=[]; goal=0; inj=0; n=0; rec=Counter(); sig=[]; sleep=[]; last=None; ntick=int(a.min*12); nextmove=a.move; chat=a.chat; fat=[]; tm=0; conn=0; seen_last=None
    for t in range(ntick):
        await clock.advance(5)
        if clock.off>=nextmove:
            nextmove+=R.uniform(.5,1.5)*a.move; m=g.humans[R.choice([21,22,23])]
            ch=R.choice(g.voice_channels+[None]); 
            if getattr(m.voice,"channel",None) is not ch: await g._move(m,ch)
        if a.chat and clock.off>=chat: chat+=a.chat; c._note_external_activity("text")
        x=real_time.time(); await IDLE(c); tm+=real_time.time()-x
        if t%3==2: await VOICE(c)
        conn+= g.voice_client is not None
        s=c._sleep_debug["state"]
        if s!=last: sleep.append((round(clock.off),s,c._sleep_debug["reason"],round(c.brain.internal_drive_value("fatigue"),2))); last=s
        dec=c._autonomous_candidate_debug.get("decision"); u=c._autonomous_candidate_debug.get("updated_at")
        if dec and u!=seen_last:
            seen_last=u; n+=1; win[dec["action"]]+=1; k=dec["competition"]; tb[str(k["tie_break"])]+=1; margins.append(k["raw_winner_margin"])
            goal+=bool(dec["goal"].get("active")); r=dec["autobiographical_recall"]; inj+=bool(r.get("injected"))
            for m in r.get("memories",[]): rec[(m["kind"],m["action"],"ext" if m["external_effect"] else "int")]+=1
            sig+= [abs(i["magnitude"]) for i in r.get("injected",[])]
    db=c.voice_episodes.db; margins.sort(); q=lambda f: round(margins[int(f*(len(margins)-1))],4) if margins else None
    import sqlite3
    out=dict(name=a.name,ticks=n,ms=round(1000*tm/ntick),win=dict(win),tie=dict(tb),margin_q10_50_90=[q(.1),q(.5),q(.9)],goal_share=round(goal/max(1,n),2),recall_injected_share=round(inj/max(1,n),2),
      recall_mix={"/".join(k):v for k,v in rec.most_common(6)}, cue_mean=round(sum(sig)/len(sig),4) if sig else 0, cue_max=round(max(sig),4) if sig else 0, connected_share=round(conn/ntick,2),
      rows=db.execute("select kind,action,external_effect,round(avg(salience),2),count(*) from autobiographical_events group by 1,2,3 order by 5 desc").fetchall(),
      state_kb=round((db.execute("select avg(length(state_json)) from autobiographical_events").fetchone()[0] or 0)/1024,1),
      moves=g.log[:14], nmoves=len(g.log), sleep=sleep[:16], fatigue=round(c.brain.internal_drive_value("fatigue"),2),
      pers={k:round(v,3) for k,v in c.brain._personality_values.items()}, syn=len(c.brain._synaptic_delta_map), rewards=Counter((r["action"],r["source"],round(r["amount"],3)) for r in c._reward_history).most_common(6))
    (BASE/f"sim/out_{a.name}.json").write_text(json.dumps(out,default=str))
    for k,v in out.items(): print(k,":",v)
asyncio.run(main())
