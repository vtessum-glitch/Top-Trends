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
- EV ≥ +3 % ved Bet365.
- Estimat ≥ 50 %.
- EV skal stadig være ≥ 0, når estimatet sænkes med halvdelen af usikkerheden.
- Datastyrke mindst «God».
- Bet365 må højst betale 3 % under Pinnacles fair pris.
- Rangering: EV (loft 15 %), sandsynlighed, datastyrke og enighed mellem modeller. Der trækkes fra for kilder, der peger imod. En meget høj EV på svagt grundlag kommer derfor ikke automatisk øverst.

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

### Hvad findes ikke endnu
- Der er ingen historiske odds. `oddshist/` begyndte at samle Bet365- og Pinnacle-odds 5. dec. 2026.
- Derfor kan EV-grænsen (+3 %) og 80 %-grænsen endnu ikke backtestes med rigtige odds. Der er ikke opfundet backtestresultater.
- En rigtig backtest kan laves, når der er samlet nogle måneders odds.

### Første kørsel (5. dec. 2026, 963 mulige bets for 6.–7. dec.)
- **Value:** 2 bets (Getafe over 4,5 egne hjørnespark +9 %, Lazio over 5,5 egne hjørnespark +6 %).
- **High probability ved 80 %:** 0 bets.
  - Ved 75 % ville der være 3 bets, alle til odds 1,20–1,22 og med EV omkring −6 til −7 %.
  - Årsagen er matematisk: odds på 1,20 svarer til 83 % med margin og ca. 79–80 % uden. Et markedsforankret estimat når kun 80 %+, når markedet selv næsten er der.
  - Bets på 1,30+ med 80 %+ vil derfor være sjældne. Når de dukker op, vil de typisk have positiv EV og også kvalificere sig som value bets.
