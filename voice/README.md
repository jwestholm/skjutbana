# Lokal röststyrning

Aktivera med tangentbordet under **Inställningar → Röststyrning**. Av som standard.
Säg **Spelet**, därefter ett helt kommando. **Kommandon** visar fem fraser åt gången;
**fler kommandon** bläddrar. Efter 30 s utan accepterat kommando går rösten i vila.
Provmanus finns på samma inställningssida, **Visa röstprov**.

`~/.venvs/voice/bin/python -m voice.worker` kör VAD/ASR separat med nice +10 och högst
två inferenstrådar. Endast Vosk används i vila. Whisper Small laddas vid första aktiva
yttrandet. Ingen modell laddas ned automatiskt. `parec` använder uttryckligen Kinect;
kameramikrofonen är en valbar reserv när Kinect saknas. Pulse-standardkällan ändras aldrig.
Första sekunden skattar bakgrundsnivån. Långa yttranden och fulla köer kasseras hela.

Inställningar sparas atomiskt i `~/.local/state/skjutbana/voice.json`:
`enabled`, `operator`, `fallback`, `source`, `python`, `model`, `threads`.
UI/TCP kan endast ändra de tre booleska fälten; operatörsvalet i UI kräver tangentbord.
Modellalternativ som provats finns i `/data/skjutbana/voice_models/kb-whisper-{small,base,tiny}`.
Small behålls eftersom inspelningarna gav bäst igenkänning med den. Tyst tal fungerar ännu svagt.
Spelnamn saknar giltiga positiva talprov och är därför avstängda tills de mätts.

Spel deklarerar `voice_commands` som dict eller egenskap: helfras → tangent,
`restart:<tangent>` för bekräftad omstart, eller `previous_page` för Darts lokala sidbyte.
Ägaren måste avgränsa varje tangent efter fas och vald rad. Ingen global Enter, Space,
R eller M finns. Review/bekräftelse och väntande mätning blockerar spelkommandon.
**Poäng, träffar och manuell bedömning får aldrig styras med röst.**

Mottagaren kontrollerar fraslistan på nytt på huvudtråden, revision, ålder, konfidens
(en ASR-proxy, inte kalibrerad sannolikhet) och pågående mätning. Lokal UDP använder
slumpmässig token. Kvarvarande tangenter köas inte över scenbyten.
`avsluta` frågar alltid; endast Ja i rotmenyn stänger appen.

Kontroll: `python3 -m automation.voice_selftest` (dummy SDL, ingen hårdvara).
Inspelad diagnostik:
```
~/.venvs/voice/bin/python -m voice.worker --offline /sökväg/voice_test1 --out /tmp/nytt_resultat.json
```
Den rapporterar strikt viloläge och ett separat, tvingat aktivt ASR-prov. Inspelningarna
saknar väckord och kan inte bevisa att Spelet väcker systemet med en riktig talare.
TCP `voiceStatus` visar hälsa; `voiceTest` är avstängt om inte testprocessen uttryckligen
startats med `SKJUTBANA_VOICE_TEST=1`. Transkripttestet bevisar aldrig akustisk igenkänning.
