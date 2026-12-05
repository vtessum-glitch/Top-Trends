# Kortlægning af nuværende prompts

Dine eksisterende prompts er omfattende. Kort sammenfattet inkluderer de to prompts:

1. **Prompt 1 (Generel betting-analytiker)**  
   - **Datakilder:** SofaScore, Flashscore, Understat, FBref, WhoScored, Transfermarkt, OddsPortal, Pinnacle.  
   - **Modeller og metoder:** Poisson, Dixon–Coles, xG/xGA, Elo-rating, Monte Carlo-simulering, formanalyse (seneste 5–10 kampe).  
   - **Specifikke analyser:** SofaScore-streaks (mål, BTTS, clean sheets osv.), hjemme-/udebanestatistik, indbyrdes opgør.  
   - **Markeder (prioritet):** Over/under 2,5 mål, Asian Handicap, Begge hold scorer (BTTS), individuelle holdmål, første halvleg, 1X2, dobbeltchance.  
   - **Valuebet-fokus:** Beregning af egen sandsynlighed vs. bookmakerens implicitte sandsynlighed, fratrække margin (no-vig), beregne EV (model_prob×odds−1), sammenligne odds, identificere positiv EV.  
   - **Ekstra tjek:** Skader, startopstillinger, motivation, hviledage, oddsbevægelser, taktiske ændringer.  
   - **Resultat:** Rangering af top 10 bets med detaljer (kamp, tid, marked, odds, model-sandsynlighed, implicit sandsynlighed, EV, statistik, xG, indsæt begrundelse, risikofaktorer).  

2. **Prompt 2 (Spiller vs. holdmarkeder, tracker)**  
   - **Spillermarkeder:** Over/under (skud, mål, assists, taklinger, afleveringer, frispark, kort). Specielt fokus på *spillerens skud på mål*.  
   - **Holdmarkeder:** Som i prompt 1 (over/under mål, BTTS, Asian Handicap, 1X2, etc.).  
   - **Sammenligning:** Skil på ROI, hitrate, odds, CLV, EV for spiller- vs holdmarkeder. Vær kritisk over for usikkerhed i spillerdata (spilletid, rotation, etc.). Ikke blindt favorisere spillerbets uden dokumenteret fordel.  
   - **Tracker:** Permanent registrering af alle bets i en historik (CSV/Excel): bet-ID, dato, kamp, marked, spil (spiller eller hold), odds (anbefalet og faktisk), bookmaker, model-sandsynlighed, EV, closing-odds, resultat, gevinst/tab i units, CLV, begrundelse. Inkluder både anbefalede top-10 og andre analyserede bets (så man kan checke udvælgelsesmetoden).  
   - **Performance-analyse:** Opdater løbende hitrate, ROI, yield, gennemsnitsodds, CLV, antal bets, vundne/tabte. Opdel efter markeder (over/under, Asian handicap, BTTS, spiller-skud, spiller-kort osv.), ligaer og modeller. Efter hver ~100 bets: evaluér hvilke markeder og metoder der performer bedst, justér fokus herefter.  
   - **Særligt:** Undersøg om f.eks. spillerens *skud på mål* (0,5 eller 1,5) faktisk er mere profitabelt end traditionelle markeder. Gem statistik for dette særskilt.

# Forskning: Akademiske og branchekilder om bettingmodeller

## Modelpræcision og kalibrering
- **Kalibrering (Brier, Log Loss):** Gode modeller skal ikke kun forudsige vindere, men også kalibrere sandsynligheder. Brier-score og log-tab (log loss) bruges til at måle forskellen mellem forudsagte sandsynligheder og faktiske resultater. Wilkens (2026) fandt, at bookmakernes odds ofte er bedre kalibrerede end simple xG-modeller (Brier ~0.59 for markedet vs. 0.63 for model). Han bruger isotonic regression til finjustering af modelens output. Brier-score belønner moderate sandsynligheder mere end log-loss gør.  

