# Audyt Muchy przed Stage 37

Data: 25 grudnia 2026. Kod, repozytorium i pliki stanu nie zostały zmienione.

## Jak to sprawdzałem

- Przeczytałem dokumentację, konfigurację oraz ścieżki decyzji, voice, snu, pamięci i zapisu.
- Uruchomiłem kompilację i smoke test na świeżym klonie.
- Uruchomiłem prawdziwe `idle_loop` i `voice_loop` z `MuchaClient` na pełnym FAFB (139 255 neuronów), z atrapą serwera Discord (3 kanały, 3 osoby) i wirtualnym zegarem. Skrypty są w folderze `symulacja/`.

**Czego audyt nie obejmuje:**

- Żywej instancji. Na tym komputerze jest tylko stan z 24 września. Pliki systemd i konfiguracja wskazują na serwer Linux i `/opt/mucha`; nie łączyłem się z nim.
- Prawdziwego Discorda, STT, TTS, odtwarzania audio, GPU i Chasera.
- Pisania na czacie (SPEAK i REACT). Symulacja miała pusty słownik i brak kanału tekstowego.
- Adnotacji neuronów. Lokalna kopia FAFB nie ma `neuron_meta.npz`, więc pule akcji powstały trybem `structural-fallback`. Na serwerze mogą być inne, więc liczby mogą się różnić. Błędy logiczne opisane niżej od tego nie zależą.

## 1. Aktualny commit

`283ce99` z 30 października 2026, gałąź `main`. Po Stage 36 (2 października) doszła tylko dokumentacja. CI jest zielone.

## 2. Co jest faktycznie zaimplementowane

Stage 24–36 są w kodzie i są podłączone do pętli. Stage 36 ma zapis, odczyt, recall przed decyzją (tekst, TTS, autonomia) i panel. Działa jednak tylko częściowo: patrz punkty 4.2 i 4.3.

## 3. Co działa poprawnie

| Obszar | Wynik |
|---|---|
| Smoke test i kompilacja | Przechodzą |
| Wybór akcji | Zwykłe akcje i kanał docelowy wybiera odczyt sieci (`action_competition`, `voice_channel_target_decision`) |
| Connectome | Aktywny: wnosi sygnał do pul akcji (średnio 0,059 wobec 0,291 z poprzedniego stanu neuronów) |
| Samodzielne wejście na VC | Tak, w każdym z 4 przebiegów z pełną siecią po ok. 10 s |
| Zmiana kanału | Tak, w 3 z 4 przebiegów |
| Ciągłość po restarcie | Osobowość, intencja, cel, potrzeby, synapsy, polityka akcji i autobiografia wracają bez zmian |
| SQLite pod obciążeniem | 3373 zapisy i 66 równoległych backupów, 0 błędów, integralność `ok` |
| Panel WWW | Sprawdzone pola zgodne ze stanem mózgu; bez logowania dostępne są tylko `/public` i `/health`; w publicznych danych nie było nazw użytkowników |

## 4. Co wymaga naprawy

### 4.1. Zmęczona Mucha skacze po VC i nie zasypia (najpilniejsze)

Po wyjściu z powodu zmęczenia pętla autonomii może od razu wybrać `voice_join`, bo nie wie o przygotowaniu do snu. Mucha wraca po ok. 5 s, a po kolejnych 10 s znowu wychodzi. Każdy ruch zeruje 30 s ciszy wymagane do snu.

| Zmęczenie na starcie | Przebiegi bez snu przez 4 minuty |
|---|---|
| 98,5% | 7 z 8 |
| 75% | 2 z 4 |

Poprawka z października rozwiązała więc wychodzenie, ale nie zasypianie.
Miejsca: `discord_bot.py:7305` (kandydaci), `discord_bot.py:11680` (`voice_loop`).

### 4.2. Autobiografię zalewają wpisy „nic nie zrobiłam”

Gdy aktywny jest cel, zapisywany jest każdy NOOP, czyli nawet co 5 sekund (`discord_bot.py:8086`). W symulacji było to 281–415 wpisów na 45 minut. Skutki:

- Recall przegląda tylko 320 ostatnich wpisów. Ważne wspomnienie sprzed godziny przestało być znajdowane po 330 wpisach NOOP.
- Limit 10 000 wpisów zapełnia się po ok. 18 godzinach aktywnych celów. **Potem najstarsze prawdziwe wspomnienia są trwale kasowane.**
- Wpis ma ok. 30 KB, więc sama tabela może urosnąć do ok. 300 MB.
- Recall trwał ok. 130 ms (na obciążonym komputerze) i blokuje w tym czasie całego bota.

### 4.3. Wspomnienia prawie nie wpływają na decyzje

Porównałem te same stany sieci z tym samym szumem, ze wspomnieniami i bez nich:

| Bodziec | Zmiana wyniku akcji | Zmiana zwycięzcy |
|---|---|---|
| Brak (kontrola) | 0 | 0 |
| Prawdziwe wspomnienia | średnio 0,0004–0,0011 | 0 z 86 |
| Sztuczny, siła 1,0 | ok. 0,012 | 6 z 109 |
| Sztuczny, siła 4,0 | ok. 0,034 | 29 z 109 |

