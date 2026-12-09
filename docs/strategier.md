# To strategier: Value bets og High probability bets

Indført 5. dec. 2026. Reglerne ligger i `scripts/deep.py`. Resultatet skrives til `good.json`, hvor hvert bet har feltet `cats` med `value` og/eller `hp`.

## Fælles grundlag (uændret)
- **Estimeret sandsynlighed:** Udgangspunktet er markedet uden margin. Pinnacle bruges, ellers Bet365 uden margin, og som sidste udvej Bet365 minus en anslået margin. De kalibrerede modeller (streak og Dixon-Coles) må kun flytte estimatet 30–40 % af afstanden og højst 8 procentpoint.
- **EV:** sandsynlighed × Bet365-odds − 1.
- **Break-even:** 1 / odds.
- **Bookmakerens implicitte sandsynlighed** er 1 / odds med margin. Den bruges aldrig som om den var uden margin.
- **Hårde regler:**
  - odds ≥ 1,20
  - nok kampe (ikke lille stikprøve)
  - spillere ≥ 70 min. i snit

## Nyt i beregningerne
- **Datagrundlag (`n`):** antal unikke kampe bag tallene. Det er hvert holds seneste 10 plus indbyrdes opgør. Hjemme- og udekampe er delmængder af de seneste 10 og tælles derfor ikke igen. For spillere er det antal kampe.
- **Usikkerhed (`unc`):**
  - Basis efter hvor markedet kommer fra: Pinnacle ±2 pt, Bet365 uden margin ±3 pt, anslået margin ±6 pt.
  - Dertil lægges 25 % af uenigheden mellem modellerne (`spread`).
- **Datastyrke (`str`):**
  - Stærk: n ≥ 18, spread ≤ 10 pt og Pinnacle-linje.
  - God: n ≥ 14 (spillere n ≥ 5) og spread ≤ 15 pt.
  - Svag: alt andet.

## VALUE BETS
Ændret 5. dec. 2026 efter backtesten nedenfor (Viktors valg). Value bygger nu kun på Pinnacle, ikke på vores modeller.
- Spillet skal have en Pinnacle-linje. Spil uden (fx spillerspil) kan ikke blive value.
- Alle kommende kampe med Pinnacle-linje gennemsøges, også spil som ikke klarer sidens streak-krav. Siden viser dem alligevel, når de står som value i `good.json`. Første kørsel med scannet: 6 value-bets mod 2 med den gamle regel.
- Bet365 skal betale mindst 3 % over Pinnacles fair pris (Bet365-odds × Pinnacles sandsynlighed uden margin − 1 ≥ +3 %). Det tal vises som EV.
- Pinnacles sandsynlighed ≥ 50 %.
- EV skal stadig være ≥ 0, når sandsynligheden sænkes 1 point.
- Hårde regler som før (odds ≥ 1,20, nok kampe).
- Rangering: EV (loft 15 %) og sandsynlighed.
- Indsats: 1/10 Kelly ud fra Pinnacles sandsynlighed, højst 2 units.
- Tidligere regel: modeljusteret estimat med EV ≥ +3 %. Den gav −10 % ROI i backtesten.

## HIGH PROBABILITY BETS
- Estimat ≥ 75 % (sænket fra 80 % den 5. dec. 2026 efter Viktors valg, fordi 80 % gav 0 bets).
- Odds ≥ 1,20 (1,30+ giver bonus i rangeringen).
- Estimat minus usikkerhed ≥ 70 %.
- Datastyrke mindst «God».
- Modellerne må højst være 15 point uenige.
- EV vises altid, også når den er negativ. Er EV negativ, står der også: "Du betaler for sikkerheden".

## Fælles
- Højst 10 bets pr. dag pr. kategori og ét pr. kamp pr. kategori.
- Der fyldes ikke op med svagere spil. Er der ingen kvalificerede bets, står kategorien tom.
- Det samme bet må gerne stå i begge kategorier. Så er det markeret med «Begge kategorier».

## Tracking
- Historikken logger `value` og `hp` som hver sin tilstand (`scripts/log_picks.mjs` → `scripts/history.py`).
- Et bet, der står i begge kategorier, får `both: true`.
- **Sammenligning** på siden og `strategier_samlet` i `performance.json` tæller hvert bet én gang.
- Profit og ROI regnes med 1 unit pr. spil, så strategierne kan sammenlignes direkte.
- Ældre tilstande (`best`, `d10`, `std`, `strict`, `mine`) er bevaret. Intet er slettet.

## Backtest og validering

### Hvad findes
`calibration.json` er en walk-forward-test uden datalækage på 1.252 afsluttede kampe uden odds. Den viser, hvor ofte modellernes høje sandsynligheder faktisk ramte:

