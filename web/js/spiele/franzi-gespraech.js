/* FernsehFranzi 8.0.287 - Mit Franzi reden: ein kleines Gespräch aus Ja/Nein-Fragen.
 *
 * Franzi fragt erst, wie es dem Kind geht, dann etwas Passendes zum Tag (laufende Routine, Musik machen, abends: müde?)
 * und zum Schluss ein, zwei Kennenlern-Fragen. Antworten auf Kennenlern-Fragen merkt sie sich (Server: „kennt“) und
 * erzählt beim nächsten Mal davon („Ich weiß noch: Du magst Pizza!“). Geantwortet wird mit Knopf (Ja/Nein/Weiß nicht)
 * oder - wenn die Sprachsteuerung an ist - einfach mit der Stimme; Franzi hört dann nach jeder Frage von selbst zu.
 *
 * Ein Schritt: { frage, merk?: Kennung, ja: Antwort, nein: Antwort, weiss?: Text }
 * Antwort: Text oder { satz, folge?: [Schritte], app?: Kachel-ID (wird danach geöffnet), gesicht? } */

/* Kennenlern-Fragen. merkJa/merkNein: was Franzi später darüber sagt. */
export const FRAGEN = [
  { merk: "pizza", frage: "Magst du Pizza?", ja: "Ich auch! Mit ganz viel Käse! 🍕", nein: "Echt nicht? Dann bleibt mehr für mich! 😋", merkJa: "Du magst Pizza 🍕", merkNein: "Du magst keine Pizza" },
  { merk: "hunde", frage: "Magst du Hunde?", ja: "Wuff! Ich finde Hunde auch toll! 🐶", nein: "Okay – vielleicht lieber Katzen?", merkJa: "Du magst Hunde 🐶", merkNein: "Hunde sind nicht so deins" },
  { merk: "katzen", frage: "Und Katzen?", ja: "Miau! Katzen sind so kuschelig! 🐱", nein: "Alles klar, keine Katzen-Fan!", merkJa: "Du magst Katzen 🐱", merkNein: "Katzen sind nicht so deins" },
  { merk: "schnee", frage: "Spielst du gern im Schnee?", ja: "Schneeballschlacht! ⛄", nein: "Brrr, ja, Schnee ist auch ganz schön kalt!", merkJa: "Du spielst gern im Schnee ⛄", merkNein: "Schnee ist dir zu kalt" },
  { merk: "schwimmen", frage: "Gehst du gern schwimmen?", ja: "Platsch! Ich bin eine super Wasserratte! 🏊", nein: "Ich bleib auch lieber am Rand und plansche.", merkJa: "Du gehst gern schwimmen 🏊", merkNein: "Schwimmen ist nicht so deins" },
  { merk: "schokoeis", frage: "Ist Schokoeis das beste Eis der Welt?", ja: "Finde ich auch! Schoko! 🍫🍦", nein: "Hmm, dann vielleicht Erdbeere? 🍓", merkJa: "Schokoeis ist dein Lieblingseis 🍫", merkNein: "Du magst lieber ein anderes Eis als Schoko" },
  { merk: "malen", frage: "Malst du gern?", ja: "Du malst bestimmt wunderschöne Bilder! 🎨", nein: "Okay! Es gibt ja so viel anderes.", merkJa: "Du malst gern 🎨", merkNein: "Malen ist nicht so deins" },
  { merk: "dusche-singen", frage: "Singst du manchmal unter der Dusche?", ja: "Hihi, ich auch! Da klingt es so schön laut! 🚿🎤", nein: "Probier's mal aus – das hallt so toll!", merkJa: "Du singst unter der Dusche 🚿", merkNein: "Du singst nicht unter der Dusche" },
  { merk: "band", frage: "Möchtest du mal in einer echten Band spielen?", ja: "Mit dir am Bass wird das die beste Band der Welt! 🎸🤘", nein: "Allein spielen ist auch schön!", merkJa: "Du willst mal in einer Band spielen 🤘", merkNein: "Du spielst lieber allein" },
  { merk: "lieder-ausdenken", frage: "Denkst du dir manchmal eigene Lieder aus?", ja: "Wow! Im Musikstudio kannst du sie aufnehmen! 🎹", nein: "Vielleicht fällt dir bald eins ein – ich helfe mit!", merkJa: "Du denkst dir eigene Lieder aus 🎶", merkNein: "Du hast dir noch kein eigenes Lied ausgedacht" },
  { merk: "tanzen", frage: "Tanzt du gern?", ja: "Dann lass uns gleich mal tanzen! 💃", nein: "Ich wackel trotzdem ein bisschen mit dem Po! 🍑", merkJa: "Du tanzt gern 💃", merkNein: "Tanzen ist nicht so deins" },
  { merk: "drachen", frage: "Glaubst du an Drachen?", ja: "Ich auch! Ein ganz lieber, der Kakao kocht! 🐉", nein: "Schade – aber Geschichten über Drachen sind trotzdem toll.", merkJa: "Du glaubst an Drachen 🐉", merkNein: "Du glaubst nicht an Drachen" },
  { merk: "weltall", frage: "Würdest du gern mal ins Weltall fliegen?", ja: "3 … 2 … 1 … los! 🚀", nein: "Ich bleib auch lieber auf der Erde – hier gibt's Kekse!", merkJa: "Du willst ins Weltall fliegen 🚀", merkNein: "Du bleibst lieber auf der Erde" },
  { merk: "mathe", frage: "Magst du Mathe?", ja: "Du Rechen-Profi! 🧮", nein: "Mit ein bisschen Übung wird's leichter – versprochen!", merkJa: "Du magst Mathe 🧮", merkNein: "Mathe ist nicht dein Lieblingsfach" },
  { merk: "lesen", frage: "Liest du gern Bücher?", ja: "Bücher sind wie kleine Reisen! 📚", nein: "Hörbücher sind auch super!", merkJa: "Du liest gern 📚", merkNein: "Lesen ist nicht so deins" },
  { merk: "retro", frage: "Magst du die alten Videospiele?", ja: "Die sind echt Kult! 👾", nein: "Okay, dann eher die neuen!", merkJa: "Du magst alte Videospiele 👾", merkNein: "Alte Videospiele sind nicht so deins" },
  { merk: "pfuetzen", frage: "Springst du gern in Pfützen?", ja: "Platsch! Mit Gummistiefeln! 🌧️", nein: "Nasse Socken sind auch doof.", merkJa: "Du springst gern in Pfützen 🌧️", merkNein: "Pfützen sind nichts für dich" },
  { merk: "brokkoli", frage: "Magst du Brokkoli?", ja: "Kleine grüne Bäumchen – lecker! 🥦", nein: "Ich auch nicht so … aber er macht stark!", merkJa: "Du magst Brokkoli 🥦", merkNein: "Du magst keinen Brokkoli" },
  { merk: "fruehaufsteher", frage: "Stehst du gern früh auf?", ja: "Guten Morgen, Sonnenschein! ☀️", nein: "Ich bin auch ein kleiner Morgenmuffel! 😴", merkJa: "Du stehst gern früh auf ☀️", merkNein: "Du bist ein Morgenmuffel 😴" },
  { merk: "schlagzeug", frage: "Würdest du gern mal Schlagzeug spielen?", ja: "Bumm-tschak! Laut und wild! 🥁", nein: "Bass ist sowieso das Coolste! 🎸", merkJa: "Du willst mal Schlagzeug spielen 🥁", merkNein: "Schlagzeug ist nicht so deins" },
  { merk: "geschwister", frage: "Spielst du gern mit anderen Kindern?", ja: "Zusammen ist es am lustigsten! 👫", nein: "Manchmal ist es allein auch schön ruhig.", merkJa: "Du spielst gern mit anderen Kindern 👫", merkNein: "Du spielst gern auch mal allein" },
  { merk: "gruselig", frage: "Magst du Gruselgeschichten?", ja: "Huuuh! Aber nur ein bisschen gruselig! 👻", nein: "Ich auch nicht – lieber lustige!", merkJa: "Du magst Gruselgeschichten 👻", merkNein: "Gruselgeschichten sind nichts für dich" },
  { merk: "weihnachten", frage: "Freust du dich auf Weihnachten?", ja: "Ich auch! Mit Plätzchen und Lichtern! 🎄", nein: "Oh – vielleicht wird es ja doch ganz schön.", merkJa: "Du freust dich auf Weihnachten 🎄", merkNein: "Du freust dich nicht so auf Weihnachten" },
  { merk: "kochen", frage: "Hilfst du gern beim Kochen oder Backen?", ja: "Mmh, dann backen wir mal Kekse zusammen! 🍪", nein: "Essen ist sowieso der beste Teil! 😋", merkJa: "Du hilfst gern beim Backen 🍪", merkNein: "Kochen ist nicht so deins" },
  { merk: "superkraft", frage: "Hättest du gern eine Superkraft?", ja: "Ich würde gern fliegen können! 🦸", nein: "Du bist auch ohne Superkraft super! 💛", merkJa: "Du hättest gern eine Superkraft 🦸", merkNein: "Du brauchst keine Superkraft" },
  { merk: "zirkus", frage: "Warst du schon mal im Zirkus?", ja: "Ich will auch mal Clown sein! 🤡", nein: "Dann spielen wir Zirkus – ich kann schon Tricks! 🎪", merkJa: "Du warst schon im Zirkus 🎪", merkNein: "Du warst noch nicht im Zirkus" },
  /* 8.0.299: noch mehr Fragen (Musik, Kreativität, Alltag) - damit es lange spannend bleibt */
  { merk: "bass-lieblings", frage: "Spielst du gern Bass?", ja: "Du bist ein echter Rockstar! 🎸", nein: "Vielleicht macht es mit einem Lieblingslied mehr Spaß? 🎶", merkJa: "Du spielst gern Bass 🎸", merkNein: "Bass ist gerade nicht dein Lieblingsding" },
  { merk: "laut-singen", frage: "Singst du lieber laut als leise?", ja: "LAAAA! 🎤 Ich auch!", nein: "Leise Lieder sind oft die schönsten. 🌙", merkJa: "Du singst gern laut 🎤", merkNein: "Du singst lieber leise" },
  { merk: "tanzen-musik", frage: "Bekommst du bei Musik sofort Lust zu tanzen?", ja: "Dann drehen wir gleich mal die Musik auf! 💃", nein: "Zuhören ist auch schön. 🎧", merkJa: "Bei Musik tanzt du sofort los 💃", merkNein: "Du hörst Musik lieber in Ruhe" },
  { merk: "erfinden", frage: "Erfindest du gern Sachen?", ja: "Ein Erfinder-Genie! Was erfindest du als Nächstes? 💡", nein: "Dafür hast du bestimmt andere Superkräfte! ✨", merkJa: "Du erfindest gern Sachen 💡", merkNein: "Erfinden ist nicht so deins" },
  { merk: "geschichten", frage: "Denkst du dir gern Geschichten aus?", ja: "Erzählst du mir mal eine? 📖", nein: "Dann erzähl ich dir mal eine! 😊", merkJa: "Du denkst dir gern Geschichten aus 📖", merkNein: "Geschichten hörst du lieber" },
  { merk: "zeichnen-tablet", frage: "Malst du lieber auf Papier als am Bildschirm?", ja: "Papier riecht so schön nach Malen! 🖍️", nein: "Am Bildschirm kann man so toll radieren! 🖌️", merkJa: "Du malst lieber auf Papier 🖍️", merkNein: "Du malst gern am Bildschirm 🖌️" },
  { merk: "konzert", frage: "Warst du schon mal auf einem Konzert?", ja: "Wie laut war es? Ich will auch mal! 🎆", nein: "Dann machen wir hier ein Konzert – mit dir als Star! 🌟", merkJa: "Du warst schon auf einem Konzert 🎆", merkNein: "Du warst noch auf keinem Konzert" },
  { merk: "fruehstueck", frage: "Ist Frühstück die beste Mahlzeit?", ja: "Mit Kakao! ☕", nein: "Abendessen gewinnt? Mit Nudeln? 🍝", merkJa: "Frühstück ist deine Lieblingsmahlzeit ☕", merkNein: "Du magst lieber eine andere Mahlzeit als Frühstück" },
  { merk: "nudeln", frage: "Magst du Nudeln?", ja: "Mit Tomatensoße! Lecker! 🍝", nein: "Dann bleibt mehr für mich! 😋", merkJa: "Du magst Nudeln 🍝", merkNein: "Nudeln sind nicht so deins" },
  { merk: "sommer", frage: "Ist der Sommer deine Lieblingsjahreszeit?", ja: "Sonne, Eis und Freibad! ☀️", nein: "Winter mit Schnee ist auch toll! ❄️", merkJa: "Der Sommer ist deine Lieblingsjahreszeit ☀️", merkNein: "Du magst eine andere Jahreszeit lieber als den Sommer" },
  { merk: "sterne", frage: "Schaust du gern in die Sterne?", ja: "Ich zähl sie immer – bei hundert schlaf ich ein! ✨", nein: "Die Sonne ist ja auch ein Stern! 🌞", merkJa: "Du schaust gern in die Sterne ✨", merkNein: "Sterne gucken ist nicht so deins" },
  { merk: "bauen", frage: "Baust du gern mit Lego oder Klötzen?", ja: "Bau mir mal ein Schloss! 🏰", nein: "Malen ist ja auch Bauen – mit Farben! 🎨", merkJa: "Du baust gern mit Lego 🏰", merkNein: "Bauen ist nicht so deins" },
  { merk: "raetsel", frage: "Magst du Rätsel?", ja: "Was ist gelb und kann nicht schwimmen? Ein Bagger! 😂", nein: "Dann gibt's von mir lieber Witze! 😄", merkJa: "Du magst Rätsel 🧩", merkNein: "Rätsel sind nicht so deins" },
  { merk: "fahrrad", frage: "Fährst du gern Fahrrad?", ja: "Klingeling! 🚲", nein: "Laufen ist auch super! 👟", merkJa: "Du fährst gern Fahrrad 🚲", merkNein: "Fahrrad fahren ist nicht so deins" },
  { merk: "tiere-pflegen", frage: "Kümmerst du dich gern um Tiere?", ja: "Darum bin ich so gern bei dir! 💛", nein: "Mich pflegst du aber ganz toll! 🥰", merkJa: "Du kümmerst dich gern um Tiere 🐾", merkNein: "Tiere pflegen ist nicht so deins" },
  { merk: "schule-spass", frage: "Macht dir die Schule meistens Spaß?", ja: "Super! Was war heute das Beste? 🎒", nein: "Manche Tage sind schwer. Morgen wird's bestimmt besser! 💛", merkJa: "Schule macht dir meistens Spaß 🎒", merkNein: "Schule ist manchmal anstrengend für dich" },
  { merk: "freunde-treffen", frage: "Triffst du dich gern mit Freunden?", ja: "Freunde sind das Allerbeste! 👫", nein: "Manchmal ist es allein auch gemütlich. 🛋️", merkJa: "Du triffst dich gern mit Freunden 👫", merkNein: "Du bist auch gern mal allein" },
  { merk: "aufraeumen", frage: "Räumst du gern auf?", ja: "Wow, echt? Du bist ein Aufräum-Profi! 🧹", nein: "Ich auch nicht … aber danach ist es schön! 😅", merkJa: "Du räumst gern auf 🧹", merkNein: "Aufräumen magst du nicht so" },
  { merk: "musik-machen-allein", frage: "Machst du lieber allein Musik als mit anderen?", ja: "Dann bin ich ganz leise dein Publikum! 👏", nein: "Zusammen klingt's wie eine Band! 🤘", merkJa: "Du machst lieber allein Musik 🎶", merkNein: "Du machst lieber mit anderen Musik 🤘" },
  { merk: "auftritt", frage: "Würdest du gern mal auf einer großen Bühne stehen?", ja: "Ich sitze in der ersten Reihe und jubel! 🎤🌟", nein: "Im Wohnzimmer ist die Bühne ja auch schön! 🛋️", merkJa: "Du willst mal auf einer großen Bühne stehen 🌟", merkNein: "Du stehst nicht so gern auf der Bühne" },
  { merk: "regenbogen", frage: "Hast du schon mal einen doppelten Regenbogen gesehen?", ja: "Wow! Hast du dir was gewünscht? 🌈", nein: "Wenn Sonne und Regen zusammen kommen – Augen auf! 🌈", merkJa: "Du hast schon einen doppelten Regenbogen gesehen 🌈", merkNein: "Du hast noch keinen doppelten Regenbogen gesehen" },
  { merk: "fliegen", frage: "Bist du schon mal geflogen?", ja: "Hoch über den Wolken! ✈️", nein: "Dann fliegen wir in Gedanken – hui! ✈️", merkJa: "Du bist schon geflogen ✈️", merkNein: "Du bist noch nicht geflogen" },
  { merk: "meer", frage: "Warst du schon mal am Meer?", ja: "Muscheln sammeln! 🐚", nein: "Das Rauschen ist wie Musik – irgendwann hörst du es! 🌊", merkJa: "Du warst schon am Meer 🌊", merkNein: "Du warst noch nicht am Meer" },
  { merk: "witze", frage: "Erzählst du gern Witze?", ja: "Erzähl mir einen! Ich lach bestimmt! 😂", nein: "Dann erzähl ich dir mal einen! 😄", merkJa: "Du erzählst gern Witze 😂", merkNein: "Witze hörst du lieber" },
];

