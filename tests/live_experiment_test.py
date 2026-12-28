"""Eksperyment na żywo, bez Discorda: odmowy, ukryty plan, brak danych o ludziach, stop przy osobie bez zgody."""
import asyncio, json, os, pathlib, random, shutil, sqlite3, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
os.environ["MUCHA_CODE"] = str(ROOT)
sys.path[:0] = [str(ROOT), str(ROOT / "symulacja" / "connectome")]
import lib
import na_zywo as N

LUDZIE = {21 + i: f"Osoba-{i}" for i in range(4)}
OBCY = 555_000_111_222


def odmowa(f, *a):
    try: f(*a)
    except N.Odmowa as e: return str(e)
    raise AssertionError("brak odmowy")


def ustaw(folder, **k): N.write(folder / "ustawienia.json", N.read(folder / "ustawienia.json") | k)


def swiat(blok, minuty):
    os.chdir(blok); lib.clock.__init__()
    cfg = lib.CF.load_config("config.toml")
    c = N.klient(lib.Sim, 1, set(LUDZIE), minuty)(cfg); me = lib.Member(999, "Mucha", True)
    g = lib.Guild(1, me, 6); c._me = me; c._g = [g]; g.client = c
    for i, n in LUDZIE.items(): m = lib.Member(i, n); m.guild = g; g.humans[i] = m
    return c, g


async def blok(d, minuty):
    c, g = swiat(d, 10**6)
    async def przebieg():
        # imiona i ID nie mogą zostać w żadnym pliku bloku
        await lib.world(c, g, minuty, 3)
        assert c.powod is None
        await c.on_message(object()); await c.on_raw_reaction_add(object())
        g.humans[OBCY] = obcy = lib.Member(OBCY, "Osoba-obca"); obcy.guild = g
        await g._move(obcy, g.voice_channels[0])
        assert c.powod == "na kanał weszła osoba bez zgody", c.powod
    await przebieg()


async def obcy_serwer(d):
    c, g = swiat(d, 1); c._g = [g, lib.Guild(2, lib.Member(998, "x", True), 1)]
    await c.on_ready(); assert "innym serwerze" in c.powod


def main():
    N.asyncio = lib.AShim()
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="badanie_test_")); f = tmp / "b"
    try:
        N.przygotuj(f, bloki=2, minuty=1)
        assert sorted(x["siec"] for x in N.read(f / "NIE_OTWIERAC_plan.json")) == ["real", "shuf_class"]
        # bez zgód i decyzji człowieka nic nie ruszy, a kolejne braki są nazwane
        assert "komisji" in odmowa(N.sprawdz, f); ustaw(f, komisja_etyczna="test")
        assert "serwer_id" in odmowa(N.sprawdz, f); ustaw(f, serwer_id="1")
        assert "Za mało zgód" in odmowa(N.sprawdz, f)
        z = f / "zgody.csv"
        z.write_text("discord_id;data_zgody\n21;\n", encoding="utf-8"); assert "datę" in odmowa(N.sprawdz, f)
        z.write_text("discord_id;data_zgody\n21;2999-01-01\n", encoding="utf-8"); assert "datę" in odmowa(N.sprawdz, f)
        z.write_text("discord_id;data_zgody\n21;2026-01-01\n22;2026-01-01\n", encoding="utf-8")
        assert ".env" in odmowa(N.sprawdz, f)
        zywy = N.token_of(ROOT / ".env")
        if zywy:
            (f / ".env").write_text("DISCORD_TOKEN=" + zywy, encoding="utf-8")
            try: assert "działającej Muchy" in odmowa(N.sprawdz, f)
            finally: (f / ".env").unlink()
        (f / ".env").write_text("DISCORD_TOKEN=probny", encoding="utf-8"); assert N.sprawdz(f)[1] == {21, 22}
        assert not list((f / "bloki").iterdir())
        assert "Odbyło się 0" in odmowa(N.wynik, f)

        prawdziwa = N.hashlib.sha256((ROOT / "data/connectome/matrix.npz").read_bytes()).digest()
        sieci = []
        for i in range(2):
            d = N.nowy_blok(f); m = lib.sparse.load_npz(d / "data/connectome/matrix.npz"); sieci.append(m)
            asyncio.run(blok(d, 25)); os.chdir(ROOT); N.write(d / "koniec.json", dict(powod="czas", minut=25))
            r, n = N.miara(d); print("blok", d.name, "zgodność", None if r is None else round(r, 2), "wyborów", n); assert n >= 3
            for o in lib.DBS: o.close()
            dane = b"".join(p.read_bytes() for p in (d / "state").rglob("*") if p.is_file())
            for n_ in LUDZIE.values(): assert n_.encode() not in dane, n_
            assert b"Osoba-obca" not in dane and str(OBCY).encode() not in dane
            for db in (d / "state").glob("*.sqlite3"):
                with sqlite3.connect(db) as q:
                    for t in ("social_user_affinity", "social_word_user", "word_unigram", "voice_episodes"):
                        if q.execute("select 1 from sqlite_master where name=?", (t,)).fetchone(): assert not q.execute(f"select count(*) from {t}").fetchone()[0], t
                q.close()
        assert sieci[0].nnz and (sieci[0] != sieci[1]).nnz > 1_000_000
        assert "już się odbyły" in odmowa(N.nowy_blok, f)
        w = N.wynik(f, 200, 1); assert len(w["real"]) == len(w["losowe"]) == 1 and "p" not in w
        assert prawdziwa == N.hashlib.sha256((ROOT / "data/connectome/matrix.npz").read_bytes()).digest()

        # wynik wykrywa prawdziwą różnicę i nie widzi jej, gdy jej nie ma
        stare = N.miara
        for roznica, znaczace in ((0.5, True), (0.0, False)):
            e = tmp / f"e{znaczace}"; N.przygotuj(e, bloki=20); R = random.Random(1)
            # stały plan: przy losowym test z założenia zawodziłby w ok. 5% uruchomień
            N.write(e / "NIE_OTWIERAC_plan.json", [dict(siec=x, ziarno=0) for x in ["real", "shuf_class"] * 10])
            for i, p in enumerate(N.read(e / "NIE_OTWIERAC_plan.json")):
                (e / "bloki" / f"{i + 1:02d}").mkdir(); N.write(e / "bloki" / f"{i + 1:02d}" / "koniec.json", dict(powod="czas"))
            plan = N.read(e / "NIE_OTWIERAC_plan.json")
            N.miara = lambda b: (roznica * (plan[int(b.name) - 1]["siec"] == "real") + R.gauss(0, .1), 30)
            assert (N.wynik(e, 2000)["p"] < .05) is znaczace
        N.miara = stare
        asyncio.run(obcy_serwer(f / "bloki" / "01"))
        print("LIVE EXPERIMENT TEST OK")
    finally:
        os.chdir(ROOT)
        for o in lib.DBS: o.close()
        shutil.rmtree(tmp, ignore_errors=True)


main()