| Marked | Model | Lovet (80 %+) | Faktisk | Kampe |
|---|---|---|---|---|
| Over 1,5 | streak | 87,5 % | 80,7 % | 817 |
| Over 2,5 | streak | 84,2 % | 67,0 % | 88 |
| Under 3,5 | streak | 83,4 % | 74,5 % | 98 |
| Begge scorer | streak | 82,6 % | 60,0 % | 55 |
| Over 2,5 | Dixon-Coles | 84,7 % | 78,0 % | 91 |

Konklusionen er, at en rå model-sandsynlighed på 80 %+ i praksis ofte kun rammer 60–80 %. Derfor bruger High probability det markedsforankrede estimat og ikke streak-procenten.

### Backtest med rigtige odds (5. dec. 2026)
`scripts/backtest.py` tester begge strategier på 40.798 kampe fra 16 europæiske ligaer, sæson 2019/20–2025/26, med Bet365- og Pinnacle-odds fra football-data.co.uk. Reglerne er de samme som i `deep.py`, og hver kamp forudsiges kun ud fra kampe spillet før den. Resultatet ligger i `backtest.json`.

Kun fire markeder kan testes, fordi det er dem, der findes historiske odds for: hjemmesejr, udesejr, over 2,5 og under 2,5 mål. Hjørnespark, spillerspil og de små ligaer (fx Superligaen og Eliteserien) kan ikke testes endnu.

| Strategi | Bets | Ramte | Forventet | Snitodds | Resultat (1 unit) | ROI | 95 %-interval | CLV |
|---|---|---|---|---|---|---|---|---|
| Value, gammel regel (model-EV ≥ +3 %) | 304 | 46,1 % | 54,4 % | 1,96 | −30,3 | −10,0 % | −21 % til +1 % | −0,6 % |
| Value, ny regel (Bet365 ≥ 3 % over Pinnacle) | 20 | 45 % | 56,8 % | 1,95 | −2,7 | −13 % | −57 % til +30 % | +2,3 % |
| High probability (≥ 75 %) | 122 | 84,4 % | 76,4 % | 1,22 | +3,4 | +2,8 % | −5 % til +11 % | −3,6 % |

CLV = hvor meget bedre oddsene var end Pinnacles lukkelinje. Det er det mest pålidelige tegn på en reel fordel, fordi det ikke afhænger af held.

Den nye value-regel giver kun 20 spil på 7 år i de fire store markeder, så resultatet siger intet om ROI. Til gengæld slår den lukkelinjen (+2,3 %), hvilket den gamle regel ikke gjorde. Bet365 afviger mest fra Pinnacle på hjørnespark og mindre ligaer, og det er dér, de fleste nye value-spil vil komme fra.

Fund:
- **Pinnacle rammer præcist.** Hjemmesejr: Pinnacle 43,1 %, faktisk 43,1 %. Over 2,5: 50,2 % mod 50,4 %.
- **Modellerne flytter estimatet den forkerte vej.** Når streak/Dixon-Coles siger højere end markedet, ramte det faktisk lidt lavere end markedet, og omvendt. Det gælder også uden kalibrering.
- **Kalibreringen skubber alt mod ca. 64 %** (fit a≈0,30, b≈0,54 er lavet på over/under og BTTS). Lave sandsynligheder bliver hævet, så både over 2,5 og under 2,5 i samme kamp får hævet estimat (snit 51,9 % + 51,8 %). Det skabte value, som ikke fandtes. Value bruger ikke længere estimatet, men High probability gør stadig.
- **Den gamle value-regel tabte** i 6 af 7 sæsoner. Højere EV-grænse (5 %, 8 %, 10 %) hjalp ikke. Derfor er reglen ændret.
- **High probability** er tæt på nul. Plus-resultatet er inden for tilfældighed, og spillene fik i snit 3,6 % dårligere odds end Pinnacles lukkelinje (CLV −3,6 %). På lang sigt forventes et lille tab. 80 %-grænsen gav 0 bets, 70 % gav −2,6 % ROI.
- Det eneste med positiv lukkelinje (CLV +2,4 %) er spil, hvor Bet365 betaler mindst 3 % over Pinnacles fair pris. Det er mest langskud (snitodds 7,7), så udsvingene er store.

Hent data og kør igen: `python3 scripts/backtest.py --hent hist/` og `python3 scripts/backtest.py hist/ backtest.json`.

### Hvad findes ikke endnu
- Historiske odds for hjørnespark, spillerspil, BTTS, andre målgrænser og de små ligaer. `oddshist/` begyndte at samle dem 5. dec. 2026, så de kan testes om nogle måneder.