const gleich = (liste) => liste[Math.floor(Math.random() * liste.length)];
const merkText = (f, ja) => (ja ? f.merkJa : f.merkNein);

/** Erinnerung an eine frühere Antwort (oder null). */
export function erinnerung(kennt) {
  const bekannt = FRAGEN.filter((f) => typeof kennt?.[f.merk] === "boolean");
  if (!bekannt.length) return null;
  const f = gleich(bekannt);
  return `Ich weiß noch: ${merkText(f, kennt[f.merk])}!`;
}

/** Das Gespräch für jetzt: 3–5 Schritte. d = Franzi-Daten vom Server (kennt, gespraech). */
export function gespraechPlan(d, zufall = Math.random) {
  const kennt = d?.kennt || {}, lage = d?.gespraech || {}, stunde = lage.stunde ?? new Date().getHours();
  const schritte = [];
  schritte.push({ frage: stunde < 11 ? "Guten Morgen! Hast du gut geschlafen?" : "Hallo du! Geht es dir gut?",
    ja: { satz: "Das freut mich riesig! 💛", gesicht: "jubel" },
    nein: { satz: "Oh nein … 🥺", gesicht: "traurig", folge: [{
      frage: "Soll ich dich ganz fest drücken?",
      ja: { satz: "Komm her! 🤗 *ganz fest drück* Alles wird wieder gut.", gesicht: "verliebt" },
      nein: "Okay. Ich bin da, wenn du mich brauchst. 💛", weiss: "Ich bin einfach hier bei dir. 💛" }] },
    weiss: "Manchmal weiß man das gar nicht so genau, oder? Ich bin für dich da. 💛" });
  if (lage.routine && lage.routine.offen > 0) {
    const r = lage.routine;
    schritte.push({ frage: `Bei „${r.name}“ ${r.offen === 1 ? "fehlt noch ein Schritt" : `fehlen noch ${r.offen} Schritte`}. Machst du die gleich?`,
      ja: { satz: "Super! Ich drück dir die Daumen! 💪 Danach bekommst du Diamanten!", app: "spiel-meintag" },
      nein: r.rest_min ? `Okay – aber nicht vergessen, in ${r.rest_min} Minuten ist die Zeit um! ⏰` : "Okay – aber nicht vergessen! ⏰" });
  } else if (lage.geschafft) {
    schritte.push({ frage: `Du hast heute schon „${lage.geschafft}“ geschafft, oder?`,
      ja: { satz: "Wow, ich bin so stolz auf dich! 🌟", gesicht: "jubel" }, nein: "Hm, dann hab ich mich wohl verguckt! 🙈" });
  }
  if (lage.termin) {                                   /* 8.0.294: Kalender */
    schritte.push({ frage: `Heute um ${lage.termin.zeit} Uhr ist noch „${lage.termin.titel}“. Bist du bereit?`,
      ja: { satz: "Super! Du schaffst das! 💪", gesicht: "jubel" }, nein: "Kein Problem – ich erinnere dich, damit du nichts vergisst! ⏰" });
  } else if (lage.vorfreude) {
    const v = lage.vorfreude, wann = v.tage === 1 ? "Morgen" : `In ${v.tage} Tagen`;
    schritte.push({ frage: `${wann} ist ${v.art === "geburtstag" ? "der Geburtstag von " : ""}${v.titel}! Freust du dich?`,
      ja: { satz: "Ich auch! Ich bin schon ganz aufgeregt! 🤩", gesicht: "jubel" }, nein: "Oh … vielleicht wird es ja doch richtig schön! 💛" });
  }
  const rh = lage.retro_heute;
  if (rh && rh.min >= 10) {                            /* 8.1: Retro-Bereich - wie lange heute schon */
    const dauer = rh.min >= 60 ? `${Math.floor(rh.min / 60)} Stunde${rh.min >= 120 ? "n" : ""}${rh.min % 60 ? ` und ${rh.min % 60} Minute${rh.min % 60 === 1 ? "" : "n"}` : ""}` : `${rh.min} Minuten`;
    schritte.push({ frage: `Du warst heute schon ${dauer} bei „${rh.name}“! Hat es Spaß gemacht?`,
      ja: { satz: "Das glaub ich dir! Erzähl mir nachher, wie weit du gekommen bist! 🎮", gesicht: "jubel" },
      nein: "Oh, dann probier doch mal ein anderes Spiel – oder wir machen was zusammen! 😊" });
  } else if (lage.retro && zufall() < 0.5) {           /* 8.0.298: Retro - ab und zu */
    schritte.push({ frage: `Hast du heute schon „${lage.retro}“ gespielt?`,
      ja: { satz: "Cool! Bist du schon weit gekommen? Ich drück dir die Daumen! 🎮", gesicht: "jubel" },
      nein: "Vielleicht später – erst die wichtigen Sachen! 😉" });
  }
  if (stunde >= 19) {
    schritte.push({ frage: "Bist du schon ein bisschen müde?",
      ja: "Ich auch … *gähn* 🥱 Gleich geht's ins Bett.", nein: "Ich auch nicht! Aber bald ist Schlafenszeit. 🌙" });
  } else {
    schritte.push({ frage: "Hast du Lust, mit mir Musik zu machen?",
      ja: { satz: "Juhu! 🎶", folge: [{ frage: "Holen wir den Bass raus?", ja: { satz: "Rock'n'Roll! 🎸", app: "spiel-bassabenteuer" },
        nein: { satz: "Okay!", folge: [{ frage: "Lieber singen?", ja: { satz: "Mikro an! 🎤", app: "spiel-karaoke" },
          nein: { satz: "Dann bauen wir ein eigenes Lied!", folge: [{ frage: "Ins Musikstudio?", ja: { satz: "Los geht's! 🎹", app: "spiel-lieder" },
            nein: "Dann machen wir später Musik!" }] } }] } }] },
      nein: "Okay! Dann quatschen wir einfach noch ein bisschen. 😊" });
  }
  const offen = FRAGEN.filter((f) => typeof kennt[f.merk] !== "boolean");
  const auswahl = (offen.length ? offen : FRAGEN).slice().sort(() => zufall() - 0.5).slice(0, 2);
  for (const f of auswahl) schritte.push({ frage: f.frage, merk: f.merk, ja: f.ja, nein: f.nein, weiss: "Das darfst du dir in Ruhe überlegen! 🤔" });
  return schritte;
}

/** Antwort -> { satz, folge, app, gesicht } */
export function reaktion(schritt, wert) {
  const a = wert === "ja" ? schritt.ja : wert === "nein" ? schritt.nein : (schritt.weiss || "Okay! 😊");
  return typeof a === "string" ? { satz: a } : { ...a };
}
