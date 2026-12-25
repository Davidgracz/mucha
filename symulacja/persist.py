from harness import *
import numpy as np, sqlite3, shutil, subprocess, threading
async def main():
    c,g,d=make(7)
    for i in (21,22,23): await g._move(g.humans[i], g.voice_channels[0])
    for t in range(150):
        await clock.advance(5); await IDLE(c)
        if t%3==2: await VOICE(c)
    b=c.brain; b.save(); keep=lambda b:dict(pers=dict(b._personality_values),obs=dict(b._personality_observations),intent=(b._intention_action,round(b._intention_strength,3)),goal=(b._goal_motivation,round(b._goal_progress,3),b._goal_step_count),drives={k:round(v,4) for k,v in b._internal_drive_values.items()},syn=len(b._synaptic_delta_map),ticks=b.tick_count,policy={k:round(v,4) for k,v in b._action_policy_bias.items()})
    A=keep(b); nb=c.voice_episodes.db.execute("select count(*) from autobiographical_events").fetchone()[0]
    c2,_,_=make(7,state_dir=d); B=keep(c2.brain); nb2=len(c2.voice_episodes.autobiographical_memories(500))
    for k in A: print("restart",k,"SAME" if A[k]==B[k] else f"DIFF {A[k]} -> {B[k]}")
    print("state corr",np.corrcoef(b.state,c2.brain.state)[0,1],"autobio rows",nb,nb2)
    # shape mismatch
    e=pathlib.Path(tempfile.mkdtemp(dir=BASE)); z=dict(np.load(d/"brain_state.npz")); z["state"]=z["state"][:-1]; z["plastic_bias"]=z["plastic_bias"][:-1]; z["eligibility"]=z["eligibility"][:-1]; np.savez_compressed(e/"brain_state.npz",**z)
    c3,_,_=make(7,state_dir=e); print("mismatched connectome size: loads silently, plastic_bias nonzero:",int(np.count_nonzero(c3.brain.plastic_bias)),"vs original",int(np.count_nonzero(b.plastic_bias)))
    # truncated
    e=pathlib.Path(tempfile.mkdtemp(dir=BASE)); raw=(d/"brain_state.npz").read_bytes(); (e/"brain_state.npz").write_bytes(raw[:len(raw)//2])
    try: make(7,state_dir=e); print("truncated: loaded?!")
    except Exception as x: print("truncated state file: startup fails with",type(x).__name__,"(file kept:",(e/"brain_state.npz").stat().st_size>0,")")
    # affect contributes to salience?
    f=c.voice_episodes._autobiographical_salience; kw=dict(external_effect=False,success=True,predicted_reward=0,actual_reward=0,prediction_error=0)
    af=b.affective_state_diagnostics(); hi={**af,"values":{k:1.0 for k in af["values"]}}; lo={**af,"values":{k:0.0 for k in af["values"]}}
    print("salience affect=0:",f(state={"affective":lo},**kw)," affect=1:",f(state={"affective":hi},**kw))
    # recall window
    ep=c.voice_episodes; ep.db.execute("delete from autobiographical_events"); s=c._autobiographical_state_snapshot(); now=clock.time()
    ep.record_autobiographical_event(kind="autonomy",guild_id=1,channel_id=11,user_ids=[21,22],action="voice_join",external_effect=True,actual_reward=0.9,prediction_error=.8,state=s,now=now-3600,detail="IMPORTANT")
    q=lambda: any(m["detail"]=="IMPORTANT" for m in ep.autobiographical_recall(kind="autonomy",guild_id=1,channel_id=11,user_ids=[21,22],now=now)["memories"])
    print("important memory recalled with 0 noops:",q())
    for i in range(330): ep.record_autobiographical_event(kind="autonomy",guild_id=1,channel_id=11,user_ids=[21,22],action="stay",state=s,now=now-3600+i*5)
    print("after 330 NOOP rows (~28 min of active goal):",q())
    ts=[]
    for _ in range(5): x=real_time.time(); q(); ts.append(real_time.time()-x)
    print("recall ms",round(1000*sorted(ts)[2]),"state json KB",round(len(json.dumps(s))/1024,1))
    db=sqlite3.connect(str(d/"voice_episodes.sqlite3")); print("bytes/row",db.execute("select avg(length(state_json)) from autobiographical_events").fetchone(), "journal",db.execute("pragma journal_mode").fetchone())
asyncio.run(main())
