# Moje smene 0.9.5 Beta — provera sinhronizacije

## Kako ponoviti izolovanu proveru

1. Na računaru sa Dockerom, Bashom i OpenSSL-om iz korena repozitorijuma pokreni `bash supabase/local-test.sh`. Skripta pravi internu mrežu, tri privremena servisa i jednokratni testni ključ. Ne prosleđuj stvarne naloge ni ključeve.
2. Skripta koristi PostgreSQL 16, Supabase Auth (GoTrue), PostgREST i lokalnu definiciju funkcije auth.uid() zasnovanu na potpisanoj sesiji. Pravi dva probna naloga i ispisuje pet rezultata. Na kraju zaustavlja svoje kontejnere. Ovo nije provera produkcione konfiguracije ili mrežnog prolaza Supabase.
3. Za testove aplikacije koristi `python -B -m unittest discover -s tests -v` uz Python, Playwright, Chromium, Git i OpenSSL. Potrebna je Git istorija sa verzijama 504ad7c i 520d3c4. Mrežni odgovori za naloge u ovim testovima su simulirani.

## Samo za nov, prazan testni Supabase projekat

1. U kontrolnoj tabli dobro proveri ime i identifikator testnog projekta. Ne koristi produkciju. U SQL Editor otvori New query, zalepi sadržaj test-schema.sql i pokreni ga jednom. Ako tabela postoji, prekini postupak. Skripta namerno ne menja postojeću tabelu.
2. U Table Editor proveri da tabela user_data ima jedinstveni user_id, data tipa jsonb, revision tipa bigint i updated_at. U odeljku za pravila pristupa proveri RLS i tri politike za čitanje, dodavanje i ažuriranje sopstvenog reda. Osnovna šema ne instalira postojeću funkciju za brisanje naloga.
3. Za ručnu proveru napravi zasebnu lokalnu kopiju aplikacije. Samo u toj kopiji zameni cloudURL i cloudKey URL-om i javnim publishable ključem testnog projekta. Podesi cloudRedirect i Auth Redirect URLs na isti lokalni testni URL. Nikada ne koristi service_role ili tajni ključ u HTML-u. Pokreni na zasebnom lokalnom portu i u dva nova profila pregledača. Koristi probne naloge.
4. Istim nalogom na dva uređaja promeni različite datume, zatim isti datum. Proveri spajanje, izbor za svaki sukob i rast revizije pri promeni. Drugim nalogom proveri da je istorija prvog nedostupna. Ne koristi stvarne smene.

## Pre primene na postojeću bazu

Potreban je pregled definicije tabele, tipova i ograničenja, svih privilegija i RLS politika, okidača za reviziju, funkcije za brisanje naloga i podešavanja Auth. Dovoljan je izvoz strukture bez redova, lozinki i ključeva. Pre migracije napravi rezervnu kopiju i vežbaj nad zasebnom bazom. Ne izvršavaj test-schema.sql na produkciji.

Zaštita od konkurentnog upisa zavisi od filtera user_id i revision u PATCH zahtevu i okidača koji povećava revision. RLS ograničava vlasništvo. Ne garantuje da svaki drugi klijent šalje filter verzije. Za obaveznu proveru verzije kod svih klijenata potrebna je koordinisana migracija na namensku funkciju baze i ukidanje direktnog UPDATE pristupa.

Broj neposlatih izmena predstavlja razlike u datumima, pojedinačnim poslodavcima i glavnim poljima podešavanja u odnosu na poslednju potvrđenu kopiju. Više izmena istog datuma broji se jednom. Brisanje svih smena na serveru može namerno zaustaviti automatsko spajanje. Pre ručnog izbora cele kopije proveri oba uređaja i preuzmi kopije na disk.