Typowa przewaga zwycięzcy, gdy jest konkurencja, to ok. 0,03. Pamięć wpływa więc na FAFB, ale ok. 30–70 razy za słabo, żeby coś zmienić. Samo podkręcenie parametru nie wystarczy, bo efekt rośnie wolniej niż siła bodźca. Cele, intencje i prognozy nagrody używają tej samej drogi, więc prawdopodobnie mają podobny problem; tego osobno nie mierzyłem.

### 4.4. Mucha nie może sama wyjść z VC przed upływem 5 minut

`voice_leave` nie ma wśród kandydatów autonomii (`brain.py:4218`). Wyjście sprawdza dopiero ścieżka awaryjna: po 300 s, przy zmęczeniu albo przy Chaserze. We wszystkich 10 zwykłych wyjściach, które obejrzałem, pobyt trwał co najmniej 305 s. Za takie wyjście Mucha dostaje nagrodę +0,35 i zwykle wraca po 5–15 s, więc uczy się pętli „wyjdź i wróć”.

### 4.5. Mniejsze błędy

| Problem | Miejsce |
|---|---|
| Emocje nigdy nie zwiększają ważności wspomnienia: kod oczekuje innego formatu danych (0,16 przy emocjach 0 i przy 1) | `episodic.py:3177` |
| `autobiographical_min_salience` działa tylko w panelu; recall ma na stałe 0,08 | `episodic.py:3404` |
| Nagroda jest osobnym wpisem, niepowiązanym z decyzją, a jako błąd prognozy zapisuje się sama kwota nagrody | `discord_bot.py:2037` |
| CI nigdy nie uruchamia `discord_bot.py` (15 tys. linii), tylko szuka w nim tekstu; dlatego 4.1 przeszło testy | `tests/smoke_test.py` |

**O częstym NOOP:** w części taktów `stay` jest jedynym wykonalnym kandydatem (blokada ruchu 60 s, przerwa eksploracji 30 s). To ograniczenie techniczne, a nie decyzja sieci, i panel powinien to rozróżniać.

## 5. Ryzyka utraty stanu

1. **Kasowanie autobiografii przez NOOP-y** (4.2). Na serwerze mogło już do tego dojść.
2. **Niezgodny connectome po cichu zeruje mózg.** Gdy liczba neuronów się nie zgadza, `_load_state` (`brain.py:5108`) pomija aktywność i plastyczność bez ostrzeżenia, a kolejny zapis nadpisuje dobry plik.
3. **Brak lokalnej kopii zapasowej `brain_state.npz`.** Uszkodzony plik zatrzymuje start (dobrze, bo nic go nie nadpisuje), ale nie ma poprzedniej wersji do odtworzenia.
4. **Restart przez systemd.** Kod nie obsługuje SIGTERM, więc `close()` prawdopodobnie się nie wykonuje i ginie do ok. 45 s stanu neuronalnego.
5. **Harmonogram backupu istnieje tylko dla Windows.** Jeśli Mucha działa na Linuksie, automatycznego backupu może nie być. Do sprawdzenia na serwerze.

## 6. Proponowany Stage 37: pamięć przyczynowa

**Cel:** wspomnienie ma mówić „zrobiłam X w sytuacji Y i skończyło się Z” i mieć mierzalny wpływ na decyzję, nadal wyłącznie przez bodźce i FAFB.

Dlaczego to: Stage 36 zapisuje zdarzenia, ale nie łączy decyzji ze skutkiem, a jego sygnał ginie po drodze. Każdy kolejny etap oparty na pamięci odziedziczy ten problem.

## 7. Plan

### Krok 0: poprawki przed Stage 37

1. Backup trzech plików stanu z serwera.
2. Sen: po wyjściu ze zmęczenia pętla autonomii dostaje ten sam bodziec senny, a ponowny JOIN jest krótko zablokowany technicznie.
3. `voice_leave` jako zwykły kandydat autonomii po minimalnym czasie pobytu.
4. Autobiografia: seria NOOP-ów jako jeden wpis z licznikiem, mały zapis stanu zamiast 30 KB, osobny limit dla ważnych wspomnień.
5. Błędy z 4.5, głośne ostrzeżenie i kopia pliku przy niezgodnym connectome, zapis przy SIGTERM.
6. Symulator jako test w CI na małej sieci: sen, wyjście z VC, brak skakania.

### Stage 37

1. **Powiązanie:** każda decyzja dostaje identyfikator, a późniejsza nagroda dopisuje się do tego samego wspomnienia z prawdziwym błędem prognozy.
2. **Recall:** wybór według skutku i podobieństwa, z pominięciem neutralnych wpisów.
3. **Siła sygnału:** kalibracja szerokości, czasu trwania i liczby kroków bodźca według zmierzonej odpowiedzi FAFB, bez dopisywania punktów do wyniku akcji.
4. **Sen:** ważne wspomnienia trafiają do replay i utrwalają się w synapsach.
5. **Panel:** „co by wygrało bez tego wspomnienia”, liczone testem sparowanym.

**Kryteria odbioru:**

- Silne wspomnienie zmienia zwycięzcę w ok. 5–20% wyrównanych konkurencji, a neutralne w 0%.
- Ważne wspomnienie jest dostępne po 7 symulowanych dniach.
- Mucha zasypia w każdym przebiegu ze zmęczeniem 98,5%, jeśli na Discordzie jest cicho.
- Stary stan wczytuje się bez utraty danych.

Próg 5–20% to moja propozycja charakteru Muchy, do Twojej decyzji.