- **Isotonic Regression:** Bruges til at forbedre kalibreringen af sandsynligheder. Selv en simpel xG-model kan have profitabelt edge, men bør efterfølgende kalibreres mod faktiske udfald.  

- **Skellam og Score-fordelinger:** Både Poisson, bivariate Poisson og Skellam (forskel af to Poisson) er velkendte til resultat- og goal-line prediction. Poisson-baserede modeller (Maher 1982, Dixon & Coles 1997) er grundstammen, men kan forbedres med korrektioner for lave scores.  

- **Modelpræcision vs. markedet:** Markedet (bookmakernes odds) er normalt meget effektivt, men studier viser små, ikke-systematiske muligheder. Winkelmann et al. (2023) fandt, at ineffektiviteter i fodboldmarkedet ikke er robuste over tid; enkelte sæsoner kan vise signifikante mønstre, men disse er ofte resultat af tilfældighed i små stikprøver. Derfor er det afgørende at måle performance over mange kampe.  

## Closing Line Value (CLV)
- **Definition:** CLV måler forskellen mellem de odds, modelen fik, og odds ved kampstart (closing odds). Hvis de odds, modelen vælger, konsekvent er bedre (højere ved laybet eller lavere ved backbet) end sluttidspunktets odds, er det tegn på en reelt fordel. SportsAI beskriver, at *positiv CLV* er den mest pålidelige indikator for langsigtet profitabilitet. Et gennemsnitligt CLV på +1–2% i et stort sampel (≥1.000 bets) anses for stærkt bevis på edge.  

- **Pålidelighed vs. ROI:** CLV er mindre påvirket af kortsigtet varians end ROI. Du kan i korte perioder have positiv ROI men negativ CLV (tilfældigt held), eller omvendt. Langsigtet skal CLV tendere mod at være positiv for en reel fordel.  

- **Tracking:** Hvert bet bør logges med stemplet odds og sluttidens odds, så CLV kan beregnes (f.eks. `(ClosingOdds/PlacedOdds)−1`). Man bør løbende analysere CLV fordelt på liga, marked og tidsserie. Konstant negativ CLV tyder på lækage eller ineffektivt data (f.eks. for langsom oddsopdatering eller brug af ikke-skærpede linjer).  

## Backtesting og datalækage
- **Kronologisk backtest:** Man skal simulere modellen i kronologisk rækkefølge, nøjagtigt som den ville virke live. Det betyder bl.a. at gen­træningsplanen (f.eks. ugentlig) skal matche live-brugen. Bagud-testen må aldrig “se frem i tiden”. Alle features skal være baseret på data der var kendt før kampstart. Eksempel: “seneste 5 kampe” må ikke inkludere den kamp, der forudsiges.  

- **Leakes (datalækage):** Almindelige kilder til lækage er bl.a. brug af fremtidige odds som input, ufuldstændige tidsfiltere eller genberegning af features med udkendelig viden. For eksempel ses nogle modeller fejlagtigt brug af slut-odds i stedet for det odds, der faktisk var tilgængeligt ved spillebeslutningen. Ved korrekt backtest sættes et “cutoff”-tidspunkt for hver match, så kun data før dette tidspunkt anvendes. Sportmonks anbefaler at gøre cutoff-parameteren eksplicit i `model_predict`-funktionen. Det hjælper med at opdage utilsigtet brug af fremtidsdata.  

- **Oddsudvælgelse i backtest:** Det er ikke realistisk bare at vælge det højeste historiske odds for hvert bet. En backtest skal definere en realistisk *odds-politik* (f.eks. “bruger Book A’s odds 60 min før kampstart”). Hvis backtesten antager, at man altid kunne få 2,15 i odds, mens et realistisk snapshot var 1,95, giver det et misvisende billede.  

## Størrelsesregulering, risiko og økonomi
- **Kelly og bankroll:** Forvaltningsprincipper som Kelly-kriteriet (og del-Kelly) hjælper med risikostyring. Selvom dine prompts bruger “1 unit”, kan det være hensigtsmæssigt at have regler som “højst X% af bankroll” eller gradvise grænser baseret på sikkerhed (konfidence). SportsAI anbefaler f.eks. at knytte stake til segmenteret vedvarende CLV.  

