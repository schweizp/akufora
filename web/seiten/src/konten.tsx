// SPDX-License-Identifier: GPL-3.0-or-later
import { useEffect, useState } from "react";
import { api, type FaktorNeu, type Konto, type Selbst, type SelbstMitCodes } from "./api";
import { t } from "./sprache";
import { Codefeld, Feld, Hinweis, useDaten } from "./teile";

type Angaben = { ich: Konto; abgemeldet: () => void };
type Eigenes = { ich: Selbst; abgemeldet: () => void; geaendert: (ich: Selbst) => void };

/** Nur jetzt zu sehen: Gespeichert ist am Server nur, woran er sie erkennt. */
function Notfallcodes({ codes, name, fertig }: { codes: string[]; name: string; fertig: () => void }) {
  const [erfolg, setzeErfolg] = useState("");
  const text = `Akufora ${location.host}, ${name}\n${t("Notfallcodes, jeder gilt einmal:")}\n\n${codes.join("\n")}\n`;
  function speichere() {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    a.download = "akufora-notfallcodes.txt";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10_000);
  }
  return (
    <div className="arbeit wichtig">
      <h3>{t("Notfallcodes jetzt aufheben")}</h3>
      <p>{t("Ist das Handy weg, meldest du dich mit deinem Passwort und einem dieser Codes an. Jeder gilt einmal. Hier stehen sie nur jetzt.")}</p>
      <ul className="codes">{codes.map((c) => <li key={c}><code>{c}</code></li>)}</ul>
      <p>{t("Am besten ausdrucken oder in einem Passwortspeicher ablegen, nicht nur auf dem Handy.")}</p>
      <Hinweis erfolg={erfolg} />
      <div className="knoepfe">
        <button onClick={speichere}>{t("Als Textdatei speichern")}</button>
        <button onClick={() => void navigator.clipboard.writeText(text).then(
          () => setzeErfolg(t("Kopiert.")), () => alert(t("Kopieren geht hier nicht. Bitte die Codes markieren.")))}>{t("Kopieren")}</button>
        <button className="haupt" onClick={fertig}>{t("Ich habe sie aufgehoben")}</button>
      </div>
    </div>
  );
}

/** Aendern verlangt Passwort und Code: Ein offener Browser allein genuegt nicht. */
function ZweiterFaktor({ ich, geaendert, abgemeldet }: Eigenes) {
  const { fehler, laeuft, tue } = useDaten<Konto>("/ich", abgemeldet);
  const [offen, setzeOffen] = useState<"" | "faktor" | "codes">("");
  const [neu, setzeNeu] = useState<FaktorNeu>();
  const [codes, setzeCodes] = useState<string[]>();
  const an = ich.zweiter_faktor;
  useEffect(() => {
    setzeNeu(undefined);
    if (offen && !an) void tue(async () => setzeNeu(await api<FaktorNeu>("GET", "/ich/zweiter-faktor")), false);
  }, [offen, an, tue]);
  async function sende(daten: FormData) {
    const angaben = Object.fromEntries(daten);
    const gut = await tue(async () => {
      if (an && offen === "faktor") return geaendert(await api<Selbst>("POST", "/ich/zweiter-faktor/entfernen", angaben));
      const antwort = an ? await api<SelbstMitCodes>("POST", "/ich/notfallcodes", angaben)
        : await api<SelbstMitCodes>("PUT", "/ich/zweiter-faktor", { ...angaben, geheimnis: neu!.geheimnis });
      setzeCodes(antwort.codes);
      geaendert(antwort.ich);
    }, false);
    // Nach dem verlorenen Handy geht es gleich mit dem neuen weiter
    if (gut && !(ich.notfall && offen === "faktor")) setzeOffen("");
  }
  const tat = !an ? t("Einrichten") : offen === "codes" ? t("Neue Notfallcodes") : t("Entfernen");
  return (
    <section>
      <h2>{t("Zweiter Faktor")}</h2>
      {an ? <Hinweis erfolg={t("Eingerichtet. Beim Anmelden fragt Akufora zusätzlich nach einem Code vom Handy.")} />
        : <p>{t("Mit einem Code vom Handy kommt niemand in dein Konto, der nur das Passwort kennt.")}{" "}
          {ich.verwaltung && <strong>{t("Für die Verwaltung der Konten ist er nötig.")}</strong>}</p>}
      {codes && <Notfallcodes codes={codes} name={ich.name} fertig={() => setzeCodes(undefined)} />}
      {an && !codes && <p className={ich.notfallcodes < 4 ? "wichtig" : ""}>
        {ich.notfallcodes ? t("Notfallcodes übrig: {zahl}", { zahl: String(ich.notfallcodes) }) : t("Keine Notfallcodes mehr. Ohne sie hilft bei verlorenem Handy nur die Verwaltung.")}</p>}
      {ich.notfall && !offen && <p className="arbeit wichtig">{t("Handy verloren? Entferne das alte und richte gleich danach das neue ein. Nach der Anmeldung mit einem Notfallcode geht das eine Stunde lang ohne weiteren Code. Hast du das Handy nur gerade nicht dabei, ist nichts zu tun.")}</p>}
      {!offen && !codes && <div className="knoepfe">
        <button className={ich.notfall ? "haupt" : ""} onClick={() => setzeOffen("faktor")}>{!an ? t("Einrichten") : ich.notfall ? t("Altes Handy entfernen") : t("Entfernen")}</button>
        {an && <button onClick={() => setzeOffen("codes")}>{t("Neue Notfallcodes")}</button>}
      </div>}
      {!offen || (!an && !neu) ? <Hinweis fehler={fehler} /> : (
        <form key={String(an) + offen} onSubmit={(e) => { e.preventDefault(); void sende(new FormData(e.currentTarget)); }}>
          {neu && <>
            <p>{t("1. Eine Authenticator-App öffnen, zum Beispiel Aegis, 2FAS, Google oder Microsoft Authenticator.")}</p>
            <p>{t("2. Dieses Bild damit scannen, oder am Handy den Link darunter antippen.")}</p>
            <img className="qr" src={neu.bild} alt={t("QR-Code für die Authenticator-App")} />
            <p><a href={neu.adresse}>{t("In der App öffnen")}</a>
              <small>{t("Von Hand eintippen:")} <code>{neu.geheimnis.match(/.{4}/g)!.join(" ")}</code></small></p>
            <p>{t("3. Den Code aus der App und dein Passwort eingeben.")}</p>
          </>}
          {offen === "codes" && <p>{t("Du bekommst zehn neue Codes. Die bisherigen gelten dann nicht mehr.")}</p>}
          {!ich.notfall && <Codefeld ersatz={an} />}
          <Feld text={t("Jetziges Passwort")}>
            <input name="passwort" type="password" autoComplete="current-password" required />
          </Feld>
          <Hinweis fehler={fehler} />
          <div className="knoepfe">
            <button className="haupt" disabled={laeuft}>{tat}</button>
            <button type="button" onClick={() => setzeOffen("")}>{t("Abbrechen")}</button>
          </div>
        </form>
      )}
    </section>
  );
}

