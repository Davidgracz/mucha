# Tryb neuronów: prawdziwy connectome kontra przetasowany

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