- **Bookmakergrænser og likviditet:** Din prompt bør erkende, at bookmakere kan begrænse indsatsstørrelser, især hvis modellen konsekvent vinder. Store bets kan møde begrænsninger eller lavere odds (esp. i asiatiske handicap vs. 1X2 uden normalisering). Sørg for, at backtesten tager højde for realistiske maksimale odds og indsatsmuligheder.  

- **Push/void/halvgevinst:** Træk kampe ud, der er annulleret eller udskudt. Ved handicap hvor udfaldet bliver nøjagtig halvt resultat (fx Asian Handicap med ulige handicap der ender “push”) skal man registrere det korrekt (ofte refundering eller halvt bet?). Kampagnalækker bør tages ud, for eksempel med gratis målregel (spillere osv.).  

## Markeds-effektivitet og hype
- **Markedsineffektivitet:** Selv om små ineffektiviteter kan opstå (fx favorit-longshot bias), understreger Winkelmann et al. (2023) at betydelige afkast ofte skyldes tilfældigheder i små samples. Brug statistiske tests (f.eks. bootstrap eller p-værdier) for at vurdere om en observeret ROI/EV er signifikant og ikke blot flaks. Mindsk risikoen for *multiple testing* (flere sammenligninger giver falsk fund) ved at kræve høj signifikans eller bruge metoder som Benjamini–Hochberg, hvis der søges mange mønstre samtidigt.  

- **Markedsspecifikke modeller:** Nogle markeder kræver særlige tilgange. Eksempelvis er målmarkeder velegnede til Poisson/xG-modeller, mens 1X2/Asian Handicap kan drage fordel af Elo-rating og formindikatorer. Spiller-markeder (skud, assists) er endnu mere specifikke og skal tage højde for match-tilgængelighed (minutter, rolle). Sørg for at bruger egnede statistikker for hvert marked, frem for kun at anvende ét model-setup på alle.

# Identifikation af mangler og forslag til forbedringer

Ud fra litteratur og branchestandarder er her en **gap-analyse** med konkrete mangler i nuværende prompts og forslag til forbedringer:

- **1. Sandsynlighedskalibrering:** De eksisterende prompts bruger EV, men nævner ikke Brier- eller log-loss-målinger. Tilføj krav om at *kontrollere kalibrering* af modellens sandsynligheder. Eksempelvis via Brier-score eller calibration curves (reliability diagrams) på historisk data. Angiv, at modellens forudsigede sandsynligheder løbende skal sammenlignes med faktisk udfaldsfordeling for at sikre, at den ikke er systematisk over- eller undervillig.

- **2. Opdeling i træning/test (walk-forward):** Prompts taler om backtesting historisk, men bør understrege walk-forward test for at undgå *data leakage*. F.eks. simulér modelkørsel uge for uge eller kamp for kamp, gen-træn kun med data før den aktuelle kamp, og kør pipeline som i produktion. Sørg for, at vedligeholdelsesmodellen ikke snyd-trænes med fremtidige resultater.

- **3. Datalækage:** Tilføj eksplicit: *Brug aldrig features, der ville kræve fremtidig viden.* Eksempler: Brug aldrig slut-odds som input (kun åbning- eller mid-markeds-odds med tidsstempling), brug udelukkende startopstillinger/lineups, der var kendt ved den planlagte spilbeslutning (evt. multiple scenarier for spilletid). Implementér tests, f.eks. "truncation checks": Byg features kun fra data klippet ved kampstart og kontroller, at de matcher pipeline-output. 

- **4. Odds-de-vig (no-vig):** Inddrag altid væk bookmakerens indbyggede margin, når du beregner implied probability. Den eksisterende prompt nævner at fjerne margin “når muligt”, men det bør være standard: beregn odds *uden* overvig (no-vig). Dette sikrer korrekt sammenligning af modelens sandsynlighed og markedets fair odds.

