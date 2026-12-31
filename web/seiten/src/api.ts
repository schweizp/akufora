// SPDX-License-Identifier: GPL-3.0-or-later
// Zugriff auf den Server, siehe web/server/src/akufora_web/app.py

export type Rolle = "ansehen" | "lesen" | "bearbeiten" | "besitzen";
export type Person = { id: number; name: string; anzeigename: string };
export type Konto = Person & { verwaltung: boolean; anlegen: boolean; aktiv: boolean; zweiter_faktor: boolean };
/** Das eigene Konto; notfall: vor kurzem mit einem Notfallcode angemeldet. */
export type Selbst = Konto & { notfallcodes: number; notfall: boolean };
export type SelbstMitCodes = { ich: Selbst; codes: string[] };
export type FaktorNeu = { geheimnis: string; adresse: string; bild: string };
export type Recht = { benutzer: Person; rolle: Rolle };
export type Ausleihe = { benutzer: Person; seit: string };
export type Anfrage = { benutzer: Person; nachricht: string; gestellt: string };
export type Arbeitsstand = { ausleihe: Ausleihe | null; anfragen: Anfrage[] };
export type ProjektKurz = Arbeitsstand & {
  id: string; name: string; beschreibung: string; rolle: Rolle; besitzer: string[]; fassungen: number; geaendert: string;
};
export type Fassung = {
  id: string; nummer: number; hochgeladen: string; benutzer: Person | null; kommentar: string;
  dateiname: string; groesse_byte: number; sha256: string; programmversion: string; ansicht: boolean;
};
export type Karte = { titel: string; text: string; modell: string; legende: string };
export type Stand = { name: string; saal: string; karten: Karte[]; report?: string };
export type Projekt = Arbeitsstand & {
  id: string; name: string; beschreibung: string; erstellt: string; rolle: Rolle;
  rechte: Recht[]; fassungen: Fassung[];
};

export class Fehler extends Error {
  constructor(readonly status: number, text: string) {
    super(text);
  }
}

export const KEINE_VERBINDUNG = "Der Server antwortet nicht. Bitte die Verbindung prüfen und noch einmal versuchen.";
const UNERWARTET = "Das hat nicht geklappt. Bitte noch einmal versuchen.";

function ausAntwort(status: number, text: string): Fehler {
  try {
    const { detail } = JSON.parse(text);
    if (typeof detail === "string") return new Fehler(status, detail);
  } catch {
    // keine Meldung vom Server
  }
  return new Fehler(status, UNERWARTET);
}

export async function api<T = void>(art: string, pfad: string, daten?: unknown): Promise<T> {
  let antwort: Response;
  try {
    antwort = await fetch(`/api${pfad}`, {
      method: art,
      headers: daten === undefined ? {} : { "Content-Type": "application/json" },
      body: daten === undefined ? undefined : JSON.stringify(daten),
    });
  } catch {
    throw new Fehler(0, KEINE_VERBINDUNG);
  }
  const text = await antwort.text();
  if (!antwort.ok) throw ausAntwort(antwort.status, text);
  return (text ? JSON.parse(text) : undefined) as T;
}

/** XMLHttpRequest statt fetch: Nur damit ist der Fortschritt beim Hochladen zu sehen. */
export function ladeHoch(
  projekt: string, datei: File, kommentar: string, behalten: boolean, fortschritt: (anteil: number) => void,
  abbruch: AbortSignal,
): Promise<Fassung> {
  return new Promise((fertig, gescheitert) => {
    const x = new XMLHttpRequest();
    const angaben = new URLSearchParams({ dateiname: datei.name, kommentar, behalten: String(behalten) });
    x.open("POST", `/api/projekte/${projekt}/fassungen?${angaben}`);
    x.upload.onprogress = (e) => fortschritt(e.loaded / e.total);
    x.onload = () =>
      x.status === 201 ? fertig(JSON.parse(x.responseText)) : gescheitert(ausAntwort(x.status, x.responseText));
    x.onerror = () => gescheitert(new Fehler(0, KEINE_VERBINDUNG));
    x.onabort = () => gescheitert(new Fehler(0, "Hochladen abgebrochen."));
    abbruch.addEventListener("abort", () => x.abort());
    x.send(datei);
  });
}