### Første kørsel (5. dec. 2026, 963 mulige bets for 6.–7. dec.)
- **Value:** 2 bets (Getafe over 4,5 egne hjørnespark +9 %, Lazio over 5,5 egne hjørnespark +6 %).
- **High probability ved 80 %:** 0 bets.
  - Ved 75 % ville der være 3 bets, alle til odds 1,20–1,22 og med EV omkring −6 til −7 %.
  - Årsagen er matematisk: odds på 1,20 svarer til 83 % med margin og ca. 79–80 % uden. Et markedsforankret estimat når kun 80 %+, når markedet selv næsten er der.
  - Bets på 1,30+ med 80 %+ vil derfor være sjældne. Når de dukker op, vil de typisk have positiv EV og også kvalificere sig som value bets.

## Dommeranalyse – kort og frispark (december 2026)

Aktiveres automatisk for alle kortspil (samlede kort over/under) og spillerspil på kort og frispark.

**Data (API-Football, `scripts/fetch_af.py`):** den udpegede dommer står på kampen. For hver udpeget dommer findes hans seneste op til 30 kampe i de ligaer og UEFA-turneringer vi henter (denne og sidste sæson; kampprogrammerne gemmes i `refcache.json`). For hver kamp hentes kort (gule/røde pr. hold), fouls pr. hold, dømte straffespark og hvornår kortene kom (0–30, 31–60, 61+ min.). Spillernes begåede frispark hentes også. Forkortede navne (M. Oliver) kobles kun med det fulde navn, når det er entydigt.

**Model (`engine.js`):** forventede kort = ligasnit (hjemme/ude) × holdets egne kort × modstanderens "fremprovokerede" kort × dommerens faktor × kampens intensitet (`fx.mot.intF` fra motivationsanalysen, ellers 1). Hver faktor krympes mod ligasnittet: (sum + k × snit) / (n + k). Antal kort følger en negativ binomialfordeling. Frispark beregnes på samme måde. Parametrene (kT, kR, r) kalibreres walk-forward ved hver opdatering (`scripts/kortkalib.mjs` → `kortkalib.json` og `data_af.json.kcal`). Første kalibrering (9. dec. 2026, 979 kampe): dommeren forbedrer prognosen en smule, holdenes kortprofil næsten ikke (kraftig krympning); kun 33 kampe havde ≥ 5 tidligere dommerkampe, så dommerens vægt bliver mere præcis, når dommerhistorikken er hentet.

**Udvælgelse:** kortmodellen indgår som komponent K (vægt 0,30) i streak-modellen og som anden model i `deep.py` (i stedet for Dixon-Coles). Markedet (Pinnacle uden margin) er stadig ankeret. Et kortspil kan kun blive anbefalet, når dommeren er udpeget og har mindst 8 kampe med kortdata; i value-scannet afvises kortspil desuden, hvis kortmodellen ligger mere end 10 point under Pinnacle.

**Begrænsninger:** "frispark" = fouls i API-Footballs statistik. Bet365 har ingen linjer for samlede frispark i dataene, så der vises forventning og sandsynligheder, men ingen EV. Formatet på Bet365's spillerfrisparks-odds ("Player Fouls Committed") er ikke set endnu. Gule/røde, straffespark og korttidspunkter fyldes ud efterhånden som statistikken hentes igen. Indbyrdes kort vises, men indgår ikke i modellen.

## Kortspil markeres som usikre (9. dec. 2026)
Viktors valg efter auditten: kortspil (samlede kort og spillerkort) vises med konklusionen «Interessant, men utilstrækkeligt datagrundlag», også når de står som value. Grunden er, at det ikke er tjekket, om Bet365 og Pinnacle tæller røde kort og andet gule kort ens. Gør de ikke, er prisforskellen en regelforskel og ikke en fordel. Spillene logges og vises stadig, så CLV og resultater kan følges. Markeringen sidder i `verdict()` i `engine.js` og fjernes, når reglerne er tjekket.

## Margin fjernes med Shins metode (9. dec. 2026)

Pinnacles sandsynlighed uden margin regnes nu med Shins metode i stedet for proportionalt (deep.py `shin()`,
engine.js `TTE.shin`, samme tal på siden). Marginen ligger tungest på de lange odds, så favoritten får lidt mere.

Tjek på Pinnacles lukkeodds, 17.591 markeder (1X2 og over/under 2,5; 8 ligaer, 2022/23–2024/25, football-data.co.uk):

| Metode | Log-loss | Udfald ≥ 50 %: forudsagt / faktisk |
|---|---|---|
| Proportional | 0,81670 | 59,6 % / 61,2 % |
| Shin | 0,81637 | 59,9 % / 61,1 % |

Shin er en smule bedre kalibreret; begge undervurderer stadig favoritter lidt. Effekt den 9. dec.: 3 value-bets i stedet
for 2 (alle kortspil, så de vises stadig som usikre). To-vejs markeder får samme resultat som at trække halv margin fra hver side.