export function Kontoseite({ ich, geaendert, abgemeldet }: Eigenes) {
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
        <Feld text={t("Jetziges Passwort")}>
          <input name="bisher" type="password" autoComplete="current-password" required />
        </Feld>
        <Feld text={`${t("Neues Passwort")} (${t("Mindestens 12 Zeichen")})`}>
          <input name="neu" type="password" autoComplete="new-password" minLength={12} maxLength={200} required />
        </Feld>
        <Hinweis fehler={fehler} erfolg={erfolg} />
        <button className="haupt" disabled={laeuft}>{t("Passwort ändern")}</button>
      </form>
      <ZweiterFaktor ich={ich} geaendert={geaendert} abgemeldet={abgemeldet} />
    </>
  );
}

export function Kontenseite(angaben: Angaben) {
  return angaben.ich.zweiter_faktor ? <Konten {...angaben} /> : (
    <>
      <h1>{t("Konten")}</h1>
      <p>{t("Dafür zuerst den zweiten Faktor einrichten.")}{" "}
        <a href="#/konto">{t("Zum eigenen Konto")}</a></p>
    </>
  );
}

function Konten({ ich, abgemeldet }: Angaben) {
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
            <td>{[b.verwaltung && t("Verwaltung"), b.anlegen && t("Projekte anlegen")].filter(Boolean).join(", ")}
              <small>{b.zweiter_faktor && t("mit zweitem Faktor")}</small></td>
            <td className="knoepfe">
              <button disabled={laeuft} onClick={() => void aendere(b, { anlegen: !b.anlegen })}>
                {b.anlegen ? t("Anlegen verbieten") : t("Anlegen erlauben")}
              </button>
              {b.id !== ich.id && <>
              {b.zweiter_faktor && <button disabled={laeuft} onClick={() => {
                if (confirm(t("Zweiten Faktor von {name} entfernen? Danach genügt das Passwort.", { name: b.anzeigename })))
                  void aendere(b, { zweiter_faktor: false });
              }}>{t("Zweiten Faktor entfernen")}</button>}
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
          const angaben = { ...Object.fromEntries(f), verwaltung: f.has("verwaltung"), anlegen: f.has("anlegen") };
          void tue(() => api("POST", "/benutzer", angaben)).then((gut) => gut && formular.reset());
        }}>
          <Feld text={t("Anzeigename")}><input name="anzeigename" required maxLength={100} /></Feld>
          <Feld text={`${t("Anmeldename")} (a–z, 0–9, . _ -)`}>
            <input name="name" required pattern="[a-z0-9][a-z0-9._\-]{1,63}" autoCapitalize="none" autoComplete="off" />
          </Feld>
          <Feld text={`${t("Passwort")} (${t("Mindestens 12 Zeichen")})`}>
            <input name="passwort" type="password" autoComplete="new-password" minLength={12} maxLength={200} required />
          </Feld>
          <label className="haken"><input name="anlegen" type="checkbox" /> {t("Darf Projekte anlegen (für Personen im Team)")}</label>
          <label className="haken"><input name="verwaltung" type="checkbox" /> {t("Verwaltung: darf Konten anlegen und sperren")}</label>
          <button className="haupt" disabled={laeuft}>{t("Konto anlegen")}</button>
        </form>
      </section>
    </>
  );
}
