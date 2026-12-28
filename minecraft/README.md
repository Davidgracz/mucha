# Mucha w Minecrafcie

Mod NeoForge 21.1.269 lub nowszy dla Minecrafta 1.21.1. Daje Musze z Discorda ciało w grze. Potrzebują go serwer i każdy gracz.

**Co już działa:** mucha lata, omija ściany, siada i zasypia, gdy bot nie działa.
**Czego jeszcze nie ma:** Mucha nie dostaje bodźców z gry i nie wysyła poleceń, więc po połączeniu budzi się i czeka w miejscu. To etap 3 w [PLAN.md](PLAN.md).

## Budowanie

Wymaga Javy 21 (`JAVA_HOME`). W folderze `minecraft`:

```powershell
.\gradlew.bat build
```

Gotowy plik: `build/libs/mucha-neoforge-1.21.1-0.1.0.jar`, do folderu `mods`.

## Połączenie z Muchą

Mod łączy się tylko z `127.0.0.1`, więc Mucha musi działać na tej samej maszynie z włączonym mostem (główny `README.md`, „Most do Minecrafta"). Token podaje się serwerowi gry w zmiennej `MUCHA_MINECRAFT_TOKEN` albo w `config/mucha-common.toml`. Gracze go nie potrzebują i nie dostają. Port zmienia `MUCHA_MINECRAFT_PORT` albo ten sam plik.

Bez połączenia mucha siada w najbliższym bezpiecznym miejscu i śpi. Mod sam próbuje połączyć się ponownie, najpóźniej co 30 sekund, a po odrzuconym tokenie co minutę.

## Komendy (administrator)

| Komenda | Działanie |
|---|---|
| `/mucha przywolaj` | stawia Muchę przy Tobie; poprzednie ciało znika |
| `/mucha status` | czy mózg jest połączony i gdzie jest ciało |
| `/mucha recznie tak` / `nie` | próby bez mózgu: komendy niżej działają, a polecenia Muchy są pomijane |
| `/mucha lec X Y Z`, `siadz`, `zostan` | ręczne polecenia, najdalej 48 bloków |

Mucha jest na świecie tylko jedna. Zabita na razie nie odradza się sama, trzeba ją przywołać.

## Kto decyduje

Ciało nie ma własnych zachowań, losowego latania ani reakcji na graczy. Bez polecenia zostaje tam, gdzie jest. Samo wybiera tylko drogę do celu i miejsce lądowania (najbliższe bezpieczne, zawsze w tej samej kolejności).

Polecenia mózgu, jako JSON przez most: `{"type": "fly_to", "x": 1.5, "y": 70, "z": -3}`, `{"type": "land"}`, `{"type": "stay"}`. Nieznane i niepoprawne są pomijane.

## Testy

```powershell
.venv\Scripts\python.exe minecraft\test_moda.py
```

Uruchamia serwer testowy z 10 testami w grze i łączy go z prawdziwym mostem Muchy, bez Discorda. Bez Pythona można puścić same testy w grze: `gradlew runGameTestServer`.

`gradlew runZdjecia` otwiera grę na pół minuty i zapisuje zdjęcia muchy w `run/zdjecia/screenshots`. Tekstury i pokój testowy tworzą skrypty z `narzedzia/`.
