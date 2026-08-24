# Procedura: status skierowania po przyjęciu

Wersja robocza korpusu szkoleniowego HIS. Dokument fikcyjny, bez danych pacjenta.

## Cel

Ustalić, gdzie w systemie analityk HIS ustawia status skierowania po zakończeniu przyjęcia, żeby klinika dostała wiążący krok z procedury, a nie z pamięci.

## Ścieżka w systemie

Po zakończeniu przyjęcia status skierowania ustawia się wyłącznie w polu **ADM.PRZYJECIE.SKIER_STATUS** na ścieżce Przyjęcie -> Skierowania -> Status. Dopuszczalne wartości: Nowe, W realizacji, Zrealizowane, Anulowane. Zmiana poza tym polem nie aktualizuje kolejki przyjęć.

## Kiedy nie ruszać statusu

Statusu nie zmienia się z poziomu karty zleceń laboratoryjnych ani z komunikatu HL7. Te ekrany pokazują stan informacyjnie i nie są miejscem zapisu po przyjęciu.

## Eskalacja

Gdy pole jest zablokowane, analityk HIS nie improwizuje wartości. Otwiera zgłoszenie do administratora słowników przyjęć i czeka na odblokowanie zgodnie z tą procedurą.
