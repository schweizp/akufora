// SPDX-License-Identifier: GPL-3.0-or-later
// Meldet deutsche Texte ohne englische Fassung und englische Fassungen, die niemand mehr braucht.
import { readdirSync, readFileSync } from "node:fs";

const lies = (d) => readFileSync(new URL(d, import.meta.url), "utf8");
const [kopf, server] = lies("src/sprache.ts").split("// Meldungen vom Server");
const texte = (t, muster) => [...t.matchAll(muster)].map((m) => m[1]);
const eintrag = /^ {2}"([^"]+)":/gm;
const da = new Set([...texte(kopf, eintrag), ...texte(server, eintrag)]);
const quellen = readdirSync(new URL("src", import.meta.url)).filter((d) => d !== "sprache.ts" && !d.endsWith(".css"));
const gebraucht = new Set(quellen.flatMap((d) => texte(lies(`src/${d}`), /\bt\(\s*"([^"]+)"/g)));
const app = lies("../server/src/akufora_web/app.py") + lies("../server/src/akufora_web/ablage.py");
const vomServer = texte(app, /(?:HTTPException\(\s*\d+, |Abgelehnt\()"([^"]+)"/g);
const fehlt = [...gebraucht, ...vomServer].filter((x) => !da.has(x));
const zuviel = texte(kopf, eintrag).filter((x) => !gebraucht.has(x));
for (const x of fehlt) console.error(`Ohne englische Fassung: ${x}`);
for (const x of zuviel) console.error(`Nicht mehr gebraucht: ${x}`);
console.log(`${gebraucht.size + vomServer.length} Texte geprüft`);
process.exit(fehlt.length || zuviel.length ? 1 : 0);
