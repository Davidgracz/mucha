# Czy decyzje Muchy na VC zależą od connectome? (25.12.2026)

Kod i stan: kopia `mucha-badania/20261225-134134-punkt-wyjscia` (commit `b3478ea` + lokalne poprawki). Discord jest atrapą, działająca Mucha nie brała udziału.

## Metoda

- **Te same bodźce.** Nagrano 3 przebiegi po 90 minut czasu symulowanego i odtworzono identyczne wywołania mózgu w każdym wariancie. Porównano 327 decyzji podjętych na VC, przy których Mucha mogła wybrać co najmniej dwie akcje.
- **Niezależne symulacje.** 5 przebiegów po 90 minut na wariant, 8 kanałów, 5 osób.
- **Tasowanie** zachowuje liczbę wejść i wyjść każdego neuronu oraz siły i znaki jego wejść. Z prawdziwą siecią wspólne zostaje 0,3% połączeń (1,3% przy zachowaniu klas).

| Wariant | Co jest zmienione |
|---|---|
| `shuf_all` | wszystkie połączenia; grupy neuronów akcji i wejścia liczone od nowa |
| `shuf_class` | jak wyżej, z zachowaniem liczby połączeń między klasami neuronów |
| `shuf_prop` | tylko rozchodzenie sygnału; grupy akcji i wejścia z prawdziwej sieci |
| `zero_prop` | brak rozchodzenia sygnału i wyuczonych synaps |

## Wynik 1: te same bodźce, wyuczony mózg

Kappa to zgodność ponad przypadek (1 = pełna, 0 = przypadkowa).

| Wariant | Przebiegi | Zgodność z prawdziwą siecią | Kappa |
|---|---|---|---|
| prawdziwa sieć, inny szum | 3 | 82% (81–85) | 0,62 |
| `shuf_prop` | 4 | 75% (72–76) | 0,31 |
| `shuf_all` | 4 | 49% (40–59) | 0,05 |
| `shuf_class` | 4 | 49% (34–72) | 0,08 |
| `zero_prop` | 1 | 39% | −0,01 |

Dla każdego tasowania p = 0,029 (test permutacyjny, jednostronny, najmniejsza możliwa wartość). Kontrola: ten sam szum i ta sama sieć dają wynik identyczny.

**Poprawka (25.12.2026):** potasowane sieci miały tu ten sam szum co wzorzec, a prawdziwa sieć inny. To zawyża ich zgodność, więc prawdziwa różnica może być większa. Nowszy test niżej porównuje tylko przebiegi z różnym szumem.

## Wynik 2: niezależne symulacje (średnia ± odchylenie)

| Miara | prawdziwa | `shuf_all` | `shuf_class` | `shuf_prop` | `zero_prop` |
|---|---|---|---|---|---|
| udział „zostań" | 0,26 ± 0,09 | 0,35 ± 0,04 | 0,39 ± 0,18 | 0,12 ± 0,07 | 0,02 ± 0,04 |
| udział „zmień kanał" | 0,63 ± 0,14 | 0,60 ± 0,06 | 0,45 ± 0,35 | 0,83 ± 0,09 | 0,97 ± 0,07 |
| zmiany kanału na godzinę | 44 ± 8 | 47 ± 5 | 33 ± 25 | 53 ± 4 | 58 ± 2 |

Względem prawdziwej sieci „zostań" ma p = 0,008 dla `shuf_prop` i `zero_prop`, a 0,10 i 0,22 dla dwóch pozostałych. Wartości p nie są poprawione na wiele porównań. Mediana pobytu na kanale wynosi 60 s w każdym wariancie, czyli tyle, ile blokada `minimum_dwell_seconds`.

## Wynik 3: niewyuczony mózg

Start bez zapisanego stanu, te same nagrania. Prawdziwa sieć z innym szumem zgadza się sama ze sobą z kappa 0,02 (3 przebiegi), a potasowane mają od −0,01 do 0,02. W tym teście nie widać więc powtarzalnych decyzji wynikających z samego connectome. Powtarzalność z wyniku 1 pojawia się dopiero z wyuczonym stanem.

## Wynik 4: wejście na VC jest losowane

`stay` i `voice_join` mają tę samą grupę 56 neuronów, bo obie wychodzą od DNp09. Ich wyniki są zawsze równe, więc rozstrzyga generator liczb losowych (`unbiased-flat-neural-fallback`): 50 z 50 decyzji w nagraniach i 300 z 300 w osobnym teście. Popęd społeczny i nagrody nie mogą przez tę grupę przechylić wyboru.

