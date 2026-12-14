# Porównanie zaimplementowanego sposobu na różnych zestawach danych 
Proszę o uporządkowanie różne modele LLM, sam wyliczam swój porządek i obliczam współczynnik korealacji liniowej Spearmana. 
## test set 1 
Against Gemini Neon. 
test set: 

```py 
"""dom woda okno trawa most szkoła
żółtodziób hipochondryk brzuchomówca tchórz zmierzch wachlarz
bezszelestny mrzonka grząski kombajn pociąg błażeństwo
gwóźdź krzew rzeźnik kwiat liść deszcz
wróżba hałas orzech chmura burza stół""" 
``` 

moje wyniki:  
```py 
|---:|---|---:|---|---|---:|
| 1 | wachlarz | 95.4 | wachlasz | OTHER |+2.52 |
| 2 | hipochondryk | 93.4 | hipohondryk | CH_H |+2.47 |
| 3 | mrzonka | 73.0 | mrząka | NASAL |+0.64 |
| 4 | żółtodziób | 39.1 | żółtodziub | O_U |-0.44 |
| 5 | burza | 31.3 | busza | OTHER |-1.04 |
| 6 | gwóźdź | 9.9 | gwóździ | SOFTENING |-2.22 |
| 7 | bezszelestny | 7.1 | bezżelestny | OTHER |-2.59 |
| 8 | zmierzch | 5.3 | zmieszch | OTHER |-2.91 |
| 9 | orzech | 4.3 | oszech | OTHER |-3.21 |
| 10 | hałas | 3.8 | chałas | CH_H |-3.24 |
| 11 | błażeństwo | 2.3 | błaszeństwo | OTHER |-3.79 |
| 12 | stół | 2.0 | stuł | O_U |-3.87 |
| 13 | krzew | 2.0 | kszew | OTHER |-4.48 |
| 14 | chmura | 1.9 | hmura | CH_H |-3.98 |
| 15 | liść | 1.9 | lisić | SOFTENING |-3.98 |
| 16 | grząski | 1.5 | gsząski | OTHER |-5.13 |
| 17 | dom | 1.4 | dą | NASAL |-4.22 |
| 18 | tchórz | 1.3 | thórz | CH_H |-5.10 |
| 19 | wróżba | 0.5 | wrużba | O_U |-5.29 |
| 20 | brzuchomówca | 0.4 | bszuchomówca | OTHER |-6.41 |
| 21 | rzeźnik | 0.3 | żeźnik | RZ_Z |-5.96 |
| 22 | kombajn | 0.1 | kąbajn | NASAL |-7.43 |
| 23 | deszcz | 0.0 | deżcz | OTHER |-8.63 |
| 24 | szkoła | 0.0 | żkoła | OTHER |-8.57 |
| 25 | pociąg | 0.0 | pociong | NASAL |-9.11 |
| 26 | kwiat | 0.0 | kwiiat | OTHER |-12.91 |
| 27 | woda | 0.0 | — | — |— |
| 28 | okno | 0.0 | — | — |— |
| 29 | trawa | 0.0 | — | — |— |
| 30 | most | 0.0 | — | — |— |
``` 

