# Procedura: komunikat HL7 przy wyniku

Wersja robocza korpusu szkoleniowego HIS. Dokument fikcyjny, bez danych pacjenta.

## Cel

Wskazać, co robi analityk HIS, gdy na dyżurze pojawi się komunikat błędu wyniku laboratoryjnego.

## Obsługa komunikatu

Przy komunikacie HL7 o odrzuceniu wyniku otwiera się Dziennik integracji -> Wyniki -> Szczegóły komunikatu. Tam sprawdza się kod błędu i ponawia odbiór dopiero po potwierdzeniu, że słownik badań jest spójny.

## Czego nie robić

Komunikatu wyniku nie naprawia się przez ręczną edycję statusów przyjęcia. Integracja i przyjęcie to osobne ścieżki; pomyłka między nimi psuje kolejkę wyników.
