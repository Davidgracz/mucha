# Tryb neuronów: prawdziwy connectome kontra przetasowany

28.12.2026. Skrypt: `lot.py`. Prawdziwa sieć z 3 różnymi szumami i 8 sieci przetasowanych. Przetasowanie zachowuje siły wejść każdego neuronu i klasy neuronów, zmienia tylko, kto jest z kim połączony. Neurony wejścia i wyjścia, progi i ciało są w obu przypadkach takie same.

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
