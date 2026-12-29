# Tryb neuronów: prawdziwy connectome kontra przetasowany

## Pomiar spokoju zaczynał się za wcześnie, 29.12.2026

Przy starcie bot mierzy, jak zwykle falują neurony ruchu, a progi (np. ucieczka od 5) liczy w tych falowaniach. Płochliwość idzie za tym pomiarem, a nie za szumem w sieci: cios pod kątem 149° z pomiarem z ziarna 67 dał 2 ucieczki na 64, a z pomiarami z ziaren 11, 12 i 69 182 na 192, bez względu na to, która sieć dostała cios. Średni poziom sam się poprawia w pół minuty, ale zmierzona wielkość falowania zostaje na stałe.

Pomiar ruszał po 80 krokach, gdy sieć po starcie jeszcze się uspokajała. Bot zawsze startuje z ziarnem 67, a przy nim falowanie neuronów ucieczki wychodziło o 35% za duże (na wyuczonym mózgu tak samo). Restart niczego więc nie losował: Mucha na serwerze była za każdym razem tak samo za mało wrażliwa. Teraz rozruch trwa 400 kroków, a pomiar 600. Błąd dla neuronów ucieczki spadł do najwyżej 8% na 8 ziarnach.

| Ziarno 67, obok stoi gracz, 5 przebiegów | Przedtem | Teraz |
|---|---|---|
| ucieka przez | 21% czasu | 26% |
| ucieka po ciosie (90°, 149° i 8° razem) | 0 ze 120 | 19 ze 120 |
| głodna zjada sam cukier (10 ziaren) | 67 z 80 | 63 z 80 |

Przy samym ziarnie 67 cukier wypadł gorzej (4 zamiast 7 z 8), a z graczem obok zjadła 8 z 8. Start bota trwa dłużej, bo pomiar ma 1000 kroków zamiast 380. Pomiary niżej na tej stronie robiono jeszcze ze starym rozruchem.

## Słodkie ze świata i ruchliwość z głodu, 29.12.2026

### Szukanie słodkiego

Skrypt: `zapach.py szukanie`. Cukier albo krzak jagód leży do 6 kratek od niej, próba trwa 40 s. Ziarna 11-13 nie były używane przy dobieraniu, każda komórka to 8 prób na ziarno.

| Warunek | Zjadła |
|---|---|
| głodna, sam cukier | 22 z 24 |
| głodna, cukier, obok stoi gracz | 24 z 24 |
| w połowie głodna, cukier | 8 z 8 |
| głodna, krzak jagód, obok stoi gracz | 8 z 8 |
| głodna, cukier widoczny, ale bez zapachu | 6 z 8 |
| głodna, cukier niewidoczny i bez zapachu | 0 z 8, ani razu nie dotknęła |
| **najedzona**, cukier, bez gracza i z graczem | **0 z 32**, ani razu nie dotknęła |
| głodna, ale ciało trzyma stałą wysokość | 1 z 8 |
| sieć przetasowana, z graczem i bez | 0 z 16, dotknęła 5 razy |

Kierunek dają oczy, nie nos. Różnica zapachu między lewą a prawą stroną nie skręca tej sieci, zapach tylko przyspiesza lot.

### Ruchliwość z głodu

