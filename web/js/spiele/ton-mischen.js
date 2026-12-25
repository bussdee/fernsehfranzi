/* FernsehFranzi 9 - Mischung im Hintergrund (Worker): holt die Spuren selbst vom Server, damit sie nicht doppelt im Speicher liegen.
 * Hinein: {spuren: [{url, laut, …}], rate, hoechstens}. Hinaus: {stand 0..1}, {wav: ArrayBuffer} oder {fehler}. */
import { mische, ausWav, alsWav } from "./ton-mischer.js";

self.onmessage = async ({ data: d }) => {
  try {
    const spuren = [];
    for (const s of d.spuren) {
      const a = await fetch(s.url);
      if (!a.ok) throw new Error("Eine Spur fehlt.");
      spuren.push({ ...s, proben: ausWav(await a.arrayBuffer()) });
    }
    const wav = alsWav(mische(spuren, d.rate, d.hoechstens, (stand) => self.postMessage({ stand })), d.rate);
    self.postMessage({ wav }, [wav]);
  } catch (e) { self.postMessage({ fehler: e.message || "Das Mischen hat nicht geklappt." }); }
};
