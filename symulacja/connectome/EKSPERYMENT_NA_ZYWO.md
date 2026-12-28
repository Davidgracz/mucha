# Eksperyment na żywo

Stan na 25.12.2026: przygotowany, **nierozpoczęty**. Uruchamianie sprawdzono tylko bez Discorda. Pomiar w symulacji z `PLAN_BADANIA.md` jest już zrobiony i nie wykazał różnicy (`WYNIKI.md`). Ten etap sprawdza, czy obraz jest podobny przy prawdziwych ludziach. Pusty folder badania czeka w `mucha-badania/na-zywo`.

## Zasady

- **Osobny bot i osobny serwer.** Zwykła Mucha uczy się z wiadomości na każdym serwerze, na którym jest, więc nie nadaje się do badania.
- **Tylko osoby ze zgodą, pełnoletnie.** Gdy na kanał głosowy wejdzie ktoś spoza listy, blok sam się kończy.
- **Bot badawczy tylko chodzi po kanałach.** Nie czyta wiadomości, nie nagrywa i nie rozpoznaje mowy, nic nie mówi i się nie uczy.
- **Pamięć działającej Muchy nie jest używana.** Każdy blok zaczyna od pustego stanu we własnym folderze.

## Przebieg

- 20 bloków po 60 minut w losowej kolejności: 10 z prawdziwą siecią i 10 z losowymi (`shuf_class`), za każdym razem inną.
- Uczestnicy i prowadzący nie wiedzą, która sieć działa. Panel jest wyłączony. Pliku `NIE_OTWIERAC_plan.json` nie otwieramy przed końcem.
- **Miara (jedna):** jak dobrze wybory sieci idą za siłą bodźców kanałów (korelacja rang w każdym wyborze kanału, średnia z bloku).
- **Test:** permutacyjny, dwustronny, próg 0,05. Jednostką jest blok.
- Pomijane są bloki przerwane i takie, w których było mniej niż 10 wyborów kanału. Wynik podaje je razem z powodem.
- Liczbę i długość bloków wolno zmienić tylko przed pierwszym blokiem. 
- **Czułość:** w symulacji miara wynosi dla sieci losowych średnio 0,51, a odchylenie między sieciami 0,053 (18 sieci, `moc.py`). Porównanie 10 i 10 bloków wykryje więc z szansą 80% dopiero różnicę około 0,07. Przy prawdziwych ludziach rozrzut może być większy, a czułość mniejsza.

## Co musi zrobić człowiek

1. Ustalić z uczelnią lub wydawcą, czy potrzebna jest opinia komisji etycznej, i wpisać wynik do `ustawienia.json`.
2. Zebrać zgody (wzór niżej).
3. Założyć osobny serwer Discord z co najmniej 4 kanałami głosowymi.
4. Założyć osobnego bota, włączyć mu wymagane uprawnienia (Message Content i Server Members Intent, bo kod Muchy o nie prosi) i zaprosić go tylko na ten serwer. Na kanałach tekstowych odebrać mu prawo wyświetlania.
5. Folder badania jest już przygotowany. Gdy zmieni się kod Muchy, trzeba przygotować nowy pod inną nazwą:

```powershell
.venv\Scripts\python.exe symulacja\connectome\na_zywo.py przygotuj C:\Users\dawid\mucha-badania\na-zywo-2
```

6. W tym folderze wpisać `serwer_id` do `ustawienia.json`, osoby do `zgody.csv` (`discord_id;data_zgody`, data RRRR-MM-DD) i token nowego bota do `.env` (`DISCORD_TOKEN=...`).
7. Uruchamiać po jednym bloku. Program odmówi, jeśli czegoś brakuje:

```powershell
.venv\Scripts\python.exe symulacja\connectome\na_zywo.py start C:\Users\dawid\mucha-badania\na-zywo
```

8. Po ostatnim bloku:

```powershell
.venv\Scripts\python.exe symulacja\connectome\na_zywo.py wynik C:\Users\dawid\mucha-badania\na-zywo
```

Po przygotowaniu folderu nie zmieniamy kodu Muchy: program to wykryje i odmówi. Folderu nie udostępniamy, bo zawiera token, ID osób i klucz pseudonimów.

**Wycofanie zgody:** usunąć wiersz z `zgody.csv`. Jeśli osoba chce usunięcia danych, usunąć folder `state` w blokach, w których brała udział (sam folder bloku zostaje, inaczej pomyli się numeracja).

## Wzór zgody

To szkic, a nie porada prawna. Przed użyciem powinna go sprawdzić osoba z uczelni lub znająca RODO. Pola w nawiasach trzeba uzupełnić.

> **Zgoda na udział w badaniu bota „Mucha"**
>
> Prowadzi: [imię i nazwisko, kontakt]. Komisja etyczna: [ustalenie].
>
> **O co chodzi.** Mucha to bot na Discordzie, który sam wybiera kanał głosowy na podstawie modelu połączeń mózgu muszki owocowej. Sprawdzamy, czy prawdziwy układ połączeń daje inne wybory niż losowy. Raz działa jeden, raz drugi. Nie powiemy kiedy, dopóki badanie trwa.
>
> **Co robisz.** Spędzasz czas na kanałach głosowych osobnego serwera, tak jak zwykle. Bot może wejść na Twój kanał i z niego wyjść. Sesje trwają po [60] minut, a Ty decydujesz, na ilu jesteś.
>
> **Co zapisujemy.** Czas, wybory bota i ruch na kanałach pod pseudonimami zamiast ID, liczbę osób na kanale bota oraz, na osobnej liście, Twoje ID Discord i datę zgody. Klucz do pseudonimów ma tylko prowadzący.
>
> **Czego nie zapisujemy.** Rozmów, głosu, treści wiadomości ani Twojej nazwy.
>
> **Co dalej z danymi.** Są na komputerze prowadzącego. Listę zgód i klucz usuniemy do [data]. W publikacji pojawią się tylko wyniki zbiorcze.
>
> **Twoje prawa.** Udział jest dobrowolny. Możesz zrezygnować w każdej chwili, bez podania powodu i bez konsekwencji. Do dnia [data] możesz poprosić o wgląd w dane lub ich usunięcie. Skargę możesz złożyć do Prezesa UODO.
>
> ☐ Mam ukończone 18 lat.
> ☐ Rozumiem, na czym polega badanie, i zgadzam się na udział.
>
> Nazwa na Discordzie: [ ]  Data: [ ]  Podpis lub potwierdzenie: [ ]
