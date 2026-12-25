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
