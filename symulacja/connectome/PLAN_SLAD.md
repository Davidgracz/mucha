# Plan: czy prawdziwa sieć słabiej podąża za najsilniejszym bodźcem?

Zamknięty 25.12.2026, przed pomiarem prawdziwej sieci. Później go nie zmieniamy.

## Skąd pytanie

W badaniu z `PLAN_BADANIA.md` prawdziwa sieć wybierała kanał z najsilniejszym bodźcem w 32% przypadków, a losowe średnio w 41% (p = 0,06, po poprawce 0,30). Użyto tam jednego zestawu 8 kanałów, więc mogła to być cecha tych kanałów. Tutaj sprawdzamy to na nowych danych.

## Hipoteza

Prawdziwa sieć wybiera kanał z najsilniejszym bodźcem **rzadziej** niż sieci losowe `shuf_class`. Uznajemy ją za potwierdzoną tylko wtedy, gdy p < 0,05 i różnica ma ten kierunek.

## Pomiar

- **Sieci:** prawdziwa i 99 nowych `shuf_class` (ziarna 3000–3098). Mózg niewyuczony, uczenie wyłączone, CPU.
- **Próby:** 960 tych samych prób dla każdej sieci (`slad.py proby`). Siły bodźców pochodzą z nowych nagrań (scenariusze 200–205 po 60 minut), w których o ruchach decyduje los, a nie sieć. Kanały pochodzą z 24 losowych zestawów po 8.
- **Przebieg próby:** 6 kroków sieci bez bodźca, potem jeden wybór kanału. Szum próby jest ten sam dla każdej sieci.
- **Miara główna:** trafność, czyli odsetek prób, w których wygrał kanał z najsilniejszym bodźcem.
- **Test:** dwustronny rangowy, najmniejsze możliwe p = 0,02.
- **Tylko do opisu:** korelacja rang między siłą bodźca a odpowiedzią.
- Żadnej sieci nie pomijamy. Pomiar wykonujemy raz.

## Próba techniczna

6 sieci `shuf_class` (ziarna 7–12) na scenariuszu 900 posłużyło do sprawdzenia czasu i rozrzutu. Trafność 36,6–40,5%, przypadek 13%. Nie wchodzi do wyniku, a prawdziwej sieci w niej nie było.

## Ograniczenia

To uproszczona sytuacja: sam wybór kanału, bez innych bodźców w tle. Wynik dotyczy jednego mózgu muszki i mózgu niewyuczonego.