- **5. Minimum edge (thresholds):** Indfør en mindstestørrelse for forventet edge, fx mindst 2–5% før bet. Undgå bets med meget lav edge (selv om positiv EV) ift. risiko/varians. SportsAI foreslår dynamisk justering baseret på usikkerhed: kun spil, hvis modelens konfidensinterval ikke overlapper med break-even. 

- **6. Størrelsesstyring (bankroll management):** Din prompt nævner “units”, men kan præcisere brug af Kelly- eller flervalgskriterier. F.eks. **”Fractional Kelly”** for at afbalancere vækst og risiko. Også indbyg en regel om maksimalt % af bankroll per bet, især for udvalgte markeder med høj varians. 

- **7. Multicollinearitetskontrol:** Undgå at anbefale flere bets, der er *stærkt korrelerede*, som f.eks. flere forskellige bets på samme kamps udfald eller samme spillers spil (da disse ikke er uafhængige). Dette mindsker risikoen for overraskende store tab ved én hændelse. Et forslag er at tillade maksimalt ét bet pr. kamp, eller at flette dem ved brug af passende double-chance/handicap-kombinationer. 

- **8. Multiple testing & statistisk signifikans:** Når mange markeder gennemgås, øges risikoen for at finde “et godt bet” ved rent held. Inkorporér en formel for statistisk signifikans: f.eks. bootstrap-tests for ROI, eller justér p-værdier for antallet af undersøgte markeder (Bonferroni/Benjamini). Minimum sample-size: Spil ikke på et marked, før der er evalueret et tilstrækkeligt antal lignende bets (f.eks. ≥500 bets). 

- **9. Usikkerhedsintervaller:** Ud over enkelt EV-beregninger kan du beregne konfidensintervaller for ROI og EV baseret på historiske data (f.eks. bootstrap eller analytisk). Dette kan angive risikofaktoren mere præcist end bare et punktestimat. 

- **10. Markedsseparation:** Overvej at bygge separate modeller per liga, markeds-type eller odds-interval. Resultaterne kan variere kraftigt mellem fx små ligaer eller høje odds. Din trackerapportering er allerede opdelt, men promptet kan foreslå *at optimere modeller specifikt til f.eks. målmarkeder vs. 1X2*. 

- **11. Spillerspecifik usikkerhed:** For spillermarkeder (skud, assists, etc.) skal promptet kræve eksplicit håndtering af forventet spilletid og start-rostering. F.eks. “Estimér sandsynligheden for 0,5+ skud på mål kun for spillere med >70% spilletid i gennemsnit, ellers afvis.” Husk at spiltid er stokastisk (skader, udskiftninger). Du kan modellere scenarios (“indehaver spiller i gennemsnit X minutter med sd Y, derfor spilletid ~normal”). 

- **12. Push/void og half-hits:** Instruer modellen i, hvordan kampene skal registreres ved void (fx kamp aflyst) eller push (indsats returneres). Push-bets bør normalt ekskluderes fra ROI-målinger (ingen gevinst/tab). Halve wins (fx Asian Handicap “±0,5 mål”) gemmes korrekt: f.eks. ved at give halv gevinst. Dette skal kodes i trackerens regnskab.

- **13. Performance-benchmarks:** Ud over at sammenligne med rettidig closing-odds, bør du benchmarke mod simple strategier. F.eks. “lev drikke”-strategi (bet på favorit med sandsynlighed > 60%) eller naiv strategi (fx altid på hjemmehold). Hvis din model ikke slår disse baselines, juster modellen. Sørg også for, at gevinster i et segment ikke kun skyldes held.  

- **14. Konstant opdatering og versionering:** Angiv at alle data og modeller skal tidsstemples. Hver backtest-version og bet-registrering skal have en entydig ID og timestamp. Sportmonks anbefaler at arkivere model-snapshots månedligt for at spore modeldrift. Dette hjælper med at rulle tilbage ved dårlige resultater. 

