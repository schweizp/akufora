// SPDX-License-Identifier: GPL-3.0-or-later
import { lazy, Suspense, useEffect, useRef, useState } from "react";
import { api, type Arbeitsstand, type Konto, ladeHoch, type Projekt, type ProjektKurz, type Rolle } from "./api";
import { datum, groesse, t } from "./sprache";
import { Feld, Hinweis, useDaten } from "./teile";

// Eigene Datei: three.js laedt erst, wenn jemand die Ansicht oeffnet
const Betrachter = lazy(() => import("./betrachter"));

const rollenname = (r: Rolle) =>
  ({ ansehen: t("Ansehen"), lesen: t("Lesen"), bearbeiten: t("Bearbeiten"), besitzen: t("Besitzen") })[r];

const meine = (p: Arbeitsstand, ich: number) => p.anfragen.find((a) => a.benutzer.id === ich);
/** Jemand wartet auf mich, oder ein angefragtes Projekt ist wieder frei. */
export const betrifft = (p: Arbeitsstand, ich: number) =>
  p.ausleihe ? p.ausleihe.benutzer.id === ich && p.anfragen.length > 0 : !!meine(p, ich);

function standtext(p: Arbeitsstand, ich: number): string {
  if (!p.ausleihe) return meine(p, ich) ? t("Wieder frei, du hattest angefragt") : "";
  const { benutzer: b, seit } = p.ausleihe;
  if (b.id !== ich) return t("In Arbeit bei {name} seit {zeit}", { name: b.anzeigename, zeit: datum(seit) });
  return p.anfragen.length ? t("In Arbeit bei dir, jemand wartet darauf") : t("In Arbeit bei dir seit {zeit}", { zeit: datum(seit) });
}

/** Ausleihen: Immer nur eine Person arbeitet an einem Projekt, die anderen koennen anfragen. */
function Arbeit({ p, ich, tue, laeuft }: { p: Projekt; ich: Konto; tue: Tue; laeuft: boolean }) {
  const [fragt, setzeFragt] = useState(false);
  const pfad = `/projekte/${p.id}`;
  const bei_mir = p.ausleihe?.benutzer.id === ich.id;
  const gefragt = meine(p, ich.id);
  const gib_frei = <button disabled={laeuft} onClick={() => {
    if (bei_mir || confirm(t("Die Arbeit von {name} an diesem Projekt beenden? Was dort noch nicht hochgeladen ist, kommt danach vielleicht nicht mehr ins Projekt. Am besten vorher nachfragen.", { name: p.ausleihe!.benutzer.anzeigename })))
      void tue(() => api("DELETE", `${pfad}/ausleihe`));
  }}>{bei_mir ? t("Zurückgeben") : t("Freigeben erzwingen")}</button>;
  return (
    <section className={betrifft(p, ich.id) ? "arbeit wichtig" : "arbeit"}>
      <p><strong>{standtext(p, ich.id) || t("Frei: Niemand arbeitet gerade daran.")}</strong></p>
      {bei_mir && p.anfragen.map((a) => (
        <p key={a.benutzer.id}>{t("{name} wartet darauf", { name: a.benutzer.anzeigename })}
          {a.nachricht && <>: „{a.nachricht}“</>}<small>{datum(a.gestellt)}</small></p>
      ))}
      <div className="knoepfe">
        {!p.ausleihe && <button className="haupt" disabled={laeuft} onClick={() => void tue(() => api("PUT", `${pfad}/ausleihe`))}>{t("Zum Bearbeiten holen")}</button>}
        {p.ausleihe && (bei_mir || p.rolle === "besitzen") && gib_frei}
        {gefragt ? <button disabled={laeuft} onClick={() => void tue(() => api("DELETE", `${pfad}/anfrage`))}>{t("Anfrage zurücknehmen")}</button>
          : p.ausleihe && !bei_mir && !fragt && <button onClick={() => setzeFragt(true)}>{t("Anfragen")}</button>}
      </div>
      {gefragt && p.ausleihe && <p className="klein">{t("Angefragt. Sobald das Projekt frei ist, steht es hier und in der Projektliste.")}</p>}
      {bei_mir && <p className="klein">{t("Jetzt die neueste Fassung herunterladen und in Akufora öffnen. Nach dem Hochladen ist das Projekt wieder frei.")}</p>}
      {fragt && !gefragt && p.ausleihe && (
        <form onSubmit={(e) => {
          e.preventDefault();
          const daten = Object.fromEntries(new FormData(e.currentTarget));
          void tue(() => api("PUT", `${pfad}/anfrage`, daten)).then((gut) => gut && setzeFragt(false));
        }}>
          <Feld text={t("Nachricht (nicht nötig)")}><input name="nachricht" maxLength={500} autoFocus /></Feld>
          <div className="knoepfe">
            <button className="haupt" disabled={laeuft}>{t("Anfragen")}</button>
            <button type="button" onClick={() => setzeFragt(false)}>{t("Abbrechen")}</button>
          </div>
        </form>
      )}
    </section>
  );
}

