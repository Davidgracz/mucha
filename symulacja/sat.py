from harness import *
from collections import Counter
import numpy as np
async def main():
    c,g,d=make(1); b=c.brain
    for i in (21,22,23): await g._move(g.humans[i], g.voice_channels[0 if i<23 else 1])
    first=None; W=Counter(); S=[]; st=real_time.time(); n=0
    while real_time.time()-st<35 and n<420:
        n+=1; await clock.advance(5); await IDLE(c)
        if n%3==2: await VOICE(c)
        k=c._autonomous_candidate_debug["decision"]["competition"]; hi={a:v for a,v in k["scores"].items() if v>.9}; S.append(hi)
        if hi and first is None: first=n*5
        W[(k["action"],"SAT" if hi else "normal")]+=1
    act=Counter(a for h in S for a in h); means={a:round(float(np.mean(b.compute.to_cpu(b.state)[p])),3) for a,p in b._action_output_pools.items()}
    print("ticks",n,"first saturated s",first,"saturated ticks by action",dict(act),"\n winners",dict(W),"\n final pool means",means)
asyncio.run(main())
