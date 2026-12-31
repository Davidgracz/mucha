# Plan: Mucha w Minecrafcie

Stan na 28.12.2026: plan przyjęty, wszystkie etapy (1–5) gotowe. Branch `minecraft-mod`.

## Cel

Mucha dostaje ciało w Minecrafcie: małą latającą muchę na serwerze 1.21.1 z NeoForge. To **ta sama Mucha co na Discordzie**: jeden mózg, jeden język i jedna pamięć ludzi. Co ją spotka w grze, wpływa na nią na Discordzie i odwrotnie.

## Jak to działa

```text
Discord ──► Mucha (Python, mózg) ◄── WebSocket 127.0.0.1 ──► mod na serwerze Minecraft ──► gracze
```

- **Mucha i serwer stały na tym samym VPS** i łączyły się lokalnie na osobnym porcie (domyślnie 8766), zamkniętym dla internetu, z tokenem z `.env`. Od moda 0.7.1 gra może stać na innej maszynie: drugi port, TLS 1.3 i odcisk certyfikatu sprawdzany przez mod.
- **Mod wysyła, co Mucha czuje, a mózg odsyła, co ma zrobić.** Mod nie podejmuje za nią decyzji.
- **Serwer nigdy nie czeka na mózg.** Gdy Mucha jest wyłączona, mucha w grze siada i zasypia, a serwer działa normalnie. Mod sam ponawia połączenie.
- **Gracze też muszą mieć moda**, bo mucha ma własny model (dźwięków jeszcze nie ma).

## Co Mucha robi w grze

| Decyzja | Jak zapada w connectome |
|---|---|
| Do kogo lub dokąd lecieć, siąść, zostać, uciec | `choose_option`: każdy gracz i miejsce w pobliżu to osobna opcja |
| Dokąd uciekać i czy zmienić zdanie w locie | też `choose_option` |
| Czy się odezwać | `speak` musi przekroczyć próg i wygrać ze `stay`, jak na Discordzie |
| Co powiedzieć | ten sam generator języka i `choose_token` |