export function Projektliste({ ich, abgemeldet }: { ich: Konto; abgemeldet: () => void }) {
  const { daten, fehler, laeuft, tue } = useDaten<ProjektKurz[]>("/projekte", abgemeldet);
  const lege_an = (f: FormData) => tue(async () => {
    const p = await api<Projekt>("POST", "/projekte", Object.fromEntries(f));
    location.hash = `/projekt/${p.id}`;
  }, false);
  return (
    <>
      <h1>{t("Projekte")}</h1>
      <Hinweis fehler={fehler} />
      {!daten && !fehler && <p>{t("Wird geladen …")}</p>}
      {daten?.length === 0 && <p>{ich.anlegen ? t("Noch keine Projekte. Lege eines an, oder lass dir eines freigeben.")
        : t("Noch keine Projekte. Hier steht, was dir jemand freigibt.")}</p>}
      {!!daten?.length && (
        <div className="tabelle"><table>
          <thead><tr>
            <th>{t("Name")}</th><th>{t("Fassungen")}</th><th>{t("Zuletzt geändert")}</th><th>{t("Recht")}</th>
          </tr></thead>
          <tbody>{daten.map((p) => (
            <tr key={p.id}>
              <td><a href={`#/projekt/${p.id}`}>{p.name}</a><small>{p.beschreibung}</small>
                {standtext(p, ich.id) && <small className={betrifft(p, ich.id) ? "wichtig" : ""}>{standtext(p, ich.id)}</small>}</td>
              <td>{p.fassungen}</td><td>{datum(p.geaendert)}</td><td>{rollenname(p.rolle)}</td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
      {ich.anlegen && <section>
        <h2>{t("Neues Projekt")}</h2>
        <form onSubmit={(e) => { e.preventDefault(); void lege_an(new FormData(e.currentTarget)); }}>
          <Feld text={t("Name")}><input name="name" required maxLength={200} /></Feld>
          <Feld text={t("Beschreibung")}><textarea name="beschreibung" rows={2} maxLength={5000} /></Feld>
          <button className="haupt" disabled={laeuft}>{t("Projekt anlegen")}</button>
        </form>
      </section>}
    </>
  );
}

type Angaben = { id: string; ich: Konto; abgemeldet: () => void };

export function Projektseite({ id, ich, abgemeldet }: Angaben) {
  const pfad = `/projekte/${id}`;
  const { daten: p, fehler, laeuft, tue } = useDaten<Projekt>(pfad, abgemeldet);
  const [bearbeitet, setzeBearbeitet] = useState(false);
  const [gezeigt, zeige] = useState<string>();
  const zurueck = <p><a href="#/">← {t("Alle Projekte")}</a></p>;
  if (!p) return <>{zurueck}{fehler ? <Hinweis fehler={fehler} /> : <p>{t("Wird geladen …")}</p>}</>;
  const besitzt = p.rolle === "besitzen";
  const darfLaden = p.rolle !== "ansehen";
  const darfAendern = besitzt || p.rolle === "bearbeiten";
  // Ohne Klick steht die neueste Ansicht da
  const ansicht = p.fassungen.find((f) => f.ansicht && (!gezeigt || f.id === gezeigt));
  const speichere = async (f: FormData) => {
    if (await tue(() => api("PATCH", pfad, Object.fromEntries(f)))) setzeBearbeitet(false);
  };
  return (
    <>
      {zurueck}
      {bearbeitet ? (
        <form onSubmit={(e) => { e.preventDefault(); void speichere(new FormData(e.currentTarget)); }}>
          <Feld text={t("Name")}><input name="name" defaultValue={p.name} required maxLength={200} /></Feld>
          <Feld text={t("Beschreibung")}>
            <textarea name="beschreibung" defaultValue={p.beschreibung} rows={3} maxLength={5000} />
          </Feld>
          <div className="knoepfe">
            <button className="haupt" disabled={laeuft}>{t("Speichern")}</button>
            <button type="button" onClick={() => setzeBearbeitet(false)}>{t("Abbrechen")}</button>
          </div>
        </form>
      ) : (
        <>
          <h1>{p.name}</h1>
          {p.beschreibung && <p className="beschreibung">{p.beschreibung}</p>}
          {darfAendern && <button onClick={() => setzeBearbeitet(true)}>{t("Bearbeiten")}</button>}
        </>
      )}
      <Hinweis fehler={fehler} />
      {darfAendern ? <Arbeit p={p} ich={ich} tue={tue} laeuft={laeuft} /> : p.ausleihe && <p>{standtext(p, ich.id)}</p>}
      {ansicht && (
        <section id="ansicht">
          <h2>{t("3D-Ansicht")} <small>{t("Fassung {n}", { n: ansicht.nummer })}</small></h2>
          <Suspense fallback={<p>{t("Wird geladen …")}</p>}>
            <Betrachter key={ansicht.id} pfad={`${pfad}/fassungen/${ansicht.id}/ansicht`} abgemeldet={abgemeldet} />
          </Suspense>
        </section>
      )}
      {!ansicht && p.fassungen.length > 0 && (
        <p>{t("Noch ohne 3D-Ansicht. In Akufora beim Weitergeben „Mit 3D-Ansicht für den Browser“ ankreuzen und die Kopie hochladen.")}</p>
      )}
      <section>
        <h2>{t("Fassungen")}</h2>
        {p.fassungen.length === 0 ? <p>{t("Noch keine Fassung. Die erste kommt unten dazu.")}</p> : (
          <div className="tabelle"><table>
            <thead><tr><th>#</th><th>{t("Hochgeladen")}</th><th>{t("Kommentar")}</th><th>{t("Größe")}</th><th /></tr></thead>
            <tbody>{p.fassungen.map((f) => (
              <tr key={f.id}>
                <td>{f.nummer}</td>
                <td>{datum(f.hochgeladen)}{f.benutzer && <small>{f.benutzer.anzeigename}</small>}</td>
                <td>{f.kommentar}<small>{[f.dateiname, f.programmversion && `Akufora ${f.programmversion}`].filter(Boolean).join(" · ")}</small></td>
                <td>{groesse(f.groesse_byte)}</td>
                <td className="knoepfe">
                  {f.ansicht && f !== ansicht && <button onClick={() => {
                    zeige(f.id);
                    document.getElementById("ansicht")?.scrollIntoView();
                  }}>{t("Ansehen")}</button>}
                  {darfLaden && <a className="knopf" href={`/api${pfad}/fassungen/${f.id}/datei`} download>{t("Herunterladen")}</a>}
                  {besitzt && <button disabled={laeuft} onClick={() => {
                    if (confirm(t("Fassung {n} endgültig löschen?", { n: f.nummer })))
                      void tue(() => api("DELETE", `${pfad}/fassungen/${f.id}`));
                  }}>{t("Löschen")}</button>}
                </td>
              </tr>
            ))}</tbody>
          </table></div>
        )}
        {darfAendern && (!p.ausleihe || p.ausleihe.benutzer.id === ich.id
          ? <Hochladen projekt={id} tue={tue} laeuft={laeuft} />
          : <p>{t("Hochladen geht wieder, sobald das Projekt frei ist.")}</p>)}
      </section>
      <section>
        <h2>{t("Freigegeben für")}</h2>
        <div className="tabelle"><table>
          <thead><tr><th>{t("Person")}</th><th>{t("Recht")}</th><th /></tr></thead>
          <tbody>{p.rechte.map(({ benutzer: b, rolle }) => (
            <tr key={b.id}>
              <td>{b.anzeigename}<small>{b.name}</small></td><td>{rollenname(rolle)}</td>
              <td>{(besitzt || b.id === ich.id) && <button disabled={laeuft} onClick={() => {
                if (!confirm(t("Zugriff für {name} wegnehmen?", { name: b.anzeigename }))) return;
                void tue(() => api("DELETE", `${pfad}/rechte/${b.name}`), b.id !== ich.id)
                  .then((gut) => { if (gut && b.id === ich.id) location.hash = "/"; });
              }}>{t("Wegnehmen")}</button>}</td>
            </tr>
          ))}</tbody>
        </table></div>
        {besitzt && (
          <form className="zeile" onSubmit={(e) => {
            e.preventDefault();
            const formular = e.currentTarget, f = new FormData(formular);
            const name = encodeURIComponent(String(f.get("name")).trim());
            void tue(() => api("PUT", `${pfad}/rechte/${name}`, { rolle: f.get("rolle") }))
              .then((gut) => gut && formular.reset());
          }}>
            <Feld text={t("Anmeldename")}><input name="name" required maxLength={64} autoCapitalize="none" /></Feld>
            <Feld text={t("Recht")}>
              <select name="rolle">
                <option value="ansehen">{t("Ansehen: nur 3D-Ansicht, kein Herunterladen")}</option>
                <option value="lesen">{t("Lesen: dazu Projektdatei und Report herunterladen")}</option>
                <option value="bearbeiten">{t("Bearbeiten: dazu neue Fassungen hochladen")}</option>
                <option value="besitzen">{t("Besitzen: dazu freigeben und löschen")}</option>
              </select>
            </Feld>
            <button disabled={laeuft}>{t("Freigeben")}</button>
            <p className="klein">{t("Die Projektdatei enthält Messdaten der Lautsprecher. Ab „Lesen“ lässt sie sich herunterladen, mit „Ansehen“ nicht.")}</p>
          </form>
        )}
      </section>
      {besitzt && <section><button className="gefahr" disabled={laeuft} onClick={() => {
        if (confirm(t("Das Projekt „{name}“ mit allen Fassungen endgültig löschen?", { name: p.name })))
          void tue(() => api("DELETE", pfad), false).then((gut) => { if (gut) location.hash = "/"; });
      }}>{t("Projekt löschen")}</button></section>}
    </>
  );
}

type Tue = (aenderung: () => Promise<unknown>) => Promise<boolean>;

function Hochladen({ projekt, tue, laeuft }: { projekt: string; tue: Tue; laeuft: boolean }) {
  const [anteil, setzeAnteil] = useState<number>();
  const abbruch = useRef<AbortController>(null);
  useEffect(() => {
    if (anteil === undefined) return;
    const warne = (e: BeforeUnloadEvent) => e.preventDefault();
    addEventListener("beforeunload", warne);
    return () => removeEventListener("beforeunload", warne);
  }, [anteil]);
  useEffect(() => () => abbruch.current?.abort(), []); // Seite verlassen
  async function sende(formular: HTMLFormElement) {
    const f = new FormData(formular);
    abbruch.current = new AbortController();
    const { signal } = abbruch.current;
    setzeAnteil(0);
    const gut = await tue(() =>
      ladeHoch(projekt, f.get("datei") as File, String(f.get("kommentar")), f.has("behalten"), setzeAnteil, signal));
    setzeAnteil(undefined);
    if (gut) formular.reset();
  }
  const n = Math.floor((anteil ?? 0) * 100);
  return (
    <form onSubmit={(e) => { e.preventDefault(); void sende(e.currentTarget); }}>
      <h3>{t("Neue Fassung hochladen")}</h3>
      <Feld text={t("Akufora-Projekt (.akufora)")}>
        <input name="datei" type="file" accept=".akufora,.raumakustik" required disabled={laeuft} />
      </Feld>
      <Feld text={t("Kommentar")}><input name="kommentar" maxLength={1000} disabled={laeuft} /></Feld>
      <label className="haken"><input name="behalten" type="checkbox" disabled={laeuft} /> {t("Danach weiter daran arbeiten")}</label>
      <p className="klein">{t("Fehlen in der Datei Änderungen aus einer neueren Fassung, nimmt die Plattform sie nicht an. Dann von der neuesten Fassung ausgehen, oder die Datei in ein neues Projekt hochladen.")}</p>
      <p className="klein">{t("In Akufora unter „Datei → Kopie zum Weitergeben“ entsteht eine kleine Kopie, auf Wunsch mit 3D-Ansicht für den Browser.")}</p>
      {anteil === undefined ? <button className="haupt" disabled={laeuft}>{t("Hochladen")}</button> : (
        <div className="knoepfe" role="status">
          <progress value={anteil} aria-label={t("Hochladen")} />
          <span>{anteil < 1 ? t("{n} % hochgeladen", { n }) : t("Datei wird geprüft …")}</span>
          <button type="button" onClick={() => abbruch.current?.abort()}>{t("Abbrechen")}</button>
        </div>
      )}
    </form>
  );
}
