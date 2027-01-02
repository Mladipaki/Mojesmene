# Moje smene 0.9.5 Beta — pojedinačni rezultati

## Chromium — 43 od 43

Prvih 29 testova pokriva dosadašnji rad aplikacije. Dodato je 14 testova. Svi podaci su izmišljeni. Odgovori Supabase u pregledaču su simulirani. Mobilni prikaz je emuliran.

1. Prošao — Dve kartice i poništavanje izmene (`test_tabs`)
2. Prošao — Prihvatanje i odbijanje sukoba istog datuma između kartica (`test_conflict`)
3. Prošao — Vraćanje obrisane smene posle drugog unosa (`test_undo`)
4. Prošao — Zadržavanje 10 dnevnih kopija (`test_daily`)
5. Prošao — Potvrda brisanja i povratak iz istorije (`test_clear_restore`)
6. Prošao — Popunjena lokalna memorija (`test_quota`)
7. Prošao — Neispravne datoteke (`test_bad_file`)
8. Prošao — Oba formata kopije iz 0.9.3 i ponovljen uvoz (`test_legacy`)
9. Prošao — Ponovno učitavanje bez interneta (`test_offline`)
10. Prošao — Istovremeno čuvanje različitih datuma (`test_simultaneous`)
11. Prošao — Prekid delimičnog uvoza (`test_partial_import`)
12. Prošao — Neuspeh pravljenja kopije (`test_failed_history`)
13. Prošao — Zastarela podešavanja u drugoj kartici (`test_preferences`)
14. Prošao — Sukob revizija tokom slanja (`test_cloud_simulated`)
15. Prošao — Izvoz, uvoz i vraćanje prethodnog stanja (`test_new_roundtrip`)
16. Prošao — Nepoznat poslodavac i poverljiva polja (`test_wrong_profile_and_secrets`)
17. Prošao — Poređenje sa 0.9.3 pri prelasku godine (`test_calculation_unchanged`)
18. Prošao — Nadogradnja sa 0.9.3, 5.478 unosa, tri poslodavca i 120 obračuna (`test_upgrade_and_wages`)
19. Prošao — Tri kartice i odbijanje prepisivanja (`test_three_tabs`)
20. Prošao — Unos dodirom i provera širine na tri veličine ekrana (`test_mobile`)
21. Prošao — Ažuriranje PWA keša sa 0.9.3 i offline učitavanje (`test_pwa`)
22. Prošao — Vraćanje svih 20 kopija iz istorije (`test_history_all`)
23. Prošao — Sukob brisanja i izmene po povratku na mrežu (`test_offline_conflict`)
24. Prošao — Odbijanje starije revizije (`test_stale_server`)
25. Prošao — Oporavak nakon prekida i neuspešnog poništavanja (`test_interrupted_restore`)
26. Prošao — Promena sadržaja bez povećanja revizije (`test_offline_revision_unchanged`)
27. Prošao — Zaštita od nestanka lokalnog zapisa (`test_offline_missing_key`)
28. Prošao — Upis bez mreže, ponovno otvaranje i spajanje sa simuliranim serverom (`test_real_offline_edit_and_merge`)
29. Prošao — Instalirana PWA iz 0.9.3 prelazi na 0.9.5 (`test_installed_pwa`)
30. Prošao — Dva nezavisna profila, mobilni i računarski, menjaju različite datume (`test_devices`)
31. Prošao — Izbor jedne smene uz zadržavanje drugih izmena i pravljenje kopija (`test_choose_date`)
32. Prošao — Izbor lokalne izmene naspram udaljenog brisanja (`test_delete_edit`)
33. Prošao — Prenos pojedinačnog brisanja (`test_delete_only`)
34. Prošao — Promena revizije dok korisnik bira verziju (`test_conflict_changed`)
35. Prošao — Odvojene odluke za poslodavca i satnicu (`test_employers_and_settings`)
36. Prošao — Tri simulirana dana bez interneta i broj neposlatih promena (`test_offline_days`)
37. Prošao — Prekid pre upisa i gubitak potvrde posle upisa (`test_failed_send`)
38. Prošao — Istek sesije i obnavljanje (`test_refresh`)
39. Prošao — Promena naloga, odvajanje kalendara i istorije (`test_switch_account`)
40. Prošao — Odgovor 503, čekanje 3 i 6 sekundi i oporavak (`test_backoff`)
41. Prošao — Prazna, oštećena, zastarela i tuđa kopija (`test_invalid_server`)
42. Prošao — Spajanje 3.500 postojećih i dve nove smene (`test_large`)
43. Prošao — Prelazak sa 0.9.4 uz očuvanje kopije i istorije (`test_upgrade_094`)

## Stvarna lokalna baza — 5 od 5

PostgreSQL 16, Supabase Auth i PostgREST u izolovanoj mreži, sa lokalno definisanom funkcijom auth.uid(). Svaka provera koristi samo privremene korisnike.

- OK 1 — anoniman pristup i upis pod tuđim ID odbijeni
- OK 2 — nalog B ne vidi, ne menja i ne briše podatke naloga A
- OK 3 — vlasnik i verzija zaštićeni
- OK 4 — od dva istovremena upisa iste revizije prihvaćen jedan
- OK 5 — obnovljena sesija ima pristup istom zapisu

## Granice provere

Nije izvršen test kompletnog Supabase CLI paketa, produkcionih pravila, stvarne sinhronizacije na fizičkom telefonu i računaru, Firefoxa, WebKita, Google Chrome-a ili stvarnog višednevnog prekida veze. Provera lokalne baze i test korisničkog interfejsa izvedeni su odvojeno.