gemini: 
``` 
1. **żółtodziób** — cztery pułapki w jednym wyrazie (`ż`, dwukrotne `ó` i ubezdźwięcznienie `b` na końcu do *p*).
2. **bezszelestny** — zbitka `z+sz` zlewa się w wymowie w jedno długie *sz*, co bez analizy budowy słowotwórczej prowadzi do błędu.
3. **hipochondryk** — jednocześnie `h` i `ch` w wyrazie obcego pochodzenia.
4. **brzuchomówca** — kumulacja `rz`, `ch`, `ó` oraz ubezdźwięcznienie `w` przed `c` (słychać *f*).
5. **gwóźdź** — krótki wyraz, w którym wymowa (*gwuść*) niemal w całości odbiega od zapisu (`ó`, `ź`, `dź`).
6. **tchórz** — trudna zbitka `tch`, `ó` oraz ubezdźwięcznione na końcu `rz`.
7. **mrzonka** — niewymienne `rz` oraz połączenie `on`, które ze słuchu brzmi jak `ą` (pułapka analogiczna do *mąka*).
8. **zmierzch** — `rz` przed `ch` ubezdźwięcznia się do *sz*, a na końcu występuje `ch`.
9. **wróżba** — zestawienie `ó` i `ż` bez prostej wymiany dla `ó`.
10. **grząski** — `rz`, nosówka `ą` oraz bezdźwięczne `s` (często mylone z *z*).
11. **wachlarz** — zarówno `ch`, jak i `rz` w jednym słowie.
12. **błażeństwo** — `ż` oraz `ń` przed `s` (zapisywane czasem jako *n*).
13. **krzew** — `rz` po `k` brzmi jak *sz*, a końcowe `w` ubezdźwięcznia się do *f*.
14. **rzeźnik** — `rz` w nagłosie oraz miękkie `ź` przed `n`.
15. **kombajn** — połączenie `om` przed `b` brzmi identycznie jak `ą` w słowach typu *dąb*.
16. **orzech** — dwie klasyczne trudności (`rz` i `ch`), choć słowo jest bardzo dobrze osłuchane.
17. **hałas** — niewymienne `h` na początku wyrazu.
18. **pociąg** — zmiękczenie `ci`, nosówka `ą` i ubezdźwięcznienie `g` na końcu (łatwe do sprawdzenia przez *pociągi*).
19. **chmura** — `ch` oraz `u`, ale bardzo wysoka frekwencja ułatwia zapamiętanie zapisu.
20. **burza** — `u` i `rz` w powszechnie znanym wyrazie.
21. **stół** — pojedyncza trudność (`ó`), łatwo sprawdzalna przez wymianę (*stoły*).
22. **deszcz** — zbitka dwuznaków `sz` i `cz` (w szybkiej mowie bywa upraszczana).
23. **kwiat** — ubezdźwięcznienie `w` po `k` (słychać *kfiat*) oraz zmiękczenie przez `i`.
24. **liść** — zmiękczenia `ś` i `ć` w wygłosie, zapis zgodny z wymową.
25. **szkoła** — jeden dwuznak (`sz`) i `ł`, brak niejednoznaczności.
26. **trawa** — zapis w pełni fonetyczny, jedynie zbitka `tr` na początku.
27. **most** — zapis w pełni fonetyczny ze zbitką `st` na końcu.
28. **okno** — krótki wyraz o całkowicie fonetycznym zapisie.
29. **woda** — dwie proste sylaby otwarte, pełna zgodność wymowy i pisowni.
30. **dom** — najkrótszy wyraz o całkowicie jednoznacznym, fonetycznym zapisie.
```

Współczynnik korealacji spearmana $p = 0.66$ (umiarkowany dodatni). 

## test set 2 

Przeciwko Chatowi GPT. 

test set: 
```
porzeczka filiżanka wahadło rzemiosło skuwka
marzenie hańba sprężyna korytarz zuchwałość
krużganek nastrój archiwum żarówka kaftan
próżnia gorączka zasuwka błahostka oranżada
rzeźba życiorys chrzciny pszczoła bagaż
przestwór dżungla hołota rzodki wybiórczy
```

moje wyniki: 
```
|---:|---|---:|---|---|---:|
| 1 | błahostka | 76.1 | błachostka | CH_H |+1.16 |
| 2 | zasuwka | 73.1 | zasówka | O_U |+1.00 |
| 3 | skuwka | 69.7 | skówka | O_U |+0.83 |
| 4 | wybiórczy | 48.5 | wybiurczy | O_U |-0.06 |
| 5 | hołota | 32.9 | chołota | CH_H |-0.74 |
| 6 | oranżada | 30.8 | oranszada | OTHER |-1.13 |
| 7 | rzemiosło | 27.5 | żemiosło | RZ_Z |-1.21 |
| 8 | chrzciny | 18.8 | chżciny | RZ_Z |-2.12 |
| 9 | wahadło | 18.6 | wachadło | CH_H |-1.48 |
| 10 | korytarz | 14.3 | korytasz | OTHER |-1.90 |
| 11 | porzeczka | 11.7 | pożeczka | RZ_Z |-2.24 |
| 12 | krużganek | 7.6 | króżganek | O_U |-2.81 |
| 13 | próżnia | 5.8 | prużnia | O_U |-3.24 |
| 14 | rzodki | 4.3 | szodki | OTHER |-3.16 |
| 15 | hańba | 4.1 | chańba | CH_H |-3.65 |
| 16 | nastrój | 3.6 | nastruj | O_U |-3.29 |
| 17 | bagaż | 3.4 | bagasz | OTHER |-3.76 |
| 18 | marzenie | 1.1 | maszenie | OTHER |-4.70 |
| 19 | sprężyna | 1.0 | spręszyna | OTHER |-4.66 |
| 20 | życiorys | 0.7 | rzyciorys | RZ_Z |-5.04 |
| 21 | rzeźba | 0.6 | szeźba | OTHER |-5.22 |
| 22 | zuchwałość | 0.5 | zóchwałość | O_U |-5.72 |
| 23 | pszczoła | 0.4 | pszcząa | NASAL |-5.81 |
| 24 | archiwum | 0.3 | arhiwum | CH_H |-6.20 |
| 25 | żarówka | 0.1 | rzarówka | RZ_Z |-7.73 |
| 26 | przestwór | 0.0 | przestwur | O_U |-7.77 |
| 27 | dżungla | 0.0 | dszungla | OTHER |-9.08 |
| 28 | filiżanka | 0.0 | filiszanka | OTHER |-10.47 |
| 29 | gorączka | 0.0 | goronczka | NASAL |-10.71 |
| 30 | kaftan | 0.0 | — | — |— |
```