## Ograniczenia

- W `shuf_all` i `shuf_class` zmieniają się też grupy akcji, a wyuczony stan powstał na prawdziwej sieci. Różnica miesza więc strukturę z niedopasowaniem uczenia.
- W `shuf_prop` wyuczone synapsy pozostają prawdziwe.
- Nagrania powstały na prawdziwej sieci. Są 3, a decyzje w jednym nagraniu nie są od siebie niezależne.
- Nie badano wyboru konkretnego kanału, mowy ani reakcji. Zachowanie ludzi jest wymyślone.

## Powtórzenie

`run.py record SEED`, `run.py replay WARIANT SIEĆ SZUM`, `run.py loop WARIANT SIEĆ SEED`, potem `analyze.py`. `MC_OUT` to folder wyników, `MC_FRESH=1` włącza niewyuczony mózg, `MUCHA_SNAP` wskazuje kopię. Surowe dane są w `wyniki/`.

## Po zmianie: decyzje przez connectome (25.12.2026)

Wyniki 1–4 opisują wersję sprzed zmiany (kopia `20261225-170627-przed-decyzjami-przez-siec` ma ten sam sposób decydowania). Nową wersję sprawdza `decyzje.py`, 60 prób na punkt:

| Sieć | Wejście na VC przy chęci towarzystwa 0 / 0,25 / 0,5 / 1 | Wskazany kanał wygrywa przy bodźcu 0 / 0,2 / 0,4 / 0,8 (przypadek: 8) |
|---|---|---|
| prawdziwa | 0 / 0 / 0 / 7 | 5 / 16 / 33 / 40 |
| potasowane rozchodzenie 0 | 3 / 28 / 49 / 56 | 8 / 7 / 7 / 7 |
| potasowane rozchodzenie 1 | 0 / 0 / 0 / 0 | 8 / 8 / 8 / 6 |
| bez rozchodzenia | 0 / 0 / 0 / 1 | 8 / 8 / 8 / 8 |
| stara wersja, prawdziwa | 26 / 32 / 32 / 32, same remisy | nie dotyczy |

Bodźce kanałów są celowo kierowane na ścieżki wyznaczone z prawdziwej sieci, więc ten wynik pokazuje, że połączenia przenoszą decyzję, a nie że connectome sam z siebie „wie", który kanał wybrać. Siły bodźców dobrano ręcznie.

## GPU i CPU (25.12.2026)

`gpu.py cpu|cuda`, RTX 3070 Ti, CuPy 14.3.0, stan z kopii `punkt-wyjscia`, po jednym przebiegu. Mediana w ms:

| Operacja | CPU | GPU |
|---|---|---|
| 1 krok sieci | 5,1 | 1,4 |
| 100 kroków | 535 | 90 |
| wybór kanału | 21 | 5,5 |
| zdanie, na słowo | 22 | 6,8 |
| nagroda (uczenie) | 1,8 | 6,8 |

Bez szumu oba warianty podjęły te same decyzje (120 z 120), a stany różniły się najwyżej o 0,001. Z szumem przebiegi się różnią, bo GPU ma inny generator, więc jednej serii pomiarów nie należy dzielić między CPU i GPU.

## Pełny test na nowej wersji (commit `98092aa`, 25.12.2026)

6 nagrań po 90 minut, 634 decyzje na VC i 462 wybory kanału, CPU. Stan początkowy jak w starym teście. Każda para porównywanych przebiegów ma inny szum (`przesuniecie.py`). Średnia i zakres:

| Wariant | Pary | Kappa akcji | Kappa po wyrównaniu stałego poziomu | Ten sam kanał (przypadek: 14%) |
|---|---|---|---|---|
| prawdziwa sieć | 5 | 0,58 (0,52–0,65) | 0,58 (0,54–0,64) | 30% (26–32) |
| `shuf_prop` | 5 | 0,20 (0,15–0,25) | 0,55 (0,51–0,58) | 14% (12–16) |
| `zero_prop` | 2 | 0,15 (0,14–0,16) | 0,60 | 15% |
| `shuf_all` | 5 | 0,17 (0,06–0,23) | 0,17 (0,04–0,25) | 19% (17–20) |
| `shuf_class` | 5 | 0,07 (0,01–0,15) | 0,09 (−0,05–0,27) | 25% (21–30) |

