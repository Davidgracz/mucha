# Mucha w Minecrafcie

Mod NeoForge 21.1.268 lub nowszy dla Minecrafta 1.21.1. Daje Musze z Discorda ciało w grze. Potrzebują go serwer i każdy gracz.

**Co już działa:** Mucha widzi graczy, potwory, ogień, noc i deszcz, a jej sieć wybiera, co robić: podlecieć do kogoś, zwiedzać, usiąść, zostać albo uciec. Czyta publiczny czat i odpowiada na nim. Gdy bot nie działa, siada i zasypia.
**Czego jeszcze nie ma:** nagród i kar (karmienie, głaskanie, uderzenia) oraz łączenia kont z Discordem. To etap 4 w [PLAN.md](PLAN.md).

## Budowanie

Wymaga Javy 21 (`JAVA_HOME`). W folderze `minecraft`:

```powershell
.\gradlew.bat build
```

Gotowy plik: `build/libs/mucha-neoforge-1.21.1-0.1.1.jar`, do folderu `mods`.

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

Decyduje connectome. Ciało nie ma własnych zachowań, losowego latania ani reakcji na graczy. Bez polecenia zostaje tam, gdzie jest.

| Decyzja | Kto |
|---|---|
| lecieć do gracza, zwiedzać, usiąść, zostać, uciekać | sieć: każdy gracz i każde miejsce to osobna opcja |
| dokąd uciekać | sieć, w drugim głosowaniu |
| lecieć dalej czy zmienić zdanie w locie | sieć |
| czy się odezwać i co powiedzieć | sieć, tak samo jak na Discordzie |
| jak silny jest bodziec (bliżej, jedzenie, noc, strach) | kod: `mucha/minecraft_mind.py` |
| droga do celu, omijanie ścian, miejsce lądowania | ciało |
| co ile decyduje (3 s i po uderzeniu), najdalej 40 bloków od graczy | kod |

Kierunki zwiedzania są względem ciała (w przód, w lewo), a nie stron świata. Sieć ma wrodzone skłonności do niektórych opcji i przy stronach świata Mucha uciekałaby zawsze w ten sam róg mapy.

## Wiadomości przez most (JSON)

| Od moda | Pola |
|---|---|
| `senses` | `busy`, `night`, `rain`, `hurt`, `players` (`id`, `name`, `distance`, `food`), `threats` (`kind`: `monster`, `fire`, `attacker`; `distance`, `x`, `y`, `z`), `places` (`key`, `x`, `y`, `z`) |
| `chat` | `id`, `name`, `text` |

| Od Muchy | Działanie |
|---|---|
| `fly_to` z `x`, `y`, `z` | leci do punktu, najdalej 48 bloków |
| `approach` z `player` | leci do gracza |
| `land`, `stay` | siada, zostaje |
| `say` z `text` | czat i dymek nad głową |
| `bubble` z `text` | sam dymek: to, co Mucha mówi na kanale głosowym Discorda |

Nieznane i niepoprawne są pomijane.

## Prywatność

Mucha uczy się słów z publicznego czatu i może ich użyć na Discordzie. Każdy gracz dostaje o tym wiadomość przy pierwszym wejściu. Szeptów (`/msg`) i komend mod nie wysyła. Dziennik decyzji nie zawiera nicków, UUID ani treści. Czatu z gry nie przepisuje na Discorda ani odwrotnie.

## Testy

```powershell
.venv\Scripts\python.exe minecraft\test_moda.py
```

Uruchamia serwer testowy z 14 testami w grze i łączy go z całą Muchą, bez Discorda i z pustą pamięcią. Bez Pythona można puścić same testy w grze: `gradlew runGameTestServer`.

`gradlew runZdjecia` otwiera grę na pół minuty i zapisuje zdjęcia muchy w `run/zdjecia/screenshots`. Tekstury i pokój testowy tworzą skrypty z `narzedzia/`.
