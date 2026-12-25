# writer = real VoiceEpisodicMemory, concurrent real backup function, 25 s
from harness import *
import sqlite3, threading, importlib.util
sp=importlib.util.spec_from_file_location("bk",AUDIT/"tools/backup_learned_state.py"); bk=importlib.util.module_from_spec(sp); sp.loader.exec_module(bk)
d=pathlib.Path(tempfile.mkdtemp(dir=BASE)); src=d/"voice_episodes.sqlite3"
ep=EP.VoiceEpisodicMemory(database=src); stop=False; res=[]
def backups():
    i=0
    while not stop:
        o=d/f"b{i}.sqlite3"
        try: bk.sqlite_backup(src,o); k=sqlite3.connect(o); res.append((k.execute("pragma integrity_check").fetchone()[0],k.execute("select count(*) from autobiographical_events").fetchone()[0])); k.close()
        except Exception as x: res.append((type(x).__name__+str(x),0))
        o.unlink(missing_ok=True); i+=1; real_time.sleep(.3)
th=threading.Thread(target=backups); th.start(); t0=real_time.time(); n=0; err=0; worst=0
while real_time.time()-t0<25:
    x=real_time.time()
    try: ep.record_autobiographical_event(kind="autonomy",guild_id=1,action="stay",state={"p":"x"*3000}); n+=1
    except Exception as e: err+=1; print(e)
    worst=max(worst,real_time.time()-x)
stop=True; th.join()
from collections import Counter
print("writes",n,"errors",err,"worst write ms",round(worst*1000),"backups",Counter(r[0] for r in res)); print("live integrity",ep.db.execute("pragma integrity_check").fetchone())