"Wyrównanie" dodaje do wyników akcji stałe, po których udział akcji jest taki jak w prawdziwej sieci.

**Wnioski**

1. **Akcje na VC:** rozchodzenie sygnału przez połączenia ustawia głównie stały poziom akcji (bez niego „zostań" prawie znika). Po wyrównaniu tego poziomu reakcja na bodźce jest prawie taka sama bez rozchodzenia sygnału.
2. **Wybór kanału:** powtarzalna część wyboru wymaga rozchodzenia sygnału przez połączenia, do których dobrano wejścia. Po ich przetasowaniu zostaje przypadek. Większość wyboru (ok. 70%) nadal nie powtarza się przy innym szumie.
3. **Nie ma dowodu, że sieć muszki jest lepsza od losowej o tych samych właściwościach.** Sieci potasowane od początku (z własnymi wejściami) są przy wyborze kanału równie powtarzalne same ze sobą: 31% (`shuf_all`) i 30% (`shuf_class`) wobec 31%.
4. **Niewyuczony mózg** nie ma powtarzalnych akcji (kappa 0,04 w 3 przebiegach). Kanał powtarza w 26%.

**Ograniczenia:** wyuczony stan powstał na prawdziwej sieci, co utrudnia ocenę `shuf_all` i `shuf_class`. Pary mają wspólny wzorzec, więc nie są niezależne. Wartości p w `wyniki/nowa-wyuczony.txt` nie są poprawione na wiele porównań. Ludzie i Discord są atrapą, a mowy nie badano.

Surowe dane: `mucha-badania/20261225-test-wplywu-nowa-wersja.zip`, sha256 `ebe6f0e7ea5290087b5997b1366a57ad6a63e25cc9347a437ac4645df3d56db2`.

## Test próbny: czy niewyuczony mózg uczy się odróżniać dwa bodźce (25.12.2026)

`uczenie.py`, 240 lekcji z nagrodą lub karą 0,2, kod z drzewa roboczego po `98092aa`, wyniki w `wyniki/uczenie-probne.txt`. AUC 0,5 oznacza brak odróżniania.

| Warunek | Przebiegi | Średnie AUC po nauce |
|---|---|---|
| prawdziwa sieć, siła bodźca 1 | 6 | 0,53 |
| prawdziwa sieć, siła 1, uczenie 10 razy szybsze | 4 | 0,50 |
| prawdziwa sieć, siła 4 | 4 | 0,50 |
| `shuf_all`, siła 1 | 6 | 0,53 |
| kontrola: bodźce na drogach do czynności | 3 | 0,70 |

Nauki nie widać na żadnej sieci. Kontrola, która powinna dać wynik bliski 1, też jest słaba, więc test przeoczyłby mały efekt. To nie dowód, że Mucha się nie uczy.

Zmiany w neuronach (`plastic_bias`) słabną o 0,2% na krok (`plasticity_decay`). Przy zmierzonym 0,96 kroku na sekundę połowa znika po około 6 minutach. Zmiany synaps nie słabną. Dlatego badanie dotyczy układu połączeń, a nie uczenia (`PLAN_BADANIA.md`).

## Badanie właściwe w symulacji (25.12.2026)

Pomiar według `PLAN_BADANIA.md`, zamrożonego o 19:34, przed pomiarem. Po nim kod, nagrania i plan się nie zmieniły (sumy kontrolne w `wyniki/badanie-symulacja-zamrozenie.json`). Prawdziwa sieć i 99 sieci `shuf_class`, 3 scenariusze po 60 minut, 4 zestawy szumu. Na przebieg przypada 43–45 wyborów kanału i 60–61 wyborów czynności. Żadnej sieci nie pominięto.

**Wynik główny: nie wykazano różnicy.** Prawdziwa sieć powtarza wybór kanału w 39,6% przypadków, a losowe średnio w 45,5% (95% sieci: 38,0–54,0%). Wyżej od prawdziwej było 93 z 99 losowych, p = 0,14.

| Miara dodatkowa | Prawdziwa | Losowe: średnia (95% sieci) | p | p po poprawce Holma |
|---|---|---|---|---|
| trafność kanału | 32,0% | 41,4% (34,4–47,9) | 0,06 | 0,30 |
| udział „wyjdź" | 61,0% | 31,8% (4,2–66,2) | 0,14 | 0,56 |
| udział „zmień kanał" | 13,5% | 34,7% (7,2–75,2) | 0,24 | 0,72 |
| udział „zostań" | 25,5% | 33,5% (11,1–57,3) | 0,70 | 0,72 |
| kappa czynności | 0,00 | 0,04 (−0,04–0,17) | 0,34 | 0,72 |

Tylko do opisu, bez testu: powtarzalność kanału 28–40% w `shuf_all`, 13–14% w `shuf_prop` i 13% w `zero_prop`.

**Co z tego wynika**

- Nie ma dowodu, że prawdziwy układ połączeń daje inne wybory niż losowy o tych samych własnościach. To nie jest dowód, że są jednakowe: małej różnicy test mógł nie wykryć.
- Wartości prawdziwej sieci są w obu miarach wyboru kanału niższe od średniej losowych. Bez nowego, osobno zaplanowanego pomiaru nie wolno przedstawiać tego jako odkrycia.
- Gdy sygnał rozchodzi się innymi połączeniami niż te, do których dobrano wejścia (`shuf_prop`), albo wcale (`zero_prop`), powtarzalność spada do 13–14%. Połączenia przenoszą więc wybór kanału, ale nie widać, żeby musiał to być układ muszki.
- Niewyuczony mózg wybiera czynność na VC niemal niezależnie od bodźca (kappa bliska 0), więc miary czynności mówią tu niewiele.

**Ograniczenia:** jeden mózg jednej muszki, uproszczone neurony, wymyślone zachowanie ludzi i bodźce kierowane na drogi, które każda sieć wyznacza z własnych połączeń. Wynik dotyczy mózgu niewyuczonego, a nie działającej Muchy.

Surowe dane: `mucha-badania/20261225-badanie-symulacja`. Powtórzenie: `badanie.sh`, potem `badanie.py wynik`.

## Czy prawdziwa sieć słabiej podąża za najsilniejszym bodźcem? (25–26.12.2026)

Osobny pomiar według `PLAN_SLAD.md`, zamrożonego o 22:35, przed pomiarem. Sprawdza wskazówkę z badania powyżej na nowych nagraniach, 24 nowych zestawach kanałów i 99 nowych sieciach `shuf_class`. Każda sieć dostała te same 960 prób. Sumy kontrolne po pomiarze się zgadzają (`wyniki/slad-zamrozenie.json`), żadnej sieci nie pominięto.

**Wynik główny: hipoteza potwierdzona.** Prawdziwa sieć wybrała kanał z najsilniejszym bodźcem w 43,6% prób, a losowe średnio w 49,3% (95% sieci: 46,6–52,0%). Wszystkie 99 losowych miało wynik wyższy, p = 0,02, czyli najmniejsze możliwe przy 99 sieciach. Przypadek dałby 13,3%.

Tylko do opisu: korelacja rang między siłą bodźca a odpowiedzią wynosi 0,45 wobec 0,53 (95% sieci: 0,51–0,55), a wszystkie losowe są wyżej.

**Sprawdzenia po pomiarze (nieplanowane)**

- Prawdziwa sieć jest niżej od średniej losowych w 20 z 24 zestawów kanałów. Dla pojedynczej sieci losowej to 6–18 zestawów.
- Różnica jest podobna przy małej, średniej i dużej przewadze najsilniejszego bodźca (5,6–5,8 punktu) oraz w obu połowach prób.

**Co z tego wynika**

- Układ połączeń tej muszki wpływa na wybory modelu inaczej niż losowy układ o tych samych własnościach: słabiej podąża za najsilniejszym bodźcem. Różnica jest niewielka, około 6 punktów procentowych.
- Nie wiadomo, która cecha układu za to odpowiada. Nie znaczy to też, że prawdziwa sieć wybiera „lepiej" albo „mądrzej".
- Główne pytanie z `PLAN_BADANIA.md`, o powtarzalność wyborów, nadal ma wynik „nie wykazano różnicy". W publikacji trzeba podać oba wyniki i kolejność, w jakiej powstały.

**Ograniczenia:** wskazówka i potwierdzenie pochodzą z tego samego mózgu, więc wynik nie mówi nic o innych muszkach. Mózg był niewyuczony, neurony uproszczone, a próby zawierały sam wybór kanału bez innych bodźców.

Surowe dane: `mucha-badania/20261225-slad`. Powtórzenie: `slad.sh`, potem `slad.py wynik`.
