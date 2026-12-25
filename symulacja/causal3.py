from harness import *
import numpy as np, copy
from collections import defaultdict
seed=int(sys.argv[1])
async def main():
    global inj
    c,g,d=make(seed); b=c.brain
    for i in (21,22,23): await g._move(g.humans[i], g.voice_channels[0 if i<23 else 1])
    rk=[k for k,v in vars(b.compute).items() if "rng" in k.lower() or "random" in type(v).__name__.lower() or "Generator" in type(v).__name__]
    R=defaultdict(list); F=defaultdict(list); st0=real_time.time(); t=0
    KEEP=["state","eligibility","plastic_bias"]
    def run(cue,steps,acts,target,s):
        snap={k:getattr(b,k).copy() for k in KEEP}; rt=b.reward_trace; tc=b.tick_count
        nm=copy.deepcopy({k:v for k,v in vars(b).items() if "neuromod" in k and not callable(v)})
        np.random.seed(s+1)
        if cue=='recall':
            for i in inj: b.inject_action_guided_signed_sensory(i["action"],"t:"+i["action"],i["magnitude"],width=192,hops=3)
        elif cue: b.inject_action_guided_signed_sensory(target,"t",cue,width=192,hops=3)
        np.random.seed(s)
        b.step(steps); k=b.action_competition(acts)
        for n,v in snap.items(): getattr(b,n)[...]=v
        b.reward_trace=rt; b.tick_count=tc; vars(b).update(nm); return k
    while real_time.time()-st0<42:
        t+=1; await clock.advance(5); await IDLE(c)
        if t%3==2: await VOICE(c)
        if t<30 or t%6: continue
        tgt="voice_move" if g.voice_client else "voice_join"; acts=["stay","explore",tgt]
        inj=((c._autonomous_candidate_debug.get("decision") or {}).get("autobiographical_recall") or {}).get("injected",[])
        globals().__setitem__("MG",globals().get("MG",[])+[(c._autonomous_candidate_debug.get("decision") or {}).get("competition",{}).get("raw_winner_margin",0)])
        for steps in (2,4):
            base=run(0,steps,acts,tgt,t)
            for m in (0,.05,.2,1.0,4.0)+(('recall',) if inj else ()):
                k=run(m,steps,acts,tgt,t); key=(steps,m)
                R[key].append(k["scores"][tgt]-base["scores"][tgt]); F[key].append(k["action"]!=base["action"])
    print("median margin",round(float(np.median(MG)),4)); print("seed",seed,"rng attrs",rk,"n",len(R[(2,0)]))
    for k in sorted(R,key=str): print(f"steps={k[0]} cue={str(k[1]):<6} mean {np.mean(R[k]):+.5f} max|.| {np.max(np.abs(R[k])):.5f}  flips {sum(F[k])}/{len(F[k])}")
asyncio.run(main())
