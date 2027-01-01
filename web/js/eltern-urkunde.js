/* FernsehFranzi 9 - Urkunde zum Drucken. Die Angaben stehen hinter dem # der Adresse: So verlassen sie den Browser nicht. */
const $ = (id) => document.getElementById(id);
let u = null;
try { u = JSON.parse(decodeURIComponent(location.hash.slice(1))); } catch (_) { u = null; }
if (u?.station) {
  $("name").textContent = u.name || " ";
  $("name").classList.toggle("leer", !u.name);
  $("satz").textContent = `hat im Fach ${u.fach} an mehreren Tagen gezeigt, was ${u.name || "du"} kann:`.replace("was du kann", "was in dir steckt");
  $("station").textContent = u.station;
  $("ziel").textContent = u.ziel || "";
  $("datum").textContent = new Date(u.datum + "T12:00").toLocaleDateString("de-DE", { day: "numeric", month: "long", year: "numeric" });
  if (u.aelter) $("franzi").remove();
  $("blatt").hidden = false;
  document.title = `Urkunde ${u.name || ""} – ${u.station}`;
} else $("leer").hidden = false;
$("drucken").addEventListener("click", () => print());

/* 9.3.2: Vorschau passt auf jeden Bildschirm; gedruckt wird immer in voller Größe (urkunde.css) */
const einpassen = () => { document.getElementById("blatt").style.zoom = Math.min(1, (document.documentElement.clientWidth - 16) / 1123); };
einpassen();
addEventListener("resize", einpassen);
