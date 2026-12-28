"""Eksperyment na żywo: osobny bot, osobny serwer, tylko osoby, które wyraziły zgodę.

python na_zywo.py przygotuj FOLDER     tworzy folder badania i ukryty plan bloków
python na_zywo.py start FOLDER         uruchamia następny blok (odmawia bez zgód)
python na_zywo.py wynik FOLDER         liczy wynik, dopiero gdy wszystkie bloki się odbyły

Bot badawczy nie czyta wiadomości, nie nagrywa, nie mówi i się nie uczy. Kończy blok,
gdy na kanał głosowy wejdzie ktoś spoza listy zgód. Nie używa plików działającej Muchy
poza kodem i prawdziwym connectome, które tylko czyta. Zasady: EKSPERYMENT_NA_ZYWO.md.
"""
import asyncio, csv, hashlib, json, os, pathlib, random, secrets, shutil, sys, time
from datetime import date

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(HERE)]

# Wyłączone wszystko, co zbiera dane o ludziach, uczy się albo dodaje przypadkowe bodźce.
OVERRIDES = {
    "brain": dict(backend="cpu", plasticity_lr=0.0, synaptic_plasticity_enabled=False,
                  connectome_dir="data/connectome", state_file="state/brain_state.npz"),
    "language": dict(database="state/language.sqlite3", spontaneous_text=False),
    "voice": dict(stt_enabled=False, tts_enabled=False, random_audio_enabled=False, chaser_enabled=False,
                  episodic_prediction_enabled=False, reward_opportunity_enabled=False,
                  episodic_database="state/voice_episodes.sqlite3",
                  blocked_voice_channel_ids=[], blocked_voice_guild_ids=[]),
    "behavior": dict(social_learning_enabled=False, neural_social_memory_enabled=False, decision_log_enabled=True),
    "discord": dict(blocked_text_channel_ids=[]),
    "web_ui": dict(enabled=False),   # panel zdradziłby, która sieć działa
    "console_ui": dict(mode="off"),
    "minecraft": dict(enabled=False),   # bodźce z gry nie należą do badania
}


class Odmowa(Exception):
    """Badania nie wolno teraz uruchomić; treść mówi dlaczego."""


def read(p): return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
def write(p, d): pathlib.Path(p).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def code_hash():
    h = hashlib.sha256()
    for p in sorted([*(ROOT / "mucha").glob("*.py"), HERE / "na_zywo.py", HERE / "tasowanie.py", ROOT / "data/connectome/matrix.npz"]):
        h.update(p.name.encode()); h.update(p.read_bytes())
    return h.hexdigest()


def token_of(p):
    from dotenv import dotenv_values
    return (dotenv_values(p).get("DISCORD_TOKEN") or "").strip() if p.is_file() else ""


