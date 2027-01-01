/* FernsehFranzi 9 - die sachliche Fassung: Jugendliche und Erwachsene, bei denen Franzi aus ist (Server: jugend.py, Merkmal
 * „sachlich“ im Status). Hier steht, was dann anders heißt. Für alle anderen gibt anrede() den Text unverändert zurück. */
let an = false;
export const sachlich = () => an;
export function sachlichSetzen(ja) {
  an = Boolean(ja);
  if (typeof document !== "undefined") document.documentElement.toggleAttribute("data-sachlich", an);
}

const PAAR = "Mama (?:oder|und) Papa";
const DATIV = new RegExp(`\\b([Vv]on|[Mm]it|[Bb]ei|[Zz]u|[Ss]ag|[Ss]agt) ${PAAR}\\b`, "g");
const BESCHEID = new RegExp(`\\b${PAAR}(?= Bescheid)`, "g"), SONST = new RegExp(`\\b${PAAR}\\b`, "g");
/* Spielnamen und der Computergegner. Wo Franzi wirklich mitspielt (Figur im Garten, beim Hüpfen), bleibt ihr Name stehen. */
const OHNE_FRANZI = [["Franzi hüpft", "Jump and Run"], ["Franzis Garten", "Garten"], ["Franzis Burg", "Die Burg"], ["Franzis Inselreise", "Inselreise"], ["Franzis Tierrettung", "Tierrettung"], ["Franzis Modeatelier", "Modeatelier"], ["Fit mit Franzi", "Fit"], ["Franzis Kekse", "die Kekse"],
  ["Gegen Franzi", "Gegen den Computer"], ["gegen Franzi", "gegen den Computer"], ["Franzi ist dran", "Computer ist dran"], ["Franzi gewinnt", "Der Computer gewinnt"],
  ["📺 Franzi", "📺 Computer"]];
/** „Mama oder Papa“ wird zu „deine Eltern“, im richtigen Fall und am Satzanfang groß */
export function anrede(text) {
  if (!an || typeof text !== "string") return text;
  if (text.includes("Franzi")) text = OHNE_FRANZI.reduce((s, [alt, neu]) => s.replaceAll(alt, neu), text);
  if (!text.includes("Mama")) return text;
  return text.replace(DATIV, "$1 deinen Eltern").replace(BESCHEID, "deinen Eltern")
    .replace(SONST, (_, stelle, ganz) => (/(^|[.!?:] )$/.test(ganz.slice(0, stelle)) ? "Deine Eltern" : "deine Eltern"));
}

/* Franzi-Bilder, die nur Schmuck sind. Figuren mitten in einem Spiel (Garten, Memory gegen Franzi …) bleiben. */
const SCHMUCK = new Set(["franzi-leer", "wecker-franzi", "nf-franzi", "franzi-sperre", "fs-figur", "franzi-konfetti", "ba-franzi", "vt-franzi", "melde-franzi"]);
export const ohneFigur = (klasse) => an && String(klasse).split(" ").some((k) => SCHMUCK.has(k));

/* Kurze Beschreibungen auf der Startseite */
export const SACHLICHE_TEXTE = { "spiel-wecker": "Weckzeiten stellen", "spiel-kalender": "Termine und Geburtstage", "spiel-musikstudio": "Üben, aufnehmen, abmischen",
  "spiel-bassabenteuer": "Bass lernen, Schritt für Schritt", youtube: "Freigegebene Videos", "spiel-wetter": "Vorhersage für heute und morgen",
  "spiel-kinderwelten": "Geschichten, Rätsel, Ideen für draußen", kinderwelten: "Geschichten, Rätsel, Ideen für draußen", "spiel-news": "Nachrichten, verständlich erklärt",
  "spiel-meintag": "Listen und Pläne für heute", "archiv-musik": "Musik aus dem Archiv", "spiel-puzzle": "Eigene Fotos als Schiebe-Puzzle",
  "spiel-konto": "Bildschirmzeit, Verlauf, Gutschein", "spiel-browser": "Freigegebene Seiten", "spiel-hilfe": "Den Eltern sofort Bescheid geben",
  "spiel-gestalten": "Lieblinge und Farben", "spiel-fotoalbum": "Bilder und Diashow", "spiel-huepfen": "Jump and Run", "spiel-garten": "Pflanzen, gießen, ernten" };
