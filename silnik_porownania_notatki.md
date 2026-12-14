filmweb reviews Inarolksi) 
BanPl -- wpisy z wykopu 
(to gowno z twittera) 
polemo2 -- generalie recencje  

--- 

to co najpierw zrobić? 
Zaprojektować i opisać format błędu 
opracować testy 
zrobić scoring swojego rozwiązania  

Zakładamy że wzorzec jest zapisany alfabetem polskim, nie używamy żadnych francuskich czy innyuch liter  
(póki co) 




Błąd zapisu słowa 
	Wiele klasycznych błędów: 
		rz/ż, ch/h, ó/u 
	nosowe: 
		ę/e, ę/em, ę/en, ę/ą, ą/oł, ą/a, ą/om, ą/on, ą/o
	problemy z ze zmiękczaniem: 
		ć/ci, dź/dzi, ń/ni, ś/si, ź/zi
	
	drz/dż, drz/dsz 
	
	problemy z polskimi literkami:
		 ć/c, ł/l, ń/n, ó/o, ś/s, ź/z, ż/z 
		

ąbcćdefghijlłmnńóp
	
Błąd interpunkcyjny: 
	Pominięcie znaku, 
	Dodanie zbędnego znaku, 
	Zamiana znaku na inny interpunkcyjny
	Błęde miejsce znaku 
	Zamiana kolejności znaków
	Błędne użcyie cudzysłowiu
Lista znaków: kropka, przecinek, średnik, dwukorpek, wykryknik, wielokropek, myślnik, łącznik, nawiasy, cydzysłowy 

Błąd setmentacji tekstu: niekoniecznie vs nie koniecznie, połączenie albo rozdzielenie słowa. 

Błąd wielkości litery:  A/a, B/b...

Interpretacja innych błędów: 
Pominięcie litery, dodanie litery, zamiana litery, przestawienie litery, powtórzenie wyrazu, pominięcie wyrazu, dodanie wyrazu

Jak ja dokładnie chcę liczyć te błędy? 

'rzułf', 'rzółf', 'rzółw', 'żółw' chyba chcę mieć tam 3 2 1 0. 

'wogule', 'wogóle', 'w ogóle' 2 1 0 

'kladlbym', 'kładłbym' 1 0 

'przerpaszam', 'przepraszam' 1 0 (zamiana liter) 
'przerpasam' czy to jest 1, 0 czy co? 

Inny błąd zapisu: pominięcia, powtórzenia, zamiany znaków itp 

Akceptujmy wielokrotne spacje, nic nie zmieniają. 

Ogólny mój pomysł jest taki aby: 
+ zliczać 'rozpoznane' błędy ortograficzne 
+ osobno zliczać słowa z 'innymi' literówkami jak zamiana dwóch znaków, brakująca literka itp. Wynik to może być np A + B albo 2*A + B, to jest już do ustalenia później. To teraz do projektu potrzebuje solidnej funkcji oceniającej gdzie to wszystko będzie zaimplementowane. 


np: 

Paczka 1: 
Wzorzec: 
"Nie wierzcież, że to klechda czy humbug." 
Kandydat: 
"Nie wierzcierz, że to klechda czy humbug." 1 blad ortograficzny (konkretniej zidentyfikowany rz/ż) 

"Nie wierzcież, że to klehda czy humbóg." 2 bledy ortograficzne

"Nie wierzcież ,że to klechda czxy humbug." 1 blad interpunkcyjny, 1 literówka 

"nie wierzcież że to klechda czy humbug." 1 blad wielkosci liter, 1 blad interpunkcyjny


"Nie wierzcież, żeto klechda czy humbug." 1 blad segmentacji 