U głodnej muchy hormon głodu pobudza neurony oktopaminowe, a insulina je hamuje. Bez nich głód nie wzmaga ruchu ([Yang i in. 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4413307), [Yu i in. 2016](https://elifesciences.org/articles/15693)). W danych są 43 takie neurony (`OA-*`).

**Same połączenia nie wystarczają.** Pobudzenie `OA-*` bez niczego więcej wyglądało dobrze na ziarnach 11-14 (głodna siedziała 5% zamiast 19% czasu), ale na ziarnach 21-24 efekt zniknął (57% i 47%). Prawie nie łączą się one wprost z neuronami ruchu (9 połączeń). Oktopamina zmienia czułość innych neuronów, a tego mapa połączeń nie opisuje. Dlatego ze zmierzonej aktywności `OA-*` liczone jest pobudzenie. Dodaje się ono do odczytu neuronów startu i siły lotu, najwyżej 1,9 odchylenia (`WAKE`; wyniki w tabeli niżej są jeszcze z 1,5). Sam głód nie każe wstać: próg startu to 2.

Skrypt: `ruchliwosc.py`, 90 s swobodnego lotu bez niczego słodkiego. Siłę 1,5 wybrano na ziarnach 31-34, ziarna 51-53 są nowe.

| Warunek | Siedzi, ziarna 31-34 | Siedzi, 51-53 | Droga na minutę, 31-34 | Droga, 51-53 |
|---|---|---|---|---|
| najedzona | 27% | 40% | 107 m | 91 m |
| w połowie głodna | - | 32% | - | 116 m |
| **głodna** | **5%** | **4%** | **163 m** | **169 m** |
| głodna, oktopamina nie działa | 20% | 18% | 123 m | 128 m |
| najedzona, `OA-*` pobudzone sztucznie | 0% | 3% | 182 m | 173 m |

- Obok stojącego gracza Mucha i tak prawie nie siada, więc różnica jest mała: 298 zamiast 270 m na minutę (ziarna 41-43). Płoszy się podobnie: 32% czasu głodna, 31% najedzona.
- Do słodkiego trafia dalej: z tą zmianą zjadła 37 z 40 porcji (ziarna 41-45).
- **Siła 1,9 zamiast 1,5.** Po dłuższym pomiarze spoczynku efekt osłabł. Ziarna 67 i 71-73: głodna siedzi 14%, najedzona 27%, głodna bez oktopaminy 22%, najedzona z pobudzonymi `OA-*` 9%. Pojedyncze przebiegi mocno się różnią, więc bot (ziarno 67) był mierzony w powtórkach z innym szumem (`67:1` i dalej).

| Siła, ziarno 67 | Powtórek | Głodna siedzi | Droga na minutę |
|---|---|---|---|
| 1,5 | 10 | 20% (5-41%) | 136 m |
| **1,9** | 10 | **9%** (1-30%) | **165 m** |
| 2,2 | 4 | 4% (1-8%) | 179 m |

  Najedzona siedzi 44% przy 1,5 (4 powtórki) i 50% przy 1,9 (6 powtórek), w połowie głodna 25%. W każdej z 10 par głodna siedziała przy 1,9 mniej niż przy 1,5. Siły 2,2 nie ma w bocie: wystarczałby wtedy prawie sam szum, a wstać mają kazać neurony. Cukier bez gracza (ziarna 67, 91-93): 25 z 32 zjedzonych, przy 1,5 24 z 32. Z graczem 32 z 32, najedzona 0 z 32, tak samo jak przy 1,5. Przy graczu głodna ucieka 29% czasu zamiast 26%.
- `glod.py` (ziarna 6-8, siła 1,5) daje to samo co przedtem: głodna 36 z 36 razy do cukru i 18 z 18 zjada, najedzona 0 z 18.
- Sieć przetasowana (jedno ziarno) nie siada nigdy, a pobudzenie też przyspiesza jej lot. Ta część działa więc przez dodany hormon, nie dzięki układowi połączeń.
- Długość siedzenia bardzo zależy od ziarna: najedzona siedziała od 8% do 63% czasu.

### Co z konektomu, a co z modelu

| Z danych FlyWire | Uproszczenie modelu |
|---|---|
| neurony wzroku, węchu, smaku, ssawki, głodu i `OA-*` oraz ich połączenia | gra wskazuje sieci, co jest słodkie i gdzie leży |
| skręt w stronę słodkiego i wysunięcie ssawki | przyciąganie rośnie z apetytem; u najedzonej jest zerowe |
| | małe jedzenie widać z daleka jak duże. Bez tego przy graczu zjadła 1 z 16, bo gracz wygrywał |
| | ciało leci też w dół albo w górę do tego, co ściga: sieć steruje tylko skrętem |
| | oktopamina: pobudzenie przez hormon, siła i tempo działania |
| | smak utrzymuje się 6 s, ugryźć można z 2,5 kratki |

**Czego nadal brak:** gdy w zasięgu 8 kratek nie ma nic słodkiego, głodna lata więcej, ale bez kierunku. Nie pamięta, gdzie było jedzenie.

## Więcej neuronów: czucie ciała i siła połączeń, 29.12.2026

**Nowe zmysły.** Wcześniej milczały neurony, którymi mucha czuje własne ciało. Teraz dostają bodźce: przezmianki (398, lot i szybkość obrotu), skrzydła (80, lot), nogi (86, siedzenie), czułki JO-F (205, cios i deszcz) i JO-D (53, wiatr), kołki smakowe (146) i gardło (50, jedzenie), pozostałe termometry i higrometry (42), dwutlenek węgla (67, oddech gracza do 3 kratek) i zegar dobowy (48, pora dnia).

**Siła połączeń.** W części odpowiedzialnej za ruch sygnał przechodzi między neuronami z siłą 0,8 dotychczasowej (`COUPLING`). Przy pełnej sile sieć była zajęta sama sobą i słabiej słuchała zmysłów; przy większej było jeszcze gorzej (12-14% przy sile 2). Mózg na Discordzie zostaje bez zmian.

| Zwykła scena, gracz 4 kratki dalej (`zasieg.py`) | Reaguje | W tym tylko przez połączenia |
|---|---|---|
| przedtem | 30 747 neuronów (22,1%) | 20 908 |
| nowe zmysły, siła 1,0 | 31 925 (22,9%) | 21 589 |
| **nowe zmysły, siła 0,8** | **39 040 (28,0%)** | **27 523** |
| nowe zmysły, siła 0,65 | 45 199 (32,5%) | 32 833 |

Większość wzrostu daje siła połączeń, a nie nowe zmysły. Siłę 0,65 odrzucono, bo Mucha gorzej jadła cukier (7 z 16 prób po 6 s; przy 0,8 24 z 24). Przy 0,5 prawie nie jadła. Siłę wybrano na ziarnach 0-3 i 4-8, a poniższe próby `glod.py` i `cios.py` mają ziarna częściowo wspólne z tym wyborem.

**Czucie ust i nóg pomaga jeść.** Przy sile 0,8 z nimi zjada 24 z 24, a bez nich 12 z 24. Tego kod nie ustala, wynika to z połączeń.

**Lot** (`lot.py`, ziarna 4-6 i jedna sieć przetasowana):

| Zachowanie | Prawdziwy | Przetasowany |
|---|---|---|
| skręca w stronę gracza | 83% | 50% |
| podlatuje bliżej niż 4 kratki | 100% | 8% |
| ucieka przed biegnącym i skradającym się | 100%, zawsze we właściwą stronę | 0% |
| trzyma kurs, średni skręt | 100%, 0,63 | 50%, 0,09 |
| je cukier w 5 s / gorycz | 93% / 0% | 0% / 0% |
| ląduje przy powierzchni | 100% | 50% |

**Głód** (`glod.py`, ziarna 6-8). Ostrzejszy niż przedtem: po jednym posiłku (cukier 50%) nadal częściej leci do cukru, ale je już rzadziej. Środek i szerokość apetytu trzeba było przeliczyć na nową siłę połączeń.

| Cukier we krwi | Do cukru, z 36 | Do drugiego | Zjada, z 18 | Przedtem: do cukru, zjada |
|---|---|---|---|---|
| 0% | 36 | 0 | 18 | 33, 18 |
| 50% | 27 | 9 | 7 | 33, 17 |
| 75% | 18 | 16 | 0 | 31, 11 |
| 100% | 16 | 18 | 0 | 18, 1 |

**Cios** (`cios.py`, pełna scena, ziarna 11-13). Ucieka częściej niż przedtem: 90° 24 z 24 (było 16), 149° 15 z 24 (8), 180° 24 z 24 (24). Różnice między ziarnami zmalały: przy 149° jest 3, 5 i 7 na 8, a było 8, 0 i 0. Teraz cios pobudza też czułki.

**Uproszczenia modelu, nie konektom:** siła bodźców, jednakowe pobudzenie obu przezmianek (dane nie mówią, która komórka czuje który kierunek obrotu), godziny aktywności zegara i sama siła połączeń. Bez bodźca zostają feromony (nie ma innych much), geosmina, sól i 1750 neuronów wstępujących, których roli dane nie podają; te ostatnie pobudza tylko sieć.

## Jeden cios na serwerze i ten sam w symulacji, 29.12.2026

**Na serwerze** gracz uderzył ją spokojnie lecącą, pod kątem 149° (z prawej, z tyłu). Prawe neurony ucieczki wzrosły z -0,83 do 2,66, lewe się prawie nie zmieniły. Próg to 5, więc nie uciekła. To jeden cios.

**W symulacji** (`cios.py`) powtórzono taki cios dla 3 ziaren po 8 razy. Liczba ucieczek z 24, wszystkie we właściwą stronę:

| Kąt ciosu | Sam cios | Z obrazem świata | Pełna scena z graczem |
|---|---|---|---|
| 90° | 16 | 13 | 16 |
| 149° | 11 | 15 | 8 |
| 180° | 23 | 24 | 24 |

W pełnej scenie sieć przetasowana (jedno ziarno) nie uciekła ani razu na 24 próby.

Wynik zależy bardziej od ziarna niż od sceny: w pełnej scenie przy 149° jedno ziarno uciekało 8 razy na 8, a dwa ani razu. Powodem był pomiar zwykłego poziomu neuronów ruchu, opisany na początku tej strony. To cecha modelu, nie konektomu. Cios z tyłu pobudza oba oczy naraz i dlatego płoszy najpewniej.

## Nieśmiertelność i odbiór trafień, 29.12.2026

W wersji 0.6.0 po utracie 4 HP ciało mogło umrzeć, zanim przekazało do sieci kierunek ciosu. W 0.6.1 gra nadal ocenia trafienie przez `super.hurt`, a ciało przy zapisie zdrowia zachowuje maksimum. Kod bota, progi i połączenia sieci pozostały bez zmian.

**Próba logiki w JVM.** W izolowanej próbie metod ciała z zastępczą obsługą obrażeń gry cios za 100 HP w 0.6.0 kończył się śmiercią. W 0.6.1 po 107 przyjętych trafieniach (4 ciosy gracza, 100 obrażeń środowiskowych i 3 upadki w pustkę) ciało miało 4/4 HP i przekazało 107 sygnałów. Dwa odrzucone trafienia nie dodały sygnałów. To osobny test logiki, bez uruchamiania świata.

**Próba sieci.** Dla 139 255 neuronów powtórzono próbę panelu z nowymi ziarnami, przy cukrze 0,47. W każdej serii po 25 klatkach rozgrzewki było 50 odczytów i 5 trafień (−90°, 90°, 0°, 180°, 90°). Po każdym trafieniu przed odczytem dochodziła też zwykła klatka. Pole `touch` na wejściu i `hit_signal` w odpowiedzi były zgodne z obecnością trafienia we wszystkich 200 odczytach.

| Ziarno | Połączenia | Sygnały trafień | Klatki z niezerowym `escape` |
|---|---|---:|---:|
| 2912269 | oryginalne | 5/5 | 19/50 |
| 2912269 | przetasowane | 5/5 | 0/50 |
| 2912270 | oryginalne | 5/5 | 22/50 |
| 2912270 | przetasowane | 5/5 | 0/50 |

Liczba klatek z ucieczką nie określa liczby osobnych reakcji. Próba sieci zaczyna się od wiadomości `vision`, więc nie sprawdza działania samego serwera gry.

Kod moda i 26 testów gry skompilowano na Javie 21 z NeoForge 21.1.268. Przeszły `PanelTest.verify()` oraz próby geometrii, obrazu, ruchu, głodu, wyłączonej sieci i sterowania przez neurony w Pythonie. Pełny GameTest w uruchomionej grze przeszedł tego samego dnia w obu trybach, 26 z 26 testów. Obejmuje ponowne trafienie po przerwie, ogień, powrót z pustki i zachowanie ciała po 230 tickach.

## Panel Muchy, 29.12.2026

Próba lokalna na 139 255 neuronach. Dla każdego z dwóch ziaren i obu układów połączeń po 25 klatkach rozgrzewki wykonano 50 odczytów, przy stałym cukrze 0,47. Co 10 klatek trafienie (kolejno −90°, 90°, 0°, 180°, 90°) poprzedzało zwykłą klatkę w tym samym cyklu odczytu.

| Ziarno | Klatki z komendą ucieczki, oryginał | Po przetasowaniu |
|---|---:|---:|
| 2912267 | 28/50 | 0/50 |
| 2912268 | 9/50 | 0/50 |

Jedna reakcja może trwać kilka klatek. Tabela liczy klatki z niezerowym `escape`. W 200/200 odczytów `hit_signal` odpowiadał obecności trafienia, apetyt i ucieczka zgadzały się z odczytem sterowania po zaokrągleniu, a stan sieci był identyczny przed i po wysłaniu danych.

Kod moda i testów skompilowano na Javie 21 z NeoForge 21.1.268. Bezpośrednio w JVM przeszedł `PanelTest.verify()` (m.in. najbliższe obiekty, pominięcie identyfikatorów, czas sygnału i wygasanie odczytów). Pełny GameTest przeszedł. W `gradlew runZdjecia` panel otworzył się i odświeżał przez prawdziwe pakiety, pokazał obraz z oczu, ruch i trafienie, a bez danych komunikat „Brak łącza”. Wartości neuronów były tam przykładowe, bo próba działa bez bota.

## Odbiór trafień, 29.12.2026

Gdy przed odczytem ruchu przychodziła klatka z `hurt`, a po niej zwykła, bot gubił trafienie. W teście pętli z zastępczym odczytem ruchu sygnał dotarł raz w 0 z 80 prób przed zmianą i w 80 z 80 po zmianie. Test `tests/minecraft_vision_buffer_test.py` sprawdza też kąt 0°, kolejne trafienia, wygaśnięcie sygnału, pauzę i zatrzymanie.

W osobnej próbie na pełnym konektomie (139 255 neuronów, bez zapisanej pamięci) po każdej klatce z trafieniem dochodziła przed odczytem klatka bez trafienia. Obraz był nieruchomy, poziom cukru wynosił 0,5. Dla każdej sieci użyto trzech ziaren (2912261–2912263), po dwie serie. W każdej serii odtwarzano ten sam stan i szum dla każdego kierunku i dla próby bez ciosu. Liczyła się co najmniej jedna komenda ucieczki w ciągu sześciu odczytów ruchu.

| Kierunek | Oryginalne połączenia | Przetasowane połączenia |
|---|---:|---:|
| Z lewej (−90°) | 2/6 | 0/6 |
| Z prawej (+90°) | 5/6 | 0/6 |
| Z przodu (0°) | 0/6 | 0/6 |
| Z tyłu (180°) | 5/6 | 0/6 |
| Bez trafienia | 0/6 | 0/6 |

W tym teście sieć wybrała ucieczkę po 12 z 24 trafień. Na dwóch pierwszych ziarnach wyniki i kierunki były takie same jak przy podaniu trafienia bezpośrednio do modelu. Sposób kodowania bodźca, czas jego ważności i próg ucieczki są założeniami modelu. Próby nie mierzą częstości utraty klatek na serwerze ani odczuwania bólu.

## Głód i sytość, 29.12.2026

Skrypt: `glod.py`. Dwóch graczy stoi po dwóch stronach, jeden trzyma cukier. Progi dobrano na szumach nr 0-2, a wyniki niżej pochodzą z nowych, nr 3-5: 36 lotów i 18 prób jedzenia na warunek.

**Od głodu do sytości:**

| Cukier we krwi | Aktywność ISN | Aktywność DILP | Apetyt | Do cukru / do drugiego / nigdzie | Zjada cukier |
|---|---|---|---|---|---|
| 0% | 0,85 | -0,60 | 0,93 | 33 / 3 / 0 | 18 z 18 |
| 25% | 0,80 | -0,39 | 0,92 | 35 / 1 / 0 | 18 z 18 |
| 50% | 0,72 | 0,06 | 0,88 | 33 / 2 / 1 | 17 z 18 |
| 75% | 0,61 | 0,46 | 0,40 | 31 / 4 / 1 | 11 z 18 |
| 100% | 0,33 | 0,64 | 0,16 | 18 / 9 / 9 | 1 z 18 |

**Co się dzieje po przecięciu drogi:**

| Warunek | Do cukru / do drugiego / nigdzie | Zjada | Wniosek |
|---|---|---|---|
| najedzona, ISN pobudzone sztucznie | 34 / 1 / 1 | 14 z 18 | ISN wystarczą, by zaczęła szukać i jeść |
| głodna, DILP pobudzone sztucznie | 24 / 12 / 0 | 14 z 18 | DILP osłabiają szukanie, jedzenie słabiej |
| głodna bez ISN | 35 / 1 / 0 | 17 z 18 | same ISN nie są niezbędne |
| głodna bez ISN i DILP | 22 / 14 / 0 | 7 z 18 | bez obu grup głód prawie nie działa |
| najedzona bez ISN i DILP | 29 / 6 / 1 | 5 z 18 | je podobnie jak głodna bez obu grup |
| głodna, apetyt zatrzymany na 0,5 | 32 / 3 / 1 | 16 z 18 | tak samo jak najedzona, niżej |
| najedzona, apetyt zatrzymany na 0,5 | 34 / 2 / 0 | 16 z 18 | **przez same połączenia głód nie zmienia zachowania** |
| głodna, LC9, LC10a, LC11, 18, 21 odcięte | 6 / 12 / 18 | 18 z 18 | szuka oczami |
| głodna, neurony smaku odcięte | 35 / 1 / 0 | 0 z 18 | je dzięki smakowi |
| głodna, bez żadnych połączeń | 12 / 13 / 11 | 0 z 18 | bez sieci apetyt niczego nie daje |
| 5 sieci przetasowanych, głodne | 19 / 17 / 24 (z 60) | 0 z 30 | potrzebne są prawdziwe połączenia |

**Swobodny lot przez 15 minut** (`glod.py cykl`): w trzech przebiegach zjadła 5, 3 i 6 razy, w tym 12 z 14 razy przy cukrze we krwi poniżej 50%. Przy cukrze spędza 49-63% czasu, gdy jest głodna, i 33-49%, gdy jest najedzona. Z wyłączonymi ISN i DILP nie zjadła ani razu (jeden przebieg). Zdarzają się długie przerwy, nawet 10 minut, bo głodna często przelatuje obok i nie zdąży wysunąć ssawki.

**Co pochodzi z konektomu, a co z modelu:**

| Z danych FlyWire | Uproszczenie modelu |
|---|---|
| które neurony to ISN, DILP, DH44, LC, smakowe i ruchowe | poziom cukru we krwi: jedna liczba, stałe tempo spadku i wielkość posiłku |
| wszystkie połączenia i ich siła | jeden wzór na aktywność każdego neuronu, bez kształtu i opóźnień |
| droga od wzroku do skrętu i od smaku do ssawki | cukier we krwi jako pobudzenie ISN (mało) oraz DILP i DH44 (dużo) |
| ISN hamują DILP: przy cukrze 50% bez ISN aktywność DILP rośnie (o 0,04-0,37 w 3 próbach), a w 3 sieciach przetasowanych zmienia się o najwyżej 0,03 w obie strony | hormon: apetyt liczony z różnicy ISN - DILP, wygładzony przez 10 s |
| | działanie hormonu: mnoży siłę bodźców słodkiego w oczach, węchu i smaku |
| | progi, od których ruch neuronów staje się ruchem ciała |

U żywej muchy komórki sytości też działają głównie hormonami, a tych konektom nie zawiera, więc tę część trzeba było dodać. Jej siła i tempo są dobrane, a nie zmierzone u muchy.

## Pełne zmysły, 29.12.2026

Oczy dostają teraz obraz świata (`mucha/fly_eyes.py`), a do tego dochodzą węch, dźwięk, wiatr, światło, temperatura i wilgotność. Skrypty: `lot.py`, `zasieg.py`.

**Ile mózgu reaguje na zwykłą scenę** (gracz 4 kratki dalej, Mucha leci i skręca). Neuron reaguje, gdy bodziec przesuwa go o ponad pół odchylenia jego zwykłego falowania:

| Zmysły | Reaguje | W tym tylko przez połączenia |
|---|---|---|
| dawne | 1 045 neuronów (0,8%) | 683 |
| sam obraz | 25 205 (18,1%) | 16 626 |
| pełne | 30 654 (22,0%) | 20 859 |

**Zachowanie**, prawdziwa sieć z 3 różnymi szumami i 8 sieci przetasowanych:

| Zachowanie | Prawdziwy | Przetasowany (średnia, najwięcej) |
|---|---|---|
| skręca w stronę stojącego gracza | 89% | 50%, 83% |
| podlatuje bliżej niż 4 kratki | 100% | 26%, 67% |
| ucieka przed biegnącym i skradającym się | 100%, zawsze we właściwą stronę | 0% |
| trzyma kurs, gdy coś ją obraca | 100% (średni skręt 0,57) | 52%, 83% (średni skręt -0,01) |
| wysuwa ssawkę na cukier w 5 s | 100% | 0% |
| wysuwa ssawkę na gorycz | 0% | 0% |
| ląduje przy zbliżającej się powierzchni | 100% | 50%, 100% |

- **Własny ruch sieć rozpoznaje z samego obrazu.** Przy obrocie w prawo lewy HSE reaguje na +11,9 odchylenia, a prawy na -1,3. Tak jest u żywej muchy, a w sieci przetasowanej strony się nie różnią (2,7 i 2,9).
- **Nadlatującego gracza z samego obrazu nie rozpoznaje.** Sygnał gubi się między płatem wzrokowym a resztą mózgu, dlatego LC4, LPLC2, LC9 i LC10a nadal dostają gotowy bodziec od kodu.
- **Mapa oka** pochodzi z danych. Dwie niezależne połowy neuronów dają w głównej części płata zgodność 0,95-0,99.
- **Neurony ssawki** poza MN9 wybrano, patrząc na odpowiedź prawdziwej sieci na cukier, więc wynik dla cukru nie jest niezależnym sprawdzianem.
- **W prawdziwej grze** (po 3 próby) podlatywała podobnie szybko jak bez nowych zmysłów (9-24 s wobec 9-15 s), częściej uciekała (3-14% czasu wobec 1-5%) i rzadziej siedziała. To za mało prób na pewny wniosek.

## Pierwsza wersja, 28.12.2026

Liczby z ówczesnej wersji skryptu `lot.py`, przed dodaniem obrazu. Prawdziwa sieć z 3 różnymi szumami i 8 sieci przetasowanych. Przetasowanie zachowuje siły wejść każdego neuronu i klasy neuronów, zmienia tylko, kto jest z kim połączony. Neurony wejścia i wyjścia, progi i ciało są w obu przypadkach takie same.

| Zachowanie | Prawdziwy | Przetasowany (średnia, najwięcej) |
|---|---|---|
| skręca w stronę stojącego gracza | 97% | 52%, 75% |
| podlatuje bliżej niż 4 kratki | 100% | 27%, 50% |
| ucieka przed biegnącym | 100%, zawsze we właściwą stronę | 0% |
| ucieka przed skradającym się | 100%, ale dopiero z ok. 2 kratek (przed biegnącym z ok. 3) | 0% |
| wysuwa ssawkę na cukier w 5 s | 80% | 0% |
| wysuwa ssawkę na gorycz | 0% | 0% |
| ląduje przy zbliżającej się powierzchni | 100% | 42%, 83% |

## Jak to czytać

- Te zachowania wynikają z układu połączeń: kod nie zawiera reguły „uciekaj” ani „leć do gracza”, a po przetasowaniu znikają albo słabną.
- To potwierdzenie znanych obwodów, a nie odkrycie. Neurony wejścia i wyjścia wybrano na podstawie wiedzy o prawdziwej muszce, a progi ustalono, patrząc na prawdziwą sieć.
- Prawdziwy connectome jest jeden. Trzy przebiegi różnią się tylko szumem.
- Świat w skrypcie jest płaski i prosty. W prawdziwej grze sprawdza to `minecraft/test_moda.py neurony`, ale tylko dla sieci prawdziwej.
- Wcześniejsze badanie (`symulacja/connectome/WYNIKI.md`) dotyczyło wyboru z listy i nie pokazało przewagi prawdziwego układu. Tam znaczenie grup neuronów było umowne, tutaj jest biologiczne.