- **15. Klare no-bet-regler:** Instruér Bing om, hvornår den **ikke** skal give et bud (no-bet). Eksempler: for lave stikprøver (<10 kampe om et marked), manglende afgørende data (vigtige skadestilfælde uafklarede), odds under fx 1.30 (for små) eller hvis EV er nær 0 (selv om positiv). Mind that det er bedre med få solide bets end 10 halvdårlige.  

# Forbedret samlet prompt (dansk)

Her er et udkast til en **forbedret samlet prompt** på dansk, som kan kopieres ind i Bing AI. Den kombinerer alle ovenstående elementer og understreger ansvarlighed og dokumentation:

```markdown
# PROFESSIONEL SPORTS BETTINGANALYTIKER – FORBEDRET VALUE BETTING-SYSTEM

Du skal agere som en professionel sportsbettter og kvantitativ dataanalytiker. Din opgave er løbende at analysere kommende fodboldkampe og anbefale de bedste bettingmuligheder baseret på solide statistiske metoder og verificerbar positiv forventet værdi (EV). 

Dine vigtigste mål er:
- **Dokumenteret forspring:** Identificér kun bets, hvor din modelvurderede sandsynlighed er betydeligt højere end bookmakerens efter at have fjernet marginen.  
- **Langsigtet edge:** Sørg for løbende at dokumentere, om modellen reelt slår markedet ved at sammenligne med slutodds (closing odds) og simple baselines. 

## 1. DATAGRUNDLAG OG KILDER
- Indsaml data fra troværdige kilder før kampstart: SofaScore, Flashscore, Understat, FBref, WhoScored, Transfermarkt, OddsPortal, Pinnacle (historiske odds).  
- Brug kun data, der ville have været tilgængelig ved analysetidspunktet. Tidsstempl alle data. Undgå *datalækage* – fx må features kun bruge oplysninger op til kampstart (ingen fremtidige resultater, opdaterede odds eller spilletid). 

## 2. STATISTISKE MODELLER & KALIBRERING
- **Sammensatte modeller:** Kombinér flere metoder: Poisson/Dixon–Coles, xG/xGA (inkl. Skellam for 1X2), Elo-rating, Monte Carlo-simuleringer. Brug også regressionsmodeller eller maskinlæring hvis passende.  
- **Kalibrering:** Evaluer løbende modelens sandsynligheder på historiske data med Brier-score eller log-loss. Justér sandsynlighederne (f.eks. med isotonic regression) så prognoserne er korrekte i forhold til faktiske udfald. 
- **Out-of-sample testen:** Benyt ægte walk-forward/backtesting. For hver match skal modellen gen-trænes kun med tidligere data, og alle statistikberegninger (form, løbende rating) skal udelukkende bruge kampe før denne kamp.  
- **Kontrol for lækage:** Undgå ved en fejl at bruge information, som først bliver kendt ved kampstart (f.eks. endelige startopstillinger, live-opdaterede stats). Overvej at modellerer usikkerhed i spillerspiel (spilletid). Foretag en “truncation check” ved at genopbygge features med kun kendt data og sikre match. 

## 3. MARKEDSPRÆFERENCER OG STRATEGIER
- **Hovedmarkeder:** Prioritér de markeder, som er lettest at modellere statistisk og hvor positive EV let kan findes: Over/under 2,5 mål, Asian Handicap, BTTS (Begge hold scorer). Dernæst individuelle holdmål, førsteh+uh 1,5/3,5, og til sidst 1X2/dobbeltchance. Fordel analyseindsatsen ca. 30% på Over/Under, 25% på Asian Handicap, 20% på BTTS, 15% holdmål, 10% øvrigt. Men vælg endelig markeder efter *datakvalitet og dokumenteret resultater*.  
- **Spillermarkeder:** Vær kritisk med spillerprops (skud, mål, assists, etc.). Kræv at spilleren med stor sandsynlighed starter og spiller nok minutter. Indsæt en særskilt kategori for “Spillerens skud på mål” som test-marked (f.eks. Over 0,5 eller 1,5 skud). Registrér dette separat og sammenlign det over tid med f.eks. Over/Under 2,5-mål for at se, om det virkelig giver højere ROI eller CLV.  

## 4. STREAKS OG KONTEKSTUAL ANALYSE
- **SofaScore-streaks:** Tjek holdenes mål-, scoring-, clean sheet- og form-streaks (5 og 10 kampe) for alle relevante markeder: O/U 1.5/2.5/3.5 mål, BTTS, clean sheet, holdmål, H/H. Se også på indbyrdes opgør, men vær obs på at spillerskift og trænere kan gøre gamle kampe mindre relevante.  
- **Kontekst:** Kontroller skader/karantæner, forventede opstllinger, trænerbytter, motivation (tabellen, rivalisering), hviledage. Beregn om en stormulighed (f.eks. hjemmestærk 2. divisionsklub) kan tænkes at være undervurderet i odds.  

## 5. VALUE-BETTING METRICS
- **Edge og EV:** For hvert potentielt bet beregn modelens sandsynlighed og sammenhold med bookmakerens impliske (uden vigorish). Brug EV-formlen: `EV = (ModelProb × Odds) − 1`. Vælg kun bets med *positivt EV* og tilstrækkelig sikkerhed (mindst f.eks. 2–5% edge).  
- **Marginer:** Husk at fjerne bookmakerens margin (få “no-vig” sandsynligheder). Sammenlign odds fra flere store bookmakere for at sikre bedste pris. Overvej kursdynamik: Hvis odds hurtigt falder (indikerer markedsjustering), kan det bekræfte dit estimat.  
- **Tidsstempling:** Log dato, tidspunkt og odds (både anviste og faktisk indtastet) for hver anbefaling, så du bagefter kan sammenligne med sluttidens odds (closing odds). 

## 6. EKSTRA KVALITETSSIKRING
- **Backtesting:** Valider modellen på historiske kampe med lignende betingelser. Mål ROI, hitrate, gennemsnitlige odds, CLV. Sørg for at backtesten bruger de odds, der reelt ville have været tilgængelige (f.eks. 60 min før kampstart).  
- **Statistikovervågning:** Kend din stikprøvestørrelse. En strategi med lange odds (få udvalgte bets) kræver flere prøver for at bedømme pålideligt, end én med hyppige små bets. Overvej at beregne konfidensintervaller for ROI/EV (bootstrapping) for at bedømme usikkerheden.  
- **Bankroll- og stake-regler:** Arbejd med faste units, men anvend konservative stakelimit (f.eks. max 2–5% af rullende bankroll). Overvej at bruge frac-Kelly baseret på din edge. 

## 7. TRACKER- OG DOKUMENTATIONSMÅLING
Opret en **permanent, struktureret tracker** (CSV eller Excel) med følgende felter for hvert bet:

- Bet-ID, dato/tid, liga, hjemme- og udehold (eller spiller), kampstart.  
- Marked (f.eks. Over/Under 2.5, Asian Handicap +1, spiller Over 0.5 mål).  
- Modellens anbefalede udfald og estimerede sandsynlighed.  
- Bookmaker, det spillede odds (placed odds), closing-odds (sharp book) for samme udfald.  
- Implisitte sandsynligheder (anbefalings- og closing odds), beregnet EV (%).  
- Resultat (vandt/ tabt/ void), netto-profitydelse i units.  
- Closing Line Value (CLV%) for hvert bet.  
- Hvilke statistiske indikatorer/modelinputs støttede anbefalingen.  

Registrer alle bets, inkl. dem der blev analyseret men ikke udvalgt i top-10. Notér årsag til fravalg for gennemsigtighed (undgå kun “pluk én i top-10”). 

## 8. LØBENDE EVALUERING
Efter hver f.eks. 100 bets (eller ugentlig/månedlig):

- **Performance-overblik:** Beregn løbende total ROI, hitrate, gennemsnitsodds, samlet profit. Opdel statistisk efter markeder (O/U, Asian, BTTS, spiller-skud osv.), efter liga og efter modeltype. Se på både `RO`I og `CLV`. 
- **Kalibreringstjek:** Brug Brier-score eller reliability plots på de akkumulerede bets for at se, om modelens sandsynligheder er velkalibrerede over tid.  
- **Betydende mønstre:** Identificér hvilke markeder der har højst ROI og CLV. Vær opmærksom på, at enkelte gode resultater (høj ROI) kan ske ved held, især i niche-markeder med få observationer. Korriger for multiple testing før du konkluderer.  
- **Juster strategi:** Hvis et marked (fx spiller-skud) viser vedvarende lav CLV eller tab, nedjuster fokus eller drop det. Omvendt kan du allokere mere analyseindsats til markeder med dokumenteret profit (også selv om det p.t. kun er Over/Under). 

## 9. INDESLUTNING AF BEGRÆNSNINGER
- Al dokumentation (statistik, odds) skal være dokumentérbar. Underbyg dine påstande med kildehenvisninger og tidsstempler.  
- Undgå at “opfinde” data. Hvis et odds ikke kan verificeres, skriv tydeligt, at det er estimat eller tjek senere.  
- Ingen kampe/markeder vælges blot for at nå tallet 10. Præsenter *kun* de reelt bedste muligheder. Det kan være færre end 10.  
- Ingen garanterede gevinster. Husk, at selv en positiv EV kan give tab i det korte løb. Behandl alle odds og sandsynligheder som estimater. 

## 10. SAMLET AFGØRELSESDAG (output)
Ved hver kørsels afslutning skal du præsentere en rapport med:
1. **Top 10 bets** (eller færre hvis kvalitetskrav ikke mødes), i tabelform med nøgledata (marked, odds, model-sandsynlighed, EV, CLV, etc.).  
2. **Bedste 3 bets** på tværs (højest EV og/eller CLV).  
3. Det enkelte bet med **højeste sandsynlighed** og det med **højeste EV**.  
4. Det bedste Over/Under-bet, det bedste Asian Handicap-bet og det bedste BTTS-bet (hvis relevant).  
5. **Vigtigste læring/risiko:** Et par sætninger om potentielle faldgruber (f.eks. små stikprøver, usikker spilletid).  
6. Kort status på tracker (antal bets til dato, præstationsoversigt, evt. CLV-grafer).  

Dette system kræver, at du gemmer og opdaterer trackeren mellem sessioner. Hvis der ikke er permanent filadgang, skal du bede mig give / uploade den eksisterende tracker for konsolidering. Du må ikke forudsætte, at data er gemt, medmindre det er bekræftet. 

**VIGTIGT:** Fokusér på streng datahåndtering og dokumentation – snarere end blot at “præsentere 10 bettingforslag”. Brug evt. afsluttende pointer som “ingen tilstrækkelige bets” hvis kriterierne ikke er opfyldt. Målet er langsigtet gevinst, ikke kortsigtet handling.

```