Poza siecią zostają: szukanie drogi i omijanie ścian (to „ciało"), przerwy między decyzjami, limit odległości oraz ustawienia serwera. Nie dodajemy losowań ani reguł, które wybierają za nią.

**Bodźce:** gracze w pobliżu i ich odległość, czat, uderzenie, jedzenie, pora dnia, deszcz, ogień i potwory.

**Nagrody i kary:** karmienie cukrem lub owocami i głaskanie to nagroda, a uderzenie to kara. Zapisują się w pamięci konkretnej osoby.

**Nieśmiertelność.** Od 0.6.1 obrażenia dają sygnał trafienia przy pełnym zdrowiu. O ucieczce nadal decyduje sieć.

## Połączenie z Discordem

- **Łączenie kont:** gracz wpisuje w grze `/mucha polacz`, dostaje kod i podaje go na Discordzie (`!mucha mc KOD`). Od tej chwili Mucha zna go w obu miejscach jako jedną osobę. Bez łączenia jest dla niej kimś nowym.
- **Mowa na VC:** gdy Mucha mówi na kanale głosowym, tekst pojawia się w dymku nad nią w grze.
- **Głos w grze:** to, co Mucha mówi w grze, słychać przez Simple Voice Chat z miejsca, w którym jest.
- **Czat nie jest przepisywany** między grą a Discordem. Mucha uczy się z obu, ale odpowiada tam, gdzie ktoś mówił.

## Etapy

Każdy kończy się czymś, co da się sprawdzić.

1. ✅ **Most w Pythonie.** `mucha/minecraft_bridge.py` i sekcja `[minecraft]` w konfiguracji, domyślnie wyłączona. Gotowe, gdy test z udawanym serwerem przechodzi: zły token jest odrzucany, zerwane połączenie nie psuje Discorda, a przy wyłączonej opcji Mucha działa jak dotąd.
2. ✅ **Mucha w grze.** Projekt moda w `minecraft/`, model, latanie, siadanie, sen bez połączenia. Gotowe, gdy lata na lokalnym serwerze testowym i przechodzą testy GameTest.
3. ✅ **Zmysły i decyzje.** Bodźce z gry, wybór celu, czat w obie strony, wpisy w dzienniku decyzji. Gotowe, gdy test potwierdzi, że martwa sieć nie wybiera niczego.
4. ✅ **Uczenie.** Karmienie, głaskanie, uderzenia, łączenie kont i odradzanie po śmierci. Gotowe, gdy nagroda z gry zmienia sympatię tej samej osoby na Discordzie.
5. ✅ **VPS.** Paczka moda, usługi systemd, zapis mózgu przy zatrzymaniu usługi, pomiar obciążenia. Gotowe, gdy oba programy działają razem, a serwer trzyma 20 TPS. Wynik jest w „Pomiar na VPS”.

6. ✅ **Prawdziwe neurony.** Tryb `control = "neurons"`: zmysły i ruch na neuronach o znanej roli zamiast wyboru z listy. Kod, testy i porównanie z siecią przetasowaną są na gałęzi `minecraft-neurony`. Na VPS jedno spojrzenie liczy się 69 ms, czyli 34% jednego rdzenia przy 5 spojrzeniach na sekundę. Wdrożone na VPS i sprawdzone w grze 29.12.2026.
7. ✅ **Pełne zmysły.** Obraz świata na fotoreceptorach, węch, słuch, wiatr, pogoda i odczyt z większej liczby neuronów ruchu (mod 0.5.0). W zwykłej scenie reaguje 22% mózgu zamiast 0,8%. Porównanie z siecią przetasowaną jest w `symulacja/minecraft/WYNIKI.md`. Wdrożone na VPS i sprawdzone w grze 29.12.2026.
8. **Głód z neuronów.** O szukaniu słodkiego i jedzeniu decydują neurony głodu (ISN) i sytości (DILP), a nie licznik czasu. Zmiana jest tylko w bocie, mod zostaje 0.5.0. Kod, testy i próby z przecinaniem połączeń są gotowe. Wdrożone na VPS 29.12.2026. W grze głodna zjadła cukier: DILP wzrosły z -0,57 do -0,07, a apetyt spadł z 1,00 do 0,87 i po 35 s wrócił do 0,96. Zostało sprawdzić w grze pełne nasycenie (dwa posiłki pod rząd). Częste ucieczki (9 w 52 s przy karmieniu) zostają celowo: wynikają z połączeń LC4 i LPLC2 z neuronami ucieczki, a nie z reguły w kodzie.
9. **Trafienia w trybie neuronów.** Gdy kilka klatek dotrze przed jednym odczytem, bot zapamiętuje ostatnie trafienie i przekazuje je do sieci raz. Zmiana dotyczy tylko Pythona. Mod 0.5.0 i progi ruchu zostają bez zmian. Testy odbioru i [porównanie sieci](../symulacja/minecraft/WYNIKI.md) wykonano lokalnie. Kod działa na VPS od 29.12.2026, a cios na serwerze doszedł do neuronów ucieczki po właściwej stronie (z -0,83 do 2,66), ale nie przekroczył progu 5. Po każdym ciosie bot zapisuje w dzienniku decyzji wpis `hit`: kąt, neurony ucieczki przed ciosem i przez 10 spojrzeń po nim, próg, czy uciekła i co było obok. Wpis nie wpływa na decyzje (120 z 120 poleceń identycznych z nim i bez niego).
10. **Panel Muchy (mod 0.6.0).** Operator otwiera `/mucha panel` i obserwuje oczy, czynność, zdrowie, apetyt, cukier, trafienia, sygnał bólu, aktywność sieci i próg ucieczki. Spacja przełącza jasność i ruch. [Testy lokalne](../symulacja/minecraft/WYNIKI.md) przeszły, także w uruchomionej grze. Bez moda 0.6.0 lub nowszego gracz może nie wejść na serwer, bo panel dodaje własne pakiety.
11. **Nieśmiertelność (mod 0.6.1).** Mucha zachowuje ciało i pełne HP również po silnym ciosie. Sygnał w panelu i reakcja sieci korzystają z dotychczasowej drogi. Stare zapisy z oczekującym odrodzeniem są obsługiwane. [Próby lokalne](../symulacja/minecraft/WYNIKI.md) obejmują porównanie sieci. Pełny GameTest (26 testów) przeszedł, w tym obrażenia od gracza, ognia i pustki. Na VPS od 29.12.2026.
12. **Więcej neuronów (mod 0.6.2).** Czucie własnego ciała, ust i gardła, pozostałe termometry, dwutlenek węgla, zegar dobowy i słabsze sprzężenie sieci ruchu. W zwykłej scenie reaguje 28% mózgu zamiast 22%. [Pomiary](../symulacja/minecraft/WYNIKI.md) są lokalne, 8 testów Pythona i 26 testów gry w obu trybach przeszło. Obrót i porę dnia przysyła mod 0.6.2; ze starszym działa reszta. Mod 0.6.3 rysuje litery dymka przed tłem, bo shadery je zasłaniały. Na VPS od 29.12.2026 (mod 0.6.3). Minuta z jednym graczem: 20 TPS, 16-17 ms na tick, bot 67% rdzenia, gra 63%. W 114 s było 5 ucieczek. Zjadła jeden posiłek (apetyt z 1,00 do 0,50). Po ciosie z prawej (71°) uciekła w lewo w pierwszym zapisanym spojrzeniu (prawe neurony ucieczki 7,5 przy progu 5), po ciosie prawie z przodu (8°, 4,5) nie. To pojedyncze ciosy, a zasięg 28% zmierzono tylko lokalnie.
13. **Słodkie ze świata i ruchliwość z głodu (mod 0.7.0).** Głodna Mucha widzi i czuje cukier, owoce i inne słodkości na ziemi, krzaki jagód, ciasto i ule z miodem, podlatuje do nich i je. Najedzonej są obojętne. Głód przez neurony oktopaminowe sprawia też, że mniej siedzi i szybciej lata. [Pomiary](../symulacja/minecraft/WYNIKI.md) są lokalne. Na VPS od 29.12.2026. Siedem minut z jednym graczem: 20 TPS, 16 ms na tick, bot średnio 67% rdzenia, gra 46%. Zjadła trzy razy: raz z ręki i dwa razy sama ze świata, za każdym razem przy apetycie 1,00. Siedziała 6% czasu, było 13 ucieczek. Różnicy w ruchliwości nie było widać (głodna siedziała 5% czasu, najedzona 6%, ale najedzona była tylko 56 s i obok był gracz). Po dłuższym pomiarze spoczynku (`fccb186`, na VPS od 29.12.2026 18:33 UTC) sprawdzone z jednym graczem przez niecałe 5 minut: 7 ciosów i po każdym uciekała, ale w 5 przypadkach uciekała już przed ciosem, więc czysto pokazują to 2 ciosy. Po 5 ciosach z boku mocniej odezwały się neurony ucieczki po stronie ciosu i skręciła w przeciwną. Poza ciosami (bez 5 s po każdym) uciekała 15% czasu, w sesji przed poprawką 8%. To jedna krótka próba, a gracz mógł zachowywać się inaczej, więc sama różnica niczego nie przesądza. Ruchliwość z głodu: na żywo głodna i bez silnych bodźców (22:11-22:13 UTC) siedziała ok. 36% czasu, ale nie ma z czym tego porównać, bo dziennik nie zapisywał, czy ktoś jest obok. Od tej zmiany zapisuje odległość najbliższego widocznego gracza (`player`), a siła pobudzenia `WAKE` to 1,9 zamiast 1,5. Na VPS od 29.12.2026 22:38 UTC, na żywo jeszcze nie zmierzone.

Pierwsza wersja do zabawy jest po etapie 3.

## Pomiar na VPS

28.12.2026, serwer z paczką modów (m.in. Create), jeden gracz, Mucha w grze i jednocześnie na Discordzie. VPS: 6 rdzeni, 12 GB pamięci.

| Co | Wynik |
|---|---|
| Płynność gry | 20 TPS, 18–21 ms na tick (granica to 50 ms) |
| Procesor, minuta gry | gra średnio 67% jednego rdzenia (najwięcej 106%), bot 38% (najwięcej 69%) |
| Wolna pamięć | 7,6 GB |
| Odstęp decyzji ruchu | mediana 3,02 s, czyli bot nadąża |

29.12.2026, tryb neuronów i głos przez Simple Voice Chat, jeden gracz:

| Co | Wynik |
|---|---|
| Płynność gry | 20 TPS, 18–20 ms na tick |
| Procesor, minuta gry | gra średnio 75% jednego rdzenia (najwięcej 110%), bot 74% (najwięcej 129%) |
| Wolna pamięć | 7,8 GB |
| Co robiła przez 157 s | leci 48%, siedzi 32%, ląduje 16%, startuje 2%, ucieka 1% (5 ucieczek) |

Bot potrzebuje więc około dwa razy więcej procesora niż przy wyborze z listy.

29.12.2026, pełne zmysły (mod 0.5.0), jeden gracz:

| Co | Wynik |
|---|---|
| Płynność gry | 20 TPS, 17–18 ms na tick |
| Procesor, minuta gry | gra średnio 70% jednego rdzenia (najwięcej 118%), bot 73% (najwięcej 174%) |
| Wolna pamięć | 7,8 GB |
| Jedno spojrzenie | 42 ms, bez obrazu 38 ms |
| Co robiła przez 183 s | leci 60%, siedzi 25%, ląduje 14%, ucieka 1% (2 ucieczki) |

To krótkie próby z jedną osobą. Przy kilku graczach trzeba zmierzyć jeszcze raz.

## Na co uważać

- **Tylko jedna Mucha naraz.** Przed startem na VPS trzeba wyłączyć tę na komputerze, bo używają tego samego konta bota i osobnych kopii pamięci. Przenosimy najnowszy `state/`, po zrobieniu kopii `tools/snapshot_state.py`.
- **Obciążenie VPS.** Na Twoim komputerze jeden wybór na procesorze zajmuje ok. 21 ms. VPS może być wolniejszy, a serwer Minecraft też potrzebuje procesora i pamięci. Jest jedna decyzja co 3 sekundy, a wynik pomiaru jest wyżej.
- **Zapis przy zatrzymaniu.** `bot.py` nie obsługuje SIGTERM, więc usługa zatrzymuje go przez SIGINT (`deploy/mucha.service`). Sprawdzone: mózg zapisuje się tuż przed zamknięciem.
- **Badania.** Gotowe wyniki dotyczą mózgu niewyuczonego, więc mod ich nie zmienia. Zmiana kodu Muchy unieważnia jednak przygotowany folder `na-zywo`: na tym branchu program odmówi startu. Eksperyment uruchamiamy z `mucha-tpp`, gdzie jest zapisany kod sprzed moda (commit `c9e8e36`).
- **Prywatność.** Mucha uczy się z czatu w grze, więc przy pierwszym wejściu gracz dostaje o tym informację. Dziennik decyzji nadal nie zapisuje treści ani nicków, a identyfikatory graczy zamienia na pseudonimy.

## Wersje

Minecraft 1.21.1, NeoForge 21.1.268, ModDevGradle 2.0.152, Gradle 9.2.1, Java 21 (jest już na komputerze). Mod nie potrzebuje dodatkowych bibliotek: Java 21 ma wbudowanego klienta WebSocket, a Mucha używa już `aiohttp`.