def zgody(folder):
    """ID osób z ważną zgodą. Wycofanie zgody = usunięcie wiersza."""
    with (folder / "zgody.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f, delimiter=";") if any(r.values())]
    ids = set()
    for r in rows:
        try:
            if date.fromisoformat(r["data_zgody"].strip()) > date.today(): raise ValueError
            ids.add(int(r["discord_id"]))
        except (ValueError, KeyError, AttributeError, TypeError):
            raise Odmowa("zgody.csv: każdy wiersz musi mieć discord_id i datę zgody RRRR-MM-DD, nie z przyszłości.")
    return ids


def sprawdz(folder):
    """Warunki startu. Zwraca (ustawienia, ID osób) albo zgłasza Odmowa."""
    u = read(folder / "ustawienia.json")
    if u["kod_sha256"] != code_hash(): raise Odmowa("Kod lub connectome zmieniły się od przygotowania badania.")
    if not str(u["komisja_etyczna"]).strip(): raise Odmowa("Wpisz w ustawienia.json, co ustalono w sprawie komisji etycznej.")
    if not str(u["serwer_id"]).strip().isdigit(): raise Odmowa("Wpisz w ustawienia.json serwer_id osobnego serwera badania (w cudzysłowie).")
    ids = zgody(folder)
    if len(ids) < int(u["min_osob"]): raise Odmowa(f"Za mało zgód: {len(ids)}, potrzeba {u['min_osob']}.")
    t = token_of(folder / ".env")
    if not t: raise Odmowa("Brak pliku .env z DISCORD_TOKEN osobnego bota badawczego.")
    if t == token_of(ROOT / ".env"): raise Odmowa("To token działającej Muchy. Badanie wymaga osobnego bota.")
    return u, ids


def przygotuj(folder, bloki=20, minuty=60):
    folder.mkdir(parents=True)
    kolej = ["real"] * (bloki // 2) + ["shuf_class"] * (bloki - bloki // 2)
    random.SystemRandom().shuffle(kolej)
    # Każdy blok z losową siecią dostaje inną sieć. Pliku nie otwieramy do końca badania.
    write(folder / "NIE_OTWIERAC_plan.json", [dict(siec=s, ziarno=secrets.randbelow(10**6)) for s in kolej])
    write(folder / "ustawienia.json", dict(serwer_id="", komisja_etyczna="", min_osob=2, minuty=minuty, bloki=bloki, kod_sha256=code_hash()))
    (folder / "zgody.csv").write_text("discord_id;data_zgody\n", encoding="utf-8")
    (folder / "bloki").mkdir()


def toml(cfg):
    v = lambda x: json.dumps(x, ensure_ascii=False)   # napisy, liczby, listy i true/false są takie same w TOML
    return "\n".join(f"[{s}]\n" + "".join(f"{k} = {v(x)}\n" for k, x in d.items()) for s, d in cfg.items())


def nowy_blok(folder):
    """Tworzy folder następnego bloku: pusty stan i sieć z planu."""
    import numpy as np, tomllib
    from scipy import sparse
    from mucha.config import _deep_merge
    from tasowanie import shuffle
    plan = read(folder / "NIE_OTWIERAC_plan.json")
    n = len(list((folder / "bloki").iterdir()))
    if n >= len(plan): raise Odmowa("Wszystkie bloki już się odbyły. Uruchom: wynik.")
    src, d = ROOT / "data/connectome", folder / "bloki" / f"{n + 1:02d}"
    tmp = folder / "tworzenie"; shutil.rmtree(tmp, ignore_errors=True)
    dst = tmp / "data/connectome"; dst.mkdir(parents=True); (tmp / "state").mkdir()
    for f in ("root_ids.npy", "pools.npz", "neuron_meta.npz"): shutil.copy(src / f, dst / f)
    m = sparse.load_npz(src / "matrix.npz").tocsr()
    if plan[n]["siec"] == "shuf_class":
        g = np.unique(np.load(src / "neuron_meta.npz")["super_class"].astype(str), return_inverse=True)[1]
        m = shuffle(m, plan[n]["ziarno"], g)
    sparse.save_npz(dst / "matrix.npz", m, compressed=False)
    write(dst / "manifest.json", dict(source="badanie: sieć ukryta"))
    cfg = tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
    if (ROOT / "config.local.toml").is_file(): cfg = _deep_merge(cfg, tomllib.loads((ROOT / "config.local.toml").read_text(encoding="utf-8")))
    cfg = _deep_merge(cfg, OVERRIDES); cfg["brain"]["seed"] = 1000 + n
    (tmp / "config.toml").write_text(toml(cfg), encoding="utf-8")
    tmp.rename(d); return d


def klient(Base, serwer, ids, minuty):
    """Mucha z ograniczeniami badania; Base to MuchaClient (albo atrapa w teście)."""
    class Badanie(Base):
        powod = None
        async def on_message(s, m): return
        async def on_raw_reaction_add(s, p): return
        def _obcy(s):
            return any(not m.bot and m.id not in ids for g in s.guilds for c in g.voice_channels for m in c.members)
        async def zakoncz(s, powod):
            if s.powod is None: s.powod = powod; await s.close()
        async def on_ready(s):
            if {g.id for g in s.guilds} != {serwer}: return await s.zakoncz("bot jest na innym serwerze niż serwer badania")
            if s._obcy(): return await s.zakoncz("na kanale jest osoba bez zgody")
            await super().on_ready()
            if s.powod is None and not getattr(s, "_zegar", None): s._zegar = asyncio.create_task(s._koniec())
        async def _koniec(s): await asyncio.sleep(minuty * 60); await s.zakoncz("czas")
        async def on_voice_state_update(s, m, before, after):
            if s._obcy(): return await s.zakoncz("na kanał weszła osoba bez zgody")
            await super().on_voice_state_update(m, before, after)
    return Badanie


def start(folder):
    import logging
    u, ids = sprawdz(folder); d = nowy_blok(folder)
    os.chdir(d); logging.basicConfig(level=logging.WARNING, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
    from mucha.config import load_config
    from mucha.discord_bot import MuchaClient
    bot = klient(MuchaClient, int(u["serwer_id"]), ids, u["minuty"])(load_config("config.toml")); t = time.time()
    print(f"Blok {d.name} z {u['bloki']}, {u['minuty']} min. Przerwanie: Ctrl+C.", flush=True)
    try: bot.run(token_of(folder / ".env"), log_handler=None)
    finally:
        write("koniec.json", dict(powod=bot.powod or "przerwany", minut=round((time.time() - t) / 60, 1)))
        print("Koniec bloku:", bot.powod or "przerwany", flush=True)


def miara(blok):
    """Średnia zgodność (korelacja rang) siły bodźca kanału z odpowiedzią sieci; 0 = przypadek."""
    from scipy.stats import spearmanr
    out = []
    for p in sorted((blok / "state/decisions").glob("*.jsonl")):
        for x in map(json.loads, p.read_text(encoding="utf-8").splitlines()):
            if x["kind"] != "option": continue
            v = [w for k, w in x["options"].items() if k.startswith("voice-affinity:")]
            if len(v) > 2 and len({a for a, _ in v}) > 1 and len({b for _, b in v}) > 1: out.append(float(spearmanr(*zip(*v))[0]))
    return (sum(out) / len(out) if out else None), len(out)


def wynik(folder, losowan=20000, min_wyborow=10):
    import numpy as np
    plan = read(folder / "NIE_OTWIERAC_plan.json"); bloki = sorted((folder / "bloki").iterdir())
    if len(bloki) < len(plan): raise Odmowa(f"Odbyło się {len(bloki)} z {len(plan)} bloków. Wynik przed końcem odsłoniłby plan.")
    a = {"real": [], "shuf_class": []}; poza = []
    for p, b in zip(plan, bloki):
        k = read(b / "koniec.json") if (b / "koniec.json").is_file() else dict(powod="przerwany"); m, n = miara(b)
        if k["powod"] != "czas" or n < min_wyborow: poza.append(dict(blok=b.name, siec=p["siec"], powod=k["powod"], wyborow=n))
        else: a[p["siec"]].append(m)
    r, s = a["real"], a["shuf_class"]; w = dict(real=r, losowe=s, pominiete=poza)
    if len(r) > 1 and len(s) > 1:
        x = np.array(r + s); diff = lambda y: y[:len(r)].mean() - y[len(r):].mean(); d = diff(x); g = np.random.default_rng(0)
        w |= dict(roznica=float(d), p=float((1 + sum(abs(diff(g.permutation(x))) >= abs(d) - 1e-12 for _ in range(losowan))) / (losowan + 1)))
    write(folder / "wynik.json", w); return w


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("przygotuj", "start", "wynik"): sys.exit(__doc__)
    try: r = globals()[sys.argv[1]](pathlib.Path(sys.argv[2]).resolve())
    except Odmowa as e: sys.exit(f"Nie uruchamiam. {e}")
    if r: print(json.dumps(r, ensure_ascii=False, indent=1))