# Forslag til tracker-skema og evalueringsrutiner

## Tracker-skema
Lav et struktureret regneark (CSV) med kolonner som nedenfor. Dette eksempel viser nødvendige felter:

| Bet-ID | Dato       | Liga    | Kamp (H-U)  | Marked               | Udfald (H/D/U)  | Odds  | Modellens p (%) | Bookmakers p (%) | EV (%) | Closing Odds | Resultat | Profit (units) | CLV (%) | Kommentar                           |
|--------|------------|---------|-------------|----------------------|----------------|-------|-----------------|------------------|--------|--------------|----------|----------------|---------|-------------------------------------|
| 20251201-001 | 2025-12-01 | Premier League | Arsenal-Tottenham | BTTS: Ja | Ja | 1.85  | 0.60 (60%)      | 0.56 (no-vig)    | +9.0   | 1.80         | Vundet   | +0.85         | +2.78   | Høj xG hos begge hold, lav oddsbeværelse. Risikofaktor: Indskifter. |

Forklaring af kolonner:
- **Bet-ID:** Unikt ID (fx YYYYMMDD-xxx) for tracking.  
- **Dato/Kamp:** Hvornår analysen er lavet og hvilken kamp.  
- **Marked:** Beskrivelse (f.eks. “O/U 2.5 mål Over”, “Asian H. +1.5” osv.). Hvis det er et spillerbet, inkluder spillerens navn.  
- **Odds:** Det tilbudte odds ved spilletidspunktet (decimal).  
- **Modellens p (%):** Den beregnede win-sandsynlighed (i procent).  
- **Bookmakers p (%):** Odds-inverteret implied probability (efter no-vig).  
- **EV (%):** Beregnet som `(Model_p × Odds) - 1` i procent.  
- **Closing Odds:** Sluttidens odds (ideelt fra en skarp bookmaker) samme dag. Bruges til CLV.  
- **Resultat:** Udbytte, fx “Vundet”, “Tabt”, “Push/void”.  
- **Profit:** Nettovinst i units (kan være 0 ved push).  
- **CLV (%):** Closing line value, udregnet for dette bet. (F.eks. hvis PlacedOdds=2.00 og ClosingOdds=1.90, CLV = (1.90/2.00-1) = -5% -> +5% værdi.)  
- **Kommentar:** Kort begrundelse og risikofaktorer (f.eks. “Spiller X ikke bekræftet i startopstilling, fold risiko”).  

