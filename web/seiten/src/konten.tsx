// SPDX-License-Identifier: GPL-3.0-or-later
import { useState } from "react";
import { api, type Konto } from "./api";
import { t } from "./sprache";
import { Feld, Hinweis, useDaten } from "./teile";

type Angaben = { ich: Konto; abgemeldet: () => void };

export function Kontoseite({ ich, abgemeldet }: Angaben) {
  const { fehler, laeuft, tue } = useDaten<Konto>("/ich", abgemeldet);
  const [erfolg, setzeErfolg] = useState("");
  async function sende(formular: HTMLFormElement) {
    setzeErfolg("");
    if (await tue(() => api("PUT", "/ich/passwort", Object.fromEntries(new FormData(formular))))) {
      formular.reset();
      setzeErfolg(t("Passwort geändert. Andere Geräte sind abgemeldet."));
    }
  }
  return (
    <>
      <h1>{ich.anzeigename}</h1>
      <h2>{t("Passwort ändern")}</h2>
      <form onSubmit={(e) => { e.preventDefault(); void sende(e.currentTarget); }}>
        <input type="text" name="username" autoComplete="username" value={ich.name} readOnly hidden disabled />
        <Feld text={t("Bisheriges Passwort")}>
          <input name="bisher" type="password" autoComplete="current-password" required />
        </Feld>
        <Feld text={`${t("Neues Passwort")} (${t("Mindestens 12 Zeichen")})`}>
          <input name="neu" type="password" autoComplete="new-password" minLength={12} maxLength={200} required />
        </Feld>
        <Hinweis fehler={fehler} erfolg={erfolg} />
        <button className="haupt" disabled={laeuft}>{t("Passwort ändern")}</button>
      </form>
    </>
  );
}

export function Kontenseite({ ich, abgemeldet }: Angaben) {
  const { daten, fehler, laeuft, tue } = useDaten<Konto[]>("/benutzer", abgemeldet);
  const [gewaehlt, waehle] = useState<Konto>();
  const aendere = (b: Konto, aenderung: object) => tue(() => api("PATCH", `/benutzer/${b.id}`, aenderung));
  return (
    <>
      <h1>{t("Konten")}</h1>
      <Hinweis fehler={fehler} />
      <div className="tabelle"><table>
        <thead><tr><th>{t("Person")}</th><th>{t("Recht")}</th><th /></tr></thead>
        <tbody>{daten?.map((b) => (
          <tr key={b.id}>
            <td>{b.anzeigename}<small>{b.name}{!b.aktiv && ` · ${t("gesperrt")}`}</small></td>
            <td>{b.verwaltung && t("Verwaltung")}</td>
            <td className="knoepfe">{b.id !== ich.id && <>
              <button disabled={laeuft} onClick={() => waehle(b)}>{t("Passwort neu setzen")}</button>
              <button disabled={laeuft} onClick={() => void aendere(b, { aktiv: !b.aktiv })}>
                {b.aktiv ? t("Sperren") : t("Entsperren")}
              </button>
            </>}</td>
          </tr>
        ))}</tbody>
      </table></div>
      {gewaehlt && (
        <form key={gewaehlt.id} onSubmit={(e) => {
          e.preventDefault();
          void aendere(gewaehlt, Object.fromEntries(new FormData(e.currentTarget)))
            .then((gut) => gut && waehle(undefined));
        }}>
          <Feld text={t("Neues Passwort für {name} (mindestens 12 Zeichen):", { name: gewaehlt.anzeigename })}>
            <input name="passwort" type="password" autoComplete="new-password" minLength={12} maxLength={200} required autoFocus />
          </Feld>
          <div className="knoepfe">
            <button className="haupt" disabled={laeuft}>{t("Speichern")}</button>
            <button type="button" onClick={() => waehle(undefined)}>{t("Abbrechen")}</button>
          </div>
        </form>
      )}
      <section>
        <h2>{t("Konto anlegen")}</h2>
        <form onSubmit={(e) => {
          e.preventDefault();
          const formular = e.currentTarget, f = new FormData(formular);
          const angaben = { ...Object.fromEntries(f), verwaltung: f.has("verwaltung") };
          void tue(() => api("POST", "/benutzer", angaben)).then((gut) => gut && formular.reset());
        }}>
          <Feld text={t("Anzeigename")}><input name="anzeigename" required maxLength={100} /></Feld>
          <Feld text={`${t("Anmeldename")} (a–z, 0–9, . _ -)`}>
            <input name="name" required pattern="[a-z0-9][a-z0-9._\-]{1,63}" autoCapitalize="none" autoComplete="off" />
          </Feld>
          <Feld text={`${t("Passwort")} (${t("Mindestens 12 Zeichen")})`}>
            <input name="passwort" type="password" autoComplete="new-password" minLength={12} maxLength={200} required />
          </Feld>
          <label className="haken"><input name="verwaltung" type="checkbox" /> {t("Verwaltung: darf Konten anlegen und sperren")}</label>
          <button className="haupt" disabled={laeuft}>{t("Konto anlegen")}</button>
        </form>
      </section>
    </>
  );
}
