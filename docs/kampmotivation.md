# Kampmotivation (motivation.js)

Hver kampanalyse har en sektion **KAMPMOTIVATION** med motivation 1–10 for begge hold, kampens betydning
(Lav / Middel / Høj / Afgørende), hvad holdene har brug for, forventet taktisk tilgang, rotationsrisiko og
betydningen for bettingmarkederne.

## Data (dokumenterbart)
- **Fulde tabeller** fra API-Football (`stand` i data_af.json): placering, point, kampe, målforskel, form og
  **zonebeskrivelsen** for hver placering (fx "Promotion - Champions League", "Relegation - Championship").
- **Resten af sæsonens kampprogram** (`sched`): præcist antal kampe tilbage og resterende modstandere.
- Afsluttede kampe (første kamp i en dobbeltkamp), skader, startopstillinger, spillernes gule kort.
- Regler, som ikke står i data, står i `RULES` i motivation.js med kilde: UEFA-ligafasen (reglement 2026/27,
  art. 18) og Premier League. Ligaer med grundspil + slutspil er markeret.

## Sådan regnes det
- **Sikret / umulig** er kun matematisk sikkert: alle andre kampe (også samtidige) antages at falde værst/bedst ud,
  og **lige point regnes altid som usikkert**. Holdet regnes derfor aldrig som kvalificeret alene ud fra tabellen.
- For hvert åbent mål (titel, CL, Europa, nedrykning, top 8/top 24 i UEFA osv.) regnes, hvad sejr, uafgjort og
  nederlag i netop denne kamp betyder: *Skal vinde*, *Uafgjort er nok*, *Må ikke tabe*, *Sejr sikrer*.
- Motivation = vigtigste åbne mål × hvor tæt holdet er på grænsen × hvor langt sæsonen er. Et hold, der allerede
  er sikret ét mål, men stadig kan nå et andet (fx 1. pladsen), regnes ikke som umotiveret.
- Knockout: returkampe bruger den samlede stilling fra første kamp.

## Effekt på udvælgelsen
- Spil på at et hold vinder/scorer/ikke taber fravælges, når holdet har ≤3/10 og modstanderen ≥8/10.
- Spillerspil fravælges ved høj rotationsrisiko, indtil startopstillingen er kendt.
- `fx.mot.intF` (0,90–1,15) er intensitetsfaktoren, som dommer-/kortmodellen kan bruge.
- Målsandsynligheder ændres ikke: der er ikke målt en effekt, der kan bære det.

## Hvad data ikke kan
- Trænerudtalelser om rotation og holdets prioritering af turneringer findes ikke i datakilderne.
- Karantænegrænser varierer pr. liga; appen viser spillere med mange gule kort som advarsel.
- Tiebreak-regler er kun lagt ind for UEFA og Premier League; resten håndteres ved at lige point er usikre.