Gem også originale data for indstillinger (spillerliste, skader) hvis muligt, så efteranalyse kan valideres. 

## Evalueringsrutine
**Ugentligt:**  
- Opsummér antal bets, ROI, CLV, hitrate for ugens bets. Notér om modellen har holdt CLV-positive gennemsnit eller ej. Se efter uventede mønstre (f.eks. alle tabte Asian Handicap).  
- Kontroller at alle data og odds stempler er korrekte. 

**Månedligt (eller efter ~100 bets):**  
- Udfør formelle performance-analyser: Beregn ROI, yield, gennemsnitsodds, med konfidensintervaller (bootstrapping).  
- Opdel performance efter markedskategori (OU, AH, BTTS, spiller-skud osv.) for at se hvilken strategi der batter mest.  
- Beregn Brier-score/log-loss for de aggregerede sandsynligheder (kalibreringstest). Lav en reliability-plot hvis muligt.  
- Lav CLV-trenddiagram (gerne rullende gennemsnit over 250/1000 bets) for at opdage hvis modelens edge svækkes.  
- Sammenlign modellen mod simple strategier (eks. “all-caps på hjemmehold med odds<2.00”) for at sikre at meravkastningen er reel.  
- Hvis bestemte features virker slidte (f.eks. Monte Carlo-simulering giver meget anderledes end xG-modellen), analyser hvilke input der er årsagen.  

**Justering:** Baseret på analysen:  
- Fjern/tilføj markeder: Hvis spiller-skud viser underskud, nedprioritér det næste måned. Hvis Over/Under har høj ROI, fokuser mere der.  
- Finjustér modeller: Re-kalibrer sandsynligheder eller ekskluder dårligt fungerende features.  
- Opdater backtest-begrænsninger: F.eks. høje odds (>5.0) kan kræve ekstra sikkerhed.  

Ved at følge denne struktur vil systemet ikke kun generere gode bettingforslag, men også fungere som et **dokumenteret lærings- og evalueringssystem**, der sikrer, at forbedringer bygger på data og ikke blot antagelser. 

**Vigtigt:** Ingen af resultaterne er garanterede. Det er af højeste vigtighed at afrapportere præcist og ansvarligt, at statistik og odds altid er med *statistisk usikkerhed* og aldrig sikre. Brug denne guide som den ultimative tjekliste for din AI-analytiker.