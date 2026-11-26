# Skjuta en riktig omgång som blir facit (träningsdata)

1. Starta: `./start_real_session.sh` (i stället för `start.sh`).
   - Kameran spelas in runt varje skott, loggen sparas i `/data/skjutbana/real_session_logs/`.
   - Kräver minst 8 GB ledigt på /data (skriptet säger till annars). Cirka 35 MB per skott.
2. Välj spel i menyn. När spelet startar blir tavlan vit i ~1,5 s ("tavelkontroll") - vänta tills spelet syns.
   - Snögubbar på Charter gör kontrollen själv före första och efter sista skottet.
   - Övriga spel: kontroll när spelet startar och när du går tillbaka till menyn (ESC). F9 = extra kontroll när du vill.
3. Skjut. Gärna några avsiktliga bom och ett par skott på svåra ställen - de är lika värdefulla som träffar.
4. Gå tillbaka till menyn (tavlan blir vit en gång till). **Lappa inte tavlan förrän efter den vita bilden.**
5. Klart. Inatt kopplar nattkörningen automatiskt varje nytt hål till rätt skott och lägger in omgången i
   uppspelningen av riktiga skott. Resultat: `/data/skjutbana/nightly_real/LATEST.md`.

Bra att veta
- Ljushet: Inställningar > Ljushet (standard 0,5). Lägre = mörka partier ljusare = kameran ser hålen bättre.
- Om du byter bildkälla på projektorn: fönstret flyttas tillbaka och kalibreras om automatiskt när projektorn
  kommer tillbaka. Om bilden ändå hamnar fel: starta om appen.
- Hål i gamla hål eller skott utanför tavlan kan inte få facit - de räknas som okända, aldrig som bom.
- Modellerna (neurala nätet och sammanvägningen) tränas om varje natt på alla riktiga skott men får bara bestämma
  när de har slagit regeln med 0 fel på minst 200 riktiga träffar (`recommend_live` i nattrapporten).