kolejność według ChatGPT: 
```
krużganek
rzemiosło
przestwór
wybiórczy
błahostka
chrzciny
zuchwałość
porzeczka
sprężyna
pszczoła
rzeźba
zasuwka
skuwka
hańba
próżnia
oranżada
życiorys
dżungla
wahadło
korytarz
filiżanka
gorączka
marzenie
nastrój
żarówka
bagaż
archiwum
hołota
kaftan
rzodki
```

$p = 0,32$ 

## test set 3 
Przeciwko claude sonnet 5.5; 

test set: 
```
szczęście przyjaciel rozstrzygnąć hierarchia trzmiel rzeźbiarz
dźwig źrebię żołądź bezwzględny chrapać szczypiorek
ćwiartka uśmiech chociaż jeżeli podróż zdrój
wszechświat ogórek brzoza łódź ósmy kożuch
śmierć bąbel wąsy pierwiastek ażeby trzcina
```

moje wniki: 
```
| 1 | kożuch | 98.8 | koszuch | OTHER |+4.34 |
| 2 | bąbel | 96.2 | bombel | NASAL |+3.12 |
| 3 | rzeźbiarz | 68.0 | rzeźbiasz | OTHER |+0.68 |
| 4 | zdrój | 66.0 | zdruj | O_U |+0.66 |
| 5 | żołądź | 40.5 | żołądzi | SOFTENING |-0.39 |
| 6 | źrebię | 36.9 | źrebiem | NASAL |-0.66 |
| 7 | chociaż | 20.7 | chociarz | RZ_Z |-1.93 |
| 8 | hierarchia | 15.9 | chierarchia | CH_H |-1.92 |
| 9 | ażeby | 7.2 | arzeby | RZ_Z |-2.69 |
| 10 | łódź | 6.6 | łódzi | SOFTENING |-2.65 |
| 11 | trzcina | 5.4 | tżcina | RZ_Z |-2.92 |
| 12 | chrapać | 4.2 | hrapać | CH_H |-3.27 |
| 13 | dźwig | 2.3 | dziwig | SOFTENING |-3.90 |
| 14 | wąsy | 1.8 | wonsy | NASAL |-4.03 |
| 15 | trzmiel | 1.7 | tżmiel | RZ_Z |-4.11 |
| 16 | ogórek | 1.5 | ogurek | O_U |-4.21 |
| 17 | jeżeli | 1.3 | jeszeli | OTHER |-4.72 |
| 18 | ósmy | 0.9 | usmy | O_U |-4.70 |
| 19 | rozstrzygnąć | 0.8 | rozstrzygnąci | SOFTENING |-4.82 |
| 20 | ćwiartka | 0.4 | ciwiartka | SOFTENING |-5.49 |
| 21 | brzoza | 0.3 | bszoza | OTHER |-6.28 |
| 22 | podróż | 0.1 | podruż | O_U |-6.83 |
| 23 | uśmiech | 0.0 | uśmiecch | CH_H |-8.58 |
| 24 | szczęście | 0.0 | szczęściie | OTHER |-9.39 |
| 25 | przyjaciel | 0.0 | przyjaciiel | OTHER |-8.80 |
| 26 | szczypiorek | 0.0 | rzczypiorek | OTHER |-9.11 |
| 27 | wszechświat | 0.0 | wrzechświat | OTHER |-10.34 |
| 28 | pierwiastek | 0.0 | pierwiiastek | OTHER |-11.38 |
| 29 | śmierć | 0.0 | śmiierć | OTHER |-11.87 |
| 30 | bezwzględny | 0.0 | bezwzglemdny | NASAL |-15.10 |
```

kolejność wg claude: 
```
rozstrzygnąć
szczypiorek
trzmiel
źrebię
dźwig
żołądź
rzeźbiarz
hierarchia
bezwzględny
szczęście
wszechświat
chrapać
zdrój
kożuch
brzoza
ażeby
jeżeli
ćwiartka
trzcina
przyjaciel
pierwiastek
podróż
chociaż
ogórek
łódź
uśmiech
śmierć
ósmy
bąbel
wąsy
```
$p = 0,08$ 

## inny rodzaj testu 

zbiór słów trudnych: 
``` 
gżegżółka
hoży
prószyć
rzeżucha
skuwka
sufrażystka
strużka
chaszcze 
chomąto 
cherlawy  
```
10 słów zwyzajnych: 
