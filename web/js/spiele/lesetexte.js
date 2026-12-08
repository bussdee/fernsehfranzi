/* FernsehFranzi 8.0.54 - „Lesen & verstehen“: kurze, eigene Texte je Klasse, danach Fragen mit vier Antworten.
 * Ohne Vorlesen (keine Sprachausgabe auf dem Gerät). Jede Frage: [Frage, richtige Antwort, drei falsche]. */
export const LESETEXTE = {
  1: [
    { id: "k1-ball", titel: "Der rote Ball", text: [
      "Mia hat einen roten Ball.",
      "Sie wirft den Ball zu Tom.",
      "Tom fängt den Ball und lacht.",
      "Dann rollt der Ball in den Garten. Der Hund Bello holt ihn zurück."],
      fragen: [["Welche Farbe hat der Ball?", "rot", ["blau", "gelb", "grün"]],
               ["Wer fängt den Ball?", "Tom", ["Mia", "Bello", "Oma"]],
               ["Wer holt den Ball aus dem Garten?", "der Hund Bello", ["Mia", "die Katze", "Tom"]]] },
    { id: "k1-mond", titel: "Franzi und der Mond", text: [
      "Es ist Abend. Franzi schaut aus dem Fenster.",
      "Am Himmel steht ein runder, heller Mond.",
      "„Gute Nacht, Mond!“, sagt Franzi.",
      "Dann kuschelt sie sich ins Bett und schläft ein."],
      fragen: [["Wann schaut Franzi aus dem Fenster?", "am Abend", ["am Morgen", "am Mittag", "in der Schule"]],
               ["Wie sieht der Mond aus?", "rund und hell", ["klein und rot", "dunkel", "eckig"]],
               ["Was macht Franzi zum Schluss?", "sie schläft ein", ["sie isst", "sie tanzt", "sie geht raus"]]] },
  ],
  2: [
    { id: "k2-igel", titel: "Der Igel im Laub", text: [
      "Im Herbst fallen viele bunte Blätter von den Bäumen.",
      "Unter einem großen Laubhaufen wohnt ein kleiner Igel.",
      "Er sammelt Käfer und Würmer, damit er dick und satt wird.",
      "Wenn es kalt wird, rollt er sich zusammen und hält Winterschlaf – bis der Frühling kommt."],
      fragen: [["Wo wohnt der Igel?", "unter einem Laubhaufen", ["auf einem Baum", "im Teich", "in einem Haus"]],
               ["Was frisst der Igel?", "Käfer und Würmer", ["Nudeln", "Gras", "Fische"]],
               ["Was macht der Igel im Winter?", "Winterschlaf", ["Er fliegt weg", "Er baut einen Schneemann", "Er geht schwimmen"]],
               ["Wann wacht er wieder auf?", "im Frühling", ["im Herbst", "an Weihnachten", "am Abend"]]] },
    { id: "k2-kuchen", titel: "Ein Kuchen für Oma", text: [
      "Lena und Papa backen einen Kuchen für Omas Geburtstag.",
      "Sie brauchen Mehl, Zucker, Eier, Butter und Äpfel.",
      "Lena rührt den Teig, Papa schneidet die Äpfel.",
      "Nach einer Stunde im Ofen duftet die ganze Küche. Oma freut sich riesig."],
      fragen: [["Für wen ist der Kuchen?", "für Oma", ["für Papa", "für Lena", "für die Schule"]],
               ["Wer schneidet die Äpfel?", "Papa", ["Lena", "Oma", "Mama"]],
               ["Wie lange bleibt der Kuchen im Ofen?", "eine Stunde", ["fünf Minuten", "einen Tag", "zehn Stunden"]],
               ["Welches Obst kommt in den Kuchen?", "Äpfel", ["Bananen", "Kirschen", "Erdbeeren"]]] },
  ],
  3: [
    { id: "k3-leuchtturm", titel: "Der Leuchtturm", text: [
      "An der Küste steht ein hoher, rot-weißer Leuchtturm.",
      "Nachts dreht sich oben ein starkes Licht. So sehen die Schiffe, wo die Küste ist, und fahren nicht auf die Felsen.",
      "Früher wohnte ein Leuchtturmwärter im Turm und passte jede Nacht auf das Licht auf.",
      "Heute schaltet sich die Lampe von selbst ein. Viele Leuchttürme kann man besichtigen und oben die Aussicht genießen."],
      fragen: [["Wozu dient das Licht des Leuchtturms?", "damit Schiffe die Küste sehen", ["damit es warm wird", "zum Lesen", "für die Möwen"]],
               ["Wer passte früher auf das Licht auf?", "ein Leuchtturmwärter", ["ein Kapitän", "ein Fischer", "niemand"]],
               ["Wie geht das Licht heute an?", "von selbst", ["mit einer Kerze", "nur bei Sonne", "gar nicht mehr"]],
               ["Welche Farben hat der Leuchtturm im Text?", "rot und weiß", ["blau und gelb", "grün", "schwarz"]]] },
    { id: "k3-bienen", titel: "Fleißige Bienen", text: [
      "Bienen leben in einem Bienenstock. Dort gibt es eine Königin und viele tausend Arbeiterinnen.",
      "Die Arbeiterinnen fliegen von Blüte zu Blüte und sammeln Nektar und Blütenstaub.",
      "Dabei bestäuben sie die Pflanzen – nur so können zum Beispiel Äpfel und Kirschen wachsen.",
      "Aus dem Nektar machen die Bienen Honig. Er ist ihr Vorrat für den Winter."],
      fragen: [["Wo leben Bienen?", "in einem Bienenstock", ["in einem Nest am Boden", "im Wasser", "in einer Höhle"]],
               ["Was sammeln die Arbeiterinnen?", "Nektar und Blütenstaub", ["Steine", "Blätter", "Wasser"]],
               ["Warum sind Bienen für Äpfel wichtig?", "Sie bestäuben die Blüten", ["Sie essen die Würmer", "Sie gießen die Bäume", "Sie bauen Kisten"]],
               ["Wofür ist der Honig?", "Vorrat für den Winter", ["zum Bauen", "zum Spielen", "für die Vögel"]]] },
  ],
  4: [
    { id: "k4-hanse", titel: "Die Hanse", text: [
      "Vor vielen hundert Jahren schlossen sich Kaufleute aus vielen Städten an Nord- und Ostsee zusammen. Diesen Bund nannte man die Hanse.",
      "Mit großen Segelschiffen, den Koggen, brachten sie Waren von Stadt zu Stadt: Salz, Fisch, Stoffe, Holz und Getreide.",
      "Lübeck war eine der wichtigsten Hansestädte. Noch heute sieht man dort alte Speicherhäuser und das Holstentor.",
      "Weil die Hanse so mächtig war, wurden viele Städte reich. Manche nennen sich bis heute „Hansestadt“."],
      fragen: [["Wer gründete die Hanse?", "Kaufleute", ["Ritter", "Bauern", "Kinder"]],
               ["Wie hießen die Schiffe der Hanse?", "Koggen", ["Fähren", "Kutter", "Dampfer"]],
               ["Welche Stadt war besonders wichtig?", "Lübeck", ["München", "Rom", "Paris"]],
               ["Was bedeutet „Hansestadt“ heute?", "Die Stadt gehörte früher zur Hanse", ["Dort gibt es viele Hasen", "Die Stadt liegt in den Bergen", "Dort wohnt ein König"]]] },
    { id: "k4-wasser", titel: "Der Wasserkreislauf", text: [
      "Die Sonne erwärmt das Wasser in Meeren, Seen und Flüssen. Dabei verdunstet ein Teil und steigt als Wasserdampf auf.",
      "Oben in der kalten Luft kühlt der Dampf ab. Es bilden sich winzige Tröpfchen – daraus entstehen Wolken.",
      "Werden die Tropfen schwer, fallen sie als Regen oder Schnee herunter.",
      "Das Wasser fließt in Bäche und Flüsse und schließlich zurück ins Meer. Dann beginnt alles von vorn."],
      fragen: [["Was lässt Wasser verdunsten?", "die Wärme der Sonne", ["der Wind allein", "der Mond", "die Kälte"]],
               ["Woraus entstehen Wolken?", "aus winzigen Wassertröpfchen", ["aus Rauch", "aus Staub allein", "aus Watte"]],
               ["Wann fällt Regen?", "wenn die Tropfen schwer werden", ["wenn die Sonne scheint", "nur nachts", "wenn es windstill ist"]],
               ["Warum heißt es „Kreislauf“?", "Es beginnt immer wieder von vorn", ["Weil Wasser rund ist", "Weil Flüsse Kreise sind", "Weil die Erde rollt"]]] },
  ],
};
