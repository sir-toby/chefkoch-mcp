# chefkoch-mcp

Fachbegriffe dieses Repos. Übergreifende Begriffe und die des Arbeitsablaufs stehen im `GLOSSARY.md` des Home-Repos.

**Kochbuch**:
Alles, was das angemeldete Konto auf Chefkoch gespeichert oder selbst angelegt hat, geordnet in Sammlungen. Im Code `cookbook`.
_Avoid_: Bibliothek, Favoriten

**Öffentliches Rezept**:
Ein Rezept, das jeder auf Chefkoch findet, mit numerischer id. Kann im **Kochbuch** gespeichert sein.
_Avoid_: Fremdes Rezept

**Privates Rezept**:
Ein selbst angelegtes oder importiertes Rezept im **Kochbuch**, nur für das Konto sichtbar, id beginnt mit `user-`.
_Avoid_: Eigenes Dokument

**Plus-Rezept**:
Ein **öffentliches Rezept**, das zum bezahlten Chefkoch-Abo gehört. Im Code `plus`.
_Avoid_: Premium-Rezept

**Arbeitszeit**:
Die Minuten, in denen man selbst etwas tut, ohne Back-, Koch- und Ruhezeit. Im Code `working_time`, in der Chefkoch-API `preparationTime`.
_Avoid_: Zubereitungszeit, Dauer, Gesamtzeit

**Treffer**:
Ein Ergebnis der Suche auf ganz Chefkoch. Im Code `Hit`.
_Avoid_: Resultat
