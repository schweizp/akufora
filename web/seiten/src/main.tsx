// SPDX-License-Identifier: GPL-3.0-or-later
import { StrictMode, useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { api, Fehler, type Konto, type ProjektKurz, type Selbst } from "./api";
import { Kontoseite, Kontenseite } from "./konten";
import { betrifft, Projektliste, Projektseite } from "./projekte";
import { meldung, sprache, t, wechsle } from "./sprache";
import { Codefeld, Feld, Hinweis } from "./teile";
import "./stil.css";

function useWeg(): string {
  const [weg, setze] = useState(location.hash.slice(1) || "/");
  useEffect(() => {
    const neu = () => {
      setze(location.hash.slice(1) || "/");
      window.scrollTo(0, 0);
    };
    addEventListener("hashchange", neu);
    return () => removeEventListener("hashchange", neu);
  }, []);
  return weg;
}

/** Zahl der Projekte, bei denen jemand auf mich wartet oder ein angefragtes wieder frei ist. */
function useNachrichten(ich: Konto | null | undefined, weg: string): number {
  const [zahl, setze] = useState(0);
  const nr = ich?.id;
  useEffect(() => {
    if (nr === undefined) return setze(0);
    const frage = () => {
      if (!document.hidden) // Fehler meldet schon die Seite selbst
        api<ProjektKurz[]>("GET", "/projekte").then((l) => setze(l.filter((p) => betrifft(p, nr)).length), () => {});
    };
    frage();
    const uhr = setInterval(frage, 60_000);
    addEventListener("focus", frage);
    return () => { clearInterval(uhr); removeEventListener("focus", frage); };
  }, [nr, weg]);
  useEffect(() => { document.title = zahl ? `(${zahl}) Akufora` : "Akufora"; }, [zahl]);
  return zahl;
}

function Sprachwahl() {
  const andere = sprache === "de" ? "en" : "de";
  return (
    <button className="schlicht" lang={andere} onClick={() => wechsle(andere)}>
      {andere === "en" ? "English" : "Deutsch"}
    </button>
  );
}

function Anmeldung({ fertig }: { fertig: (ich: Selbst) => void }) {
  const [fehler, setzeFehler] = useState("");
  const [laeuft, setzeLaeuft] = useState(false);
  const [mitCode, setzeMitCode] = useState(false);
  async function sende(daten: FormData) {
    setzeLaeuft(true);
    setzeFehler("");
    try {
      fertig(await api<Selbst>("POST", "/anmeldung", Object.fromEntries(daten)));
    } catch (e) {
      const { status, message } = e as Fehler;
      // 428: Das Passwort stimmt, es fehlt der Code. Beim ersten Mal ist das kein Fehler
      if (status === 428) setzeMitCode(true);
      if (status !== 428 || mitCode) setzeFehler(message);
      setzeLaeuft(false);
    }
  }
  return (
    <main className="anmeldung">
      <h1>Akufora</h1>
      <form onSubmit={(e) => { e.preventDefault(); void sende(new FormData(e.currentTarget)); }}>
        <Feld text={t("Anmeldename")}>
          <input name="name" autoComplete="username" autoCapitalize="none" required autoFocus />
        </Feld>
        <Feld text={t("Passwort")}>
          <input name="passwort" type="password" autoComplete="current-password" required />
        </Feld>
        {mitCode && <Codefeld ersatz />}
        <Hinweis fehler={fehler} />
        <button className="haupt" disabled={laeuft}>{t("Anmelden")}</button>
      </form>
      <Sprachwahl />
    </main>
  );
}

function Anwendung() {
  const [ich, setzeIch] = useState<Selbst | null>();
  const [fehler, setzeFehler] = useState("");
  const weg = useWeg();
  const nachrichten = useNachrichten(ich, weg);
  useEffect(() => {
    api<Selbst>("GET", "/ich").then(setzeIch, (e: Fehler) =>
      e.status === 401 ? setzeIch(null) : setzeFehler(e.message));
  }, []);
  // Abgelaufene Sitzung: zurueck zur Anmeldung, danach geht es auf derselben Seite weiter
  const abgemeldet = useCallback(() => setzeIch(null), []);

  if (fehler) return <main><Hinweis fehler={fehler} /></main>;
  if (ich === undefined) return <main><p>{t("Wird geladen …")}</p></main>;
  if (ich === null) return <Anmeldung fertig={setzeIch} />;

  async function meldeAb() {
    try {
      await api("DELETE", "/anmeldung");
      location.hash = "";
      setzeIch(null);
    } catch (e) {
      alert(meldung((e as Fehler).message)); // sonst glaubt man, abgemeldet zu sein
    }
  }
  const projekt = /^\/projekt\/([\w-]+)$/.exec(weg)?.[1];
  const hier = (ziel: string) => (weg === ziel ? ("page" as const) : undefined);
  return (
    <>
      <header>
        <a className="marke" href="#/">Akufora</a>
        <nav>
          <a href="#/" aria-current={hier("/")}>{t("Projekte")}
            {nachrichten > 0 && <span className="zahl" title={t("Anfragen oder wieder freie Projekte")}>{nachrichten}</span>}</a>
          {ich.verwaltung && <a href="#/konten" aria-current={hier("/konten")}>{t("Konten")}</a>}
          <a href="#/konto" aria-current={hier("/konto")}>{ich.anzeigename}</a>
          <Sprachwahl />
          <button className="schlicht" onClick={() => void meldeAb()}>{t("Abmelden")}</button>
        </nav>
      </header>
      <main>
        {ich.notfall && weg !== "/konto" && <p className="arbeit wichtig">{t("Mit einem Notfallcode angemeldet. Handy verloren?")}{" "}
          <a href="#/konto">{t("Neues Handy einrichten")}</a></p>}
        {projekt ? <Projektseite key={projekt} id={projekt} ich={ich} abgemeldet={abgemeldet} />
          : weg === "/konto" ? <Kontoseite ich={ich} geaendert={setzeIch} abgemeldet={abgemeldet} />
          : weg === "/konten" && ich.verwaltung ? <Kontenseite ich={ich} abgemeldet={abgemeldet} />
          : <Projektliste ich={ich} abgemeldet={abgemeldet} />}
      </main>
    </>
  );
}

createRoot(document.getElementById("akufora")!).render(<StrictMode><Anwendung /></StrictMode>);
