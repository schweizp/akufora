// SPDX-License-Identifier: GPL-3.0-or-later
import { type ReactNode, useCallback, useEffect, useState } from "react";
import { api, Fehler } from "./api";
import { meldung, t } from "./sprache";

export function Feld({ text, children }: { text: string; children: ReactNode }) {
  return <label className="feld"><span>{text}</span>{children}</label>;
}

/** Sechs Ziffern aus der App, mit Zifferntastatur; `ersatz`: Es geht auch ein Notfallcode. */
export function Codefeld({ ersatz = false }: { ersatz?: boolean }) {
  const [notfall, setzeNotfall] = useState(false);
  if (notfall) return (
    <>
      <Feld text={t("Notfallcode")}>
        <input key="notfall" name="code" autoComplete="off" autoCapitalize="characters" spellCheck={false}
          placeholder="ABCD-EFGH-IJKL" maxLength={20} required autoFocus />
      </Feld>
      <button type="button" className="schlicht" onClick={() => setzeNotfall(false)}>{t("Doch den Code aus der App verwenden")}</button>
    </>
  );
  return (
    <>
    <Feld text={t("Code aus der Authenticator-App")}>
      <input name="code" inputMode="numeric" autoComplete="one-time-code" pattern="\s*(\d\s*){6}" maxLength={10} required autoFocus />
    </Feld>
    {ersatz && <button type="button" className="schlicht" onClick={() => setzeNotfall(true)}>{t("Handy nicht da? Notfallcode verwenden")}</button>}
    </>
  );
}

export function Hinweis({ fehler = "", erfolg = "" }: { fehler?: string; erfolg?: string }) {
  if (fehler) return <p className="fehler" role="alert">⚠ {meldung(fehler)}</p>;
  return erfolg ? <p className="erfolg" role="status">✓ {erfolg}</p> : null;
}

/** Laedt Daten und fuehrt Aenderungen aus; danach steht wieder der Stand des Servers da. */
export function useDaten<T>(pfad: string, abgemeldet: () => void) {
  const [daten, setzeDaten] = useState<T>();
  const [fehler, setzeFehler] = useState("");
  const [laeuft, setzeLaeuft] = useState(false);
  const melde = useCallback((e: unknown) => {
    if (e instanceof Fehler && e.status === 401) abgemeldet();
    else setzeFehler(e instanceof Error ? e.message : String(e));
  }, [abgemeldet]);
  const lade = useCallback(
    () => api<T>("GET", pfad).then(setzeDaten).catch(melde), [pfad, melde]);
  useEffect(() => void lade(), [lade]);
  // Zurueck im Fenster steht der neueste Stand da, etwa ob ein Projekt wieder frei ist
  useEffect(() => {
    const neu = () => void lade();
    addEventListener("focus", neu);
    return () => removeEventListener("focus", neu);
  }, [lade]);
  /** true, wenn es geklappt hat */
  const tue = useCallback(async (aenderung: () => Promise<unknown>, neuLaden = true) => {
    setzeLaeuft(true);
    setzeFehler("");
    try {
      await aenderung();
      if (neuLaden) await lade();
      return true;
    } catch (e) {
      melde(e);
      return false;
    } finally {
      setzeLaeuft(false);
    }
  }, [lade, melde]);
  return { daten, fehler, laeuft, tue };
}
