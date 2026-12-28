# Plan badania Muchy

Stan: pytanie uzgodnione i szczegóły zamknięte 25.12.2026, przed pierwszym pomiarem. Później ich nie zmieniamy.

## Pytanie

**Czy prawdziwy układ połączeń mózgu muszki (FAFB v783) daje inne wybory Muchy niż sieci losowe o tych samych własnościach?**

- **Hipoteza zerowa:** prawdziwa sieć mieści się w rozrzucie sieci losowych.
- **Hipoteza badana:** wypada poza ten rozrzut, w dowolną stronę.

Wynik „nie widać różnicy" też jest wynikiem i zostanie opisany.

## Porównanie

- **Sieci losowe:** `shuf_class`. Zachowują liczbę wejść i wyjść każdego neuronu, siły i znaki jego wejść oraz liczbę połączeń między klasami neuronów. Grupy czynności i wejścia każda sieć wyznacza z własnych połączeń, tak jak prawdziwa.
- **Dodatkowo:** `shuf_all`, `shuf_prop` i `zero_prop`, tylko do opisu.
- **Mózg:** niewyuczony, bo obecny wyuczony stan powstał na prawdziwej sieci i dawałby jej przewagę. Uczenie wyłączone.
- **Jednostka analizy:** jedna sieć, a nie jedna decyzja. Prawdziwa sieć jest jedna, więc sprawdzamy jej miejsce wśród losowych.
- **Liczba sieci losowych:** 99. Najmniejsze możliwe dwustronne p to wtedy 0,02.
- **Bodźce:** te same dla wszystkich sieci, z nowych scenariuszy niezależnych od wyborów którejkolwiek sieci. Dotychczasowe nagrania powstały na prawdziwej sieci, więc się nie nadają.
- **Szum:** każda sieć dostaje te same zestawy ziaren. Wszystko na CPU.

## Miary

- **Główna (jedna):** powtarzalność wyboru kanału, czyli jak często ta sama sieć przy tych samych bodźcach i innym szumie wybiera ten sam kanał.
- **Dodatkowe:** powtarzalność czynności na VC (kappa), udział każdej czynności i trafność wyboru wskazanego kanału. Z poprawką Holma, opisywane jako wstępne.
- **Test:** dwustronny test rangowy miejsca prawdziwej sieci wśród losowych, próg 0,05. Podajemy też zakres 95% sieci losowych.

## Szczegóły zamknięte przed pomiarem

- **Program:** `badanie.py`. Folder wyników: `mucha-badania/20261225-badanie-symulacja`, a w nim `zamrozenie.json` z sumami kontrolnymi kodu i nagrań.
- **Bodźce:** 3 scenariusze (100, 101, 102) po 60 minut, 8 kanałów, 5 osób. Podczas nagrywania o ruchach Muchy decyduje los, a odczyty sieci są stałe. Sprawdzono, że trzy różne sieci dają co do znaku to samo nagranie.
- **Szum:** 4 zestawy (1–4), te same dla każdej sieci. Powtarzalność to średnia z 6 par w każdym scenariuszu.
- **Sieci:** prawdziwa i `shuf_class` o ziarnach 1000–1098. Do opisu: `shuf_all` i `shuf_prop` po 3 (ziarna 1000–1002) oraz `zero_prop`.
- **Wyłączone poza uczeniem:** pamięć epizodyczna, pamięć ludzi, losowe nagrody, Chaser, mowa i słuch, tak jak w eksperymencie na żywo.
- **Kappa** jest liczona dla par szumów tej samej sieci. **Trafność** to wybór kanału z najsilniejszym bodźcem, gdy jest tylko jeden taki.
- **Próba techniczna** (scenariusz 900, sieci `shuf_class` 7–12) służyła do zmierzenia czasu i nie wchodzi do wyniku. Prawdziwej sieci w niej nie było.

## Co już wiadomo

Dane wstępne z `WYNIKI.md` posłużyły do ułożenia planu, więc nie wolno ich użyć jako potwierdzenia. Kanał powtarzał się w 31% (prawdziwa sieć), 31% (`shuf_all`) i 30% (`shuf_class`) przypadków. Wynik „brak różnicy" jest więc prawdopodobny.

## Czego to badanie nie powie

- Nie pokaże, że Mucha „myśli jak muszka". Neurony są uproszczone, a tłumaczenie Discorda na bodźce wymyślił człowiek.
- To jeden mózg jednej muszki.
- Nie dotyczy uczenia, mowy ani reakcji ludzi.

## Eksperyment na żywo

Osobny etap, dopiero po symulacji: `EKSPERYMENT_NA_ZYWO.md`. Wymaga zgód uczestników i sprawdzenia, czy potrzebna jest opinia komisji etycznej. Główne pytanie da się rozstrzygnąć bez niego.
