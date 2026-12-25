from harness import *
async def one(seed,f):
    c,g,d=make(seed,fatigue=f)
    for i in (21,22,23): await g._move(g.humans[i], g.voice_channels[0 if i<23 else 1])
    await g.voice_channels[0].connect(); sl=None
    for t in range(48):
        await clock.advance(5); await IDLE(c)
        if t%3==2: await VOICE(c)
        if sl is None and c._sleep_active: sl=t*5+5
    L=g.log; t0=L[0][0]; lv=[x[0]-t0 for x in L if x[2] is None]; jn=[x[0]-t0 for x in L[1:] if x[2]]
    print(f"seed {seed} fatigue {f}: leaves {lv} rejoins/moves {jn} sleep_after {sl}",flush=True)
async def main():
    for s in map(int,sys.argv[2:]): await one(s,float(sys.argv[1]))
asyncio.run(main())
