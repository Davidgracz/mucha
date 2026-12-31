# Mucha w Minecrafcie

Mod NeoForge 21.1.268 lub nowszy dla Minecrafta 1.21.1. Daje Musze z Discorda ciało w grze. Potrzebują go serwer i każdy gracz.

**Co już działa:** Mucha widzi graczy, potwory, ogień, noc i deszcz, a jej sieć wybiera, co robić: podlecieć do kogoś, zwiedzać, usiąść, zostać albo uciec. Czyta publiczny czat i odpowiada w dymku nad głową, bez pisania na czacie. Karmienie, głaskanie i uderzenia zmieniają jej stosunek do gracza, a po połączeniu kont także do tej samej osoby na Discordzie. Gdy bot nie działa, siada i zasypia.
Działa na VPS razem z botem. Wynik pomiaru obciążenia jest w [PLAN.md](PLAN.md).

## Budowanie

Wymaga Javy 21 (`JAVA_HOME`). W folderze `minecraft`:

```powershell
.\gradlew.bat build
```

Gotowy plik: `build/libs/mucha-neoforge-1.21.1-0.7.1.jar`, do folderu `mods`.

## Połączenie z Muchą

Mod domyślnie łączy się z Muchą na tej samej maszynie (`127.0.0.1`) z włączonym mostem (główny `README.md`, „Most do Minecrafta"). Token podaje się serwerowi gry w zmiennej `MUCHA_MINECRAFT_TOKEN` albo w `config/mucha-common.toml`. Gracze go nie potrzebują i nie dostają: pliku z tokenem nie wolno dodawać do paczki.

Od 0.7.1 Mucha może działać na innej maszynie niż gra. Wtedy w `config/mucha-common.toml`:

```toml
[most]
    address = "ADRES_MUCHY"
    port = 8767
    certificate = "ODCISK_CERTYFIKATU"
    token = "TOKEN"
```

Port to `public_port` Muchy, a odcisk wypisuje ona przy starcie. Bez odcisku mod nie połączy się z inną maszyną, a przy niezgodnym nie wyśle tokena. Zamiast pliku można użyć zmiennych `MUCHA_MINECRAFT_ADDRESS`, `MUCHA_MINECRAFT_PORT` i `MUCHA_MINECRAFT_CERTIFICATE`. Nowa wersja jest potrzebna tylko serwerowi, gracze mogą zostać przy 0.7.0.

Bez połączenia mucha siada w najbliższym bezpiecznym miejscu i śpi. Mod sam próbuje połączyć się ponownie, najpóźniej co 30 sekund, a po odrzuconym tokenie co minutę.

## Dwa tryby sterowania

Ustawia się je u bota: `control` w sekcji `[minecraft]`.

- **`"options"` (domyślny):** co 3 sekundy sieć wybiera jedną z możliwości podanych przez kod.
- **`"neurons"`:** nie ma listy możliwości. 5 razy na sekundę gra pobudza prawdziwe neurony zmysłów muszki owocowej, a lot wynika z jej prawdziwych neuronów ruchu. Wymaga moda 0.3.0, a do pełnych zmysłów 0.5.0 (czucie obrotu i pora dnia od 0.6.2, słodkie ze świata od 0.7.0); ze starszym niż 0.3.0 bot sam wraca do wyboru z listy.

| Co się dzieje w grze | Neurony zmysłów | Neurony ruchu | Skutek |
|---|---|---|---|
| cały obraz: jasność i ruch w 216 kierunkach | fotoreceptory R1-6, R7, R8 oraz T4, T5 (razem ok. 21 tys.) | DNp15 | trzyma kurs, gdy świat się obraca |
| widzi gracza | LC9, LC10a; małego i dalekiego LC11, LC18, LC21 | DNp09, DNa02 | skręca i leci w jego stronę |
| coś szybko się zbliża albo ją uderza | LC4, LPLC2 | DNp01, DNp02, DNp04, DNp11 | ucieka w przeciwną stronę |
| zbliża się ściana albo ziemia | LPLC4 | DNp07, DNp10 | ląduje |
| czuje cukier albo gorycz | LB3, LB2d, LB1 | MN9 i 7 innych typów | wysuwa ssawkę i je, albo nie |
| jest głodna albo najedzona | ISN (mało cukru we krwi), DILP i DH44 (dużo) | te same: różnica ISN i DILP to apetyt | szuka słodkiego i je, albo nie |
| jest głodna | 43 neurony oktopaminowe (`OA-*`) | te same: ich aktywność zwiększa czułość DNp09 i DNg02 | mniej siedzi, szybciej lata |
| ktoś jest blisko | węch: każdy ma własną, stałą woń z 6 rodzajów receptorów ORN | - | sieć ma po czym poznać osobę |
| kroki, wiadomość na czacie, pęd powietrza | JO | - | wpływa tylko przez sieć |
| światło, zimno, upał, deszcz, susza | oczka, TRN, HRN | - | wpływa tylko przez sieć |
| leci, obraca się albo siedzi | przezmianki, skrzydła, nogi (SA) | - | wpływa tylko przez sieć |
| ma jedzenie na ssawce albo w gardle | TPMN, PhG | - | czucie ust i nóg ułatwia jedzenie |
| gracz oddycha tuż obok, pora dnia | ORN_V; s-LNv, DN1p, LNd | - | wpływa tylko przez sieć |
| nic szczególnego | - | DNg02 | siła lotu, czyli wysokość |

W tym trybie Mucha płoszy się, gdy ktoś do niej biegnie. Skradaj się albo stój, wtedy podleci sama. Osoba, którą lubi, płoszy ją mniej, a nielubiana bardziej. Gorzkie rzeczy (oko pająka, zgniłe mięso, trujący ziemniak) też można jej podać.

W zwykłej scenie reaguje ok. 28% ze 139 tys. neuronów; przed dodaniem obrazu i pozostałych zmysłów było to 0,8%.

**Nieśmiertelność od 0.6.1.** Mucha ma stale pełne zdrowie. Gra nadal rozpoznaje trafienie i stosuje zwykłą przerwę między ciosami. Nawet przy bardzo silnym trafieniu Mucha zachowuje ciało, przekazuje sygnał do mózgu i może zareagować. Cios odrzucony przez grę nie daje kolejnego sygnału. Po wypadnięciu poza świat Mucha wraca nad ostatnie dostępne miejsce odpoczynku lub nad mapę w tej samej kolumnie. Komenda `/mucha przywolaj` nadal celowo wymienia ciało. Zapisane odrodzenie ze starszej wersji zostanie dokończone.

**Trafienia.** W trybie `neurons` pole `vision.hurt` podaje kierunek uderzenia w stopniach. Gdy przed kolejnym obliczeniem ruchu przyjdzie kilka klatek, bot bierze najnowszy obraz i raz przekazuje kierunek ostatniego trafienia. Po 2 sekundach sygnał wygasa. Kod zamienia trafienie na bodźce dotyku i zbliżania się obiektu. O ucieczce decyduje aktywność sieci odczytana według dotychczasowego progu. Test odbioru klatek można uruchomić przez `python tests/minecraft_vision_buffer_test.py`.

**Głód.** Kod podaje tylko poziom cukru we krwi: spada z czasem, w locie dwa razy szybciej (pełny brzuch starcza na 4 minuty lotu), a posiłek podnosi go o połowę. O tym, czy słodkie ją ciągnie i smakuje, decyduje aktywność neuronów głodu i sytości. Konektom nie zawiera hormonów, więc ich działanie to uproszczenie modelu. Co jest z danych, a co z modelu: [WYNIKI.md](../symulacja/minecraft/WYNIKI.md).

**Słodkie ze świata od 0.7.0.** Głodna Mucha zauważa do 8 kratek słodkie rzeczy na ziemi, dojrzałe krzaki jagód, świecące jagody, ciasto i ule z miodem, o ile nic ich nie zasłania. Leci do nich, gdy sieć skręci w ich stronę, i je, gdy wysunie ssawkę. Zjada jedną sztukę, jagody z krzaka, kawałek ciasta albo jeden poziom miodu. Złote jabłka zostawia. Krzak jej nie rani. Gdy reguła `mobGriefing` jest wyłączona, nie rusza bloków.

**Co dalej robi kod:** mierzy odległości i kąty, sam wskazuje sieci obiekty i to, co szybko nadlatuje (z samego obrazu ta sieć ich nie rozpoznaje), ustala progi, omija ściany, szuka miejsca do siadania, trzyma wysokość i zawraca ją, gdy odleci za daleko od graczy. Pamięć osoby zmienia czułość oczu, a głód czułość na cukier. Mowa i rozpoznawanie osób są umowne, bo mucha nie ma do tego neuronów.

Lot liczy się na tych samych połączeniach i z tym samym wyuczeniem co mózg na Discordzie, ale jako osobna, szybsza aktywność. Inaczej Mucha na Discordzie szybciej by zapominała. Porównanie z siecią przetasowaną: [WYNIKI.md](../symulacja/minecraft/WYNIKI.md).

## Panel Muchy

Operator (poziom 2) otwiera panel przez `/mucha panel`. Spacja przełącza jasność i ruch, Esc zamyka ekran. Gra toczy się dalej. Dla nieśmiertelnej Muchy użyj moda 0.6.1 na serwerze i u graczy. Pełne dane dostarcza bot z tej samej wersji kodu z `control = "neurons"`.

- **Oczy** pokazują tę samą panoramę 24 × 9 pól, którą dostaje bot. Przód jest w środku, tył przy krawędziach. Pod obrazem widać kierunek i odległość do najbliższego widocznego gracza, słodyczy w dłoni i potwora. Dla ognia znamy tylko odległość.
- **Ciało** podaje zdrowie, bieżącą czynność i czas od ostatniego trafienia. **Sygnał bólu** świeci przez sekundę po tym, jak bot przetworzy klatkę z trafieniem. To informacja o bodźcu w symulacji. Reakcję ruchową widać osobno.
- **Apetyt** pochodzi z bieżącego odczytu sieci. Etykieta „Głodna” pojawia się od 65%, „Syta” do 30%. To wyłącznie progi wyświetlania. Pasek cukru pokazuje aktualny zapas energii.
- **Aktywność sieci** to średnia wartość bezwzględna stanów neuronów w procentach skali. Wykres pokazuje ostatnie 67 próbek silniejszego z dwóch sygnałów ucieczki względem progu `ESCAPE_Z`. Wskazanie kończy się na 100%.

Serwer wysyła dane co 4 ticki tylko obserwującym operatorom, bez nicków i identyfikatorów graczy. Po 2 sekundach bez świeżych danych wygasają odpowiednie odczyty. Kreska oznacza brak danych.

## Głos w grze

Gdy na serwerze jest [Simple Voice Chat](https://modrinth.com/plugin/simple-voice-chat) 2.6 lub nowszy, Mucha mówi na głos to, co ma w dymku. Używa tego samego głosu co na Discordzie. Słychać ją z miejsca, w którym jest, do 32 bloków. Bez Simple Voice Chat zostaje sam dymek.

- Głośność ma własny suwak „Mucha” w ustawieniach voice chatu, a dla wszystkich ustawia ją `tts_volume` u bota.
- Bot syntetyzuje głos tylko wtedy, gdy ktoś z włączonym voice chatem jest w zasięgu.
- Tego, co Mucha mówi na kanale głosowym Discorda, w grze nie słychać, jest tylko w dymku. Inaczej gracz siedzący na obu słyszałby ją podwójnie.
- Nie słucha rozmów graczy na voice chacie.

## Jak ją oswoić

| W grze | Skutek |
|---|---|
| prawy przycisk z cukrem, miodem albo owocem w ręku | podajesz jej jedzenie; czy zje, wybiera sieć. Posiłek wpływa na sytość i jest nagrodą |
| prawy przycisk pustą ręką | głaskanie, mniejsza nagroda. Liczy się najwyżej raz na 45 sekund |
| uderzenie | kara i strach przed Tobą. Liczy się najwyżej raz na 20 sekund, a kolejne bolą bardziej |
| silny cios | zwykły sygnał trafienia, pełne HP, bez odrodzenia i kary za zabicie |

Serduszka oznaczają, że się czegoś nauczyła, złe chmurki, że zapamięta krzywdę, a dym, że odmówiła jedzenia.

## Łączenie konta z Discordem

1. W grze wpisz `/mucha polacz`. Dostaniesz kod, który widzisz tylko Ty. Działa 10 minut.
2. Na Discordzie, na serwerze z Muchą, wpisz `!mucha mc KOD`.

Od tej chwili jesteś dla niej jedną osobą w obu miejscach, a to, czego nauczyła się o Tobie w grze, przechodzi na Discorda. Rozłączenie: `!mucha mc rozlacz`. Bez łączenia jest wobec Twojej postaci tak samo nieufna albo ufna, jak na to zapracujesz w grze.

## Komendy

`/mucha polacz` jest dla każdego, reszta dla administratora.

| Komenda | Działanie |
|---|---|
| `/mucha przywolaj` | stawia Muchę przy Tobie; poprzednie ciało znika |
| `/mucha panel` | otwiera podgląd oczu, czynności i stanu sieci |
| `/mucha status` | czy mózg jest połączony i gdzie jest ciało |
| `/mucha recznie tak` / `nie` | próby bez mózgu: komendy niżej działają, a polecenia Muchy są pomijane |
| `/mucha lec X Y Z`, `siadz`, `zostan` | ręczne polecenia, najdalej 48 bloków |

Mucha jest na świecie tylko jedna.

## Kto decyduje

Decyduje connectome. Ciało nie ma własnych zachowań, losowego latania ani reakcji na graczy. Bez polecenia zostaje tam, gdzie jest.

| Decyzja | Kto |
|---|---|
| lecieć do gracza, zwiedzać, usiąść, zostać, uciekać | sieć: każdy gracz i każde miejsce to osobna opcja |
| dokąd uciekać | sieć, w drugim głosowaniu |
| lecieć dalej czy zmienić zdanie w locie | sieć |
| zjeść czy odmówić | sieć |
| czy się odezwać i co powiedzieć | sieć, tak samo jak na Discordzie |
| jak silny jest bodziec (bliżej, jedzenie, głód, noc, strach, sympatia) | kod: `mucha/minecraft_mind.py` |
| droga do celu, omijanie ścian, miejsce lądowania | ciało |
| co ile decyduje (3 s i po uderzeniu), najdalej 40 bloków od graczy | kod |

Kierunki zwiedzania są względem ciała (w przód, w lewo), a nie stron świata. Sieć ma wrodzone skłonności do niektórych opcji i przy stronach świata Mucha uciekałaby zawsze w ten sam róg mapy.

## Wiadomości przez most (JSON)

| Od moda | Pola |
|---|---|
| `senses` | `busy`, `night`, `rain`, `hurt`, `voice` (czy ktoś usłyszy jej głos), `players` (`id`, `name`, `distance`, `food`), `threats` (`kind`: `monster`, `fire`, `attacker`; `distance`, `x`, `y`, `z`), `places` (`key`, `x`, `y`, `z`) |
| `chat` | `id`, `name`, `text` |
| `vision` | co 0,2 s po prośbie `look`: `objects` (`kind`, `id`, `azimuth`, `distance`, `closing`, `size`, `rise`, `food`; `kind` `food` to słodkie ze świata), `surface`, `air`, `light`, `rain`, `fire`, `hurt`, `speed`, `warmth`, `dry`, `image` (base64, 3 × 216 bajtów: jasność, ruch w prawo, ruch w górę) |
| `touch` | `kind`: `offer`, `fed`, `pet`, `hit` (`kill` tylko w starszych wersjach), `id`, `name` (bez nich: krzywda bez winnego albo jedzenie znalezione w świecie) |
| `link` | `id`, `name` |

| Od Muchy | Działanie |
|---|---|
| `fly_to` z `x`, `y`, `z` | leci do punktu, najdalej 48 bloków |
| `approach` z `player` | leci do gracza |
| `land`, `stay` | siada, zostaje |
| `eat` z `player` | zjada jedną sztukę z ręki gracza; bez `player` słodkie ze świata, najdalej 2,5 kratki od niej |
| `emote` z `mood` | `happy`, `angry` albo `refuse` |
| `look` z `seconds` | mod ma przez tyle sekund przysyłać `vision` |
| `steer` z `turn`, `speed`, `lift`, `escape`, `land`, `takeoff`, `aim` i `rise` (jak mocno i o ile w górę lecieć do ściganego celu) oraz `appetite`, `sugar`, `activity`, `alarm`, `hit_signal` | sterowanie ważne przez sekundę i dane do panelu |
| `link_code` z `player`, `code`; `linked` z `player`, `name` | wiadomość tylko dla tego gracza |
| `say` z `text` | czat i dymek nad głową; bot go teraz nie używa |
| `bubble` z `text` | sam dymek: odpowiedzi w grze i to, co Mucha mówi na kanale głosowym Discorda |
| `voice` z `id`, `part`, `last`, `audio` | kawałek nagrania (base64, PCM 48 kHz mono 16 bitów); po ostatnim Mucha zaczyna mówić |

Nieznane i niepoprawne są pomijane.

## Prywatność

Mucha uczy się słów z publicznego czatu i może ich użyć na Discordzie. Każdy gracz dostaje o tym wiadomość przy pierwszym wejściu. Szeptów (`/msg`) i komend mod nie wysyła. Pamięta też, z nickiem, kto ją karmił, głaskał i bił, tak samo jak osoby z Discorda. Dziennik decyzji nie zawiera nicków, UUID ani treści. Czatu z gry nie przepisuje na Discorda ani odwrotnie.

## Testy

```powershell
.venv\Scripts\python.exe minecraft\test_moda.py
```

Uruchamia serwer testowy z 30 testami w grze i łączy go z całą Muchą przez szyfrowany port, bez Discorda i z pustą pamięcią. Z dopiskiem `neurony` na końcu łączy się portem lokalnym i sprawdza tryb neuronów: czy podlatuje, ucieka, je z ręki i sama znajduje cukier na ziemi. Bez Pythona można puścić same testy w grze: `gradlew runGameTestServer`.

`gradlew runGlos` otwiera grę z Simple Voice Chat i sprawdza, czy gracz naprawdę słyszy Muchę. W dzienniku ma być `GŁOS OK`.

`gradlew runZdjecia` otwiera grę na pół minuty i zapisuje zdjęcia muchy i jej panelu w `run/zdjecia/screenshots`. Tekstury i pokój testowy tworzą skrypty z `narzedzia/`.
