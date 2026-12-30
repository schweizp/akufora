// SPDX-License-Identifier: GPL-3.0-or-later
// Texte stehen im Code deutsch in t("…"), hier die englische Fassung. `npm test` meldet, was fehlt.

const ENGLISCH: Record<string, string> = {
  "Abbrechen": "Cancel",
  "Abmelden": "Sign out",
  "Akufora-Projekt (.akufora)": "Akufora project (.akufora)",
  "Alle Projekte": "All projects",
  "Anmeldename": "User name",
  "Anmelden": "Sign in",
  "Anzeigename": "Display name",
  "Bearbeiten": "Edit",
  "Bearbeiten: dazu neue Fassungen hochladen": "Edit: also upload new versions",
  "Beschreibung": "Description",
  "Besitzen": "Own",
  "Besitzen: dazu freigeben und löschen": "Own: also share and delete",
  "Bisheriges Passwort": "Current password",
  "Das Projekt „{name}“ mit allen Fassungen endgültig löschen?": "Permanently delete the project “{name}” with all versions?",
  "Datei wird geprüft …": "Checking the file …",
  "Entsperren": "Unlock",
  "Fassung {n} endgültig löschen?": "Permanently delete version {n}?",
  "Fassungen": "Versions",
  "Freigeben": "Share",
  "Freigegeben für": "Shared with",
  "gesperrt": "locked",
  "Größe": "Size",
  "Herunterladen": "Download",
  "Hochgeladen": "Uploaded",
  "Hochladen": "Upload",
  "In Akufora unter „Datei → Kopie zum Weitergeben“ lässt sich eine kleine Kopie ohne Ergebnisse erstellen.":
    "In Akufora, “File → Copy to pass on” creates a small copy without results.",
  "Kommentar": "Comment",
  "Konten": "Accounts",
  "Konto anlegen": "Create account",
  "Lesen": "View",
  "Lesen: ansehen und herunterladen": "View: view and download",
  "Löschen": "Delete",
  "Mindestens 12 Zeichen": "At least 12 characters",
  "Mit dem Projekt gehen auch enthaltene Daten von Herstellern an alle Personen, für die es freigegeben ist.":
    "Manufacturer data contained in the project also goes to everyone it is shared with.",
  "Name": "Name",
  "Neue Fassung hochladen": "Upload a new version",
  "Neues Passwort": "New password",
  "Neues Passwort für {name} (mindestens 12 Zeichen):": "New password for {name} (at least 12 characters):",
  "Neues Projekt": "New project",
  "Noch keine Fassung. Die erste kommt unten dazu.": "No version yet. Add the first one below.",
  "Noch keine Projekte. Lege eines an, oder lass dir eines freigeben.": "No projects yet. Create one, or ask someone to share one.",
  "Passwort": "Password",
  "Passwort ändern": "Change password",
  "Passwort geändert. Andere Geräte sind abgemeldet.": "Password changed. Other devices are signed out.",
  "Passwort neu setzen": "Reset password",
  "Person": "Person",
  "Projekt anlegen": "Create project",
  "Projekt löschen": "Delete project",
  "Projekte": "Projects",
  "Recht": "Permission",
  "Speichern": "Save",
  "Sperren": "Lock",
  "Verwaltung": "Administration",
  "Verwaltung: darf Konten anlegen und sperren": "Administration: may create and lock accounts",
  "Wegnehmen": "Remove",
  "Wird geladen …": "Loading …",
  "Zuletzt geändert": "Last changed",
  "Zugriff für {name} wegnehmen?": "Remove access for {name}?",
  "{n} % hochgeladen": "{n} % uploaded",
  // Meldungen vom Server
  "Bitte anmelden.": "Please sign in.",
  "Das bisherige Passwort stimmt nicht.": "The current password is wrong.",
  "Das darf nur die Verwaltung.": "Only administrators may do this.",
  "Das eigene Konto lässt sich nicht sperren oder herabstufen.": "You cannot lock or downgrade your own account.",
  "Das hat nicht geklappt. Bitte noch einmal versuchen.": "That did not work. Please try again.",
  "Das ist keine lesbare Akufora-Projektdatei.": "This is not a readable Akufora project file.",
  "Das Passwort braucht 12 bis 200 Zeichen.": "The password needs 12 to 200 characters.",
  "Der Server antwortet nicht. Bitte die Verbindung prüfen und noch einmal versuchen.":
    "The server does not respond. Please check the connection and try again.",
  "Die Länge der Datei fehlt.": "The length of the file is missing.",
  "Dieses Konto gibt es nicht.": "This account does not exist.",
  "Diese Fassung gibt es nicht.": "This version does not exist.",
  "Diesen Anmeldenamen gibt es nicht.": "This user name does not exist.",
  "Diesen Anmeldenamen gibt es schon.": "This user name already exists.",
  "Dieses Projekt gibt es nicht, oder es fehlt das Recht dazu.": "This project does not exist, or you have no permission.",
  "Gerade lädt jemand anderes hoch. Bitte gleich noch einmal.": "Someone else is uploading right now. Please try again shortly.",
  "Hochladen abgebrochen.": "Upload cancelled.",
  "Mindestens eine Person muss das Projekt besitzen.": "At least one person must own the project.",
  "Name oder Passwort stimmt nicht.": "User name or password is wrong.",
  "Zu viele Versuche. Bitte in 15 Minuten noch einmal.": "Too many attempts. Please try again in 15 minutes.",
  "Auf dem Server ist nicht genug Platz.": "There is not enough space on the server.",
  "Die Projektdatei ist zu umfangreich.": "The project file is too large.",
  "Die Übertragung ist unvollständig.": "The transfer is incomplete.",
  "Die Datei ist zu groß, erlaubt sind {n} MB. Eine Kopie ohne Ergebnisse ist meist viel kleiner.":
    "The file is too large, {n} MB are allowed. A copy without results is usually much smaller.",
};

export type Sprache = "de" | "en";
const gemerkt = localStorage.getItem("sprache");
export const sprache: Sprache =
  gemerkt === "de" || gemerkt === "en" ? gemerkt : navigator.language.startsWith("de") ? "de" : "en";
document.documentElement.lang = sprache;

export function wechsle(neu: Sprache) {
  localStorage.setItem("sprache", neu);
  location.reload();
}

export function t(text: string, werte: Record<string, string | number> = {}): string {
  const fassung = sprache === "en" ? (ENGLISCH[text] ?? text) : text;
  return fassung.replace(/\{(\w+)\}/g, (ganz, name) => String(werte[name] ?? ganz));
}

/** Meldung des Servers; die einzige mit einer Zahl darin wird darueber wiedererkannt. */
export function meldung(text: string): string {
  const mb = /erlaubt sind (\d+) MB/.exec(text);
  return mb ? t(text.replace(`${mb[1]} MB`, "{n} MB"), { n: mb[1] }) : t(text);
}

const zeit = new Intl.DateTimeFormat(sprache, { dateStyle: "medium", timeStyle: "short" });
export const datum = (iso: string) => zeit.format(new Date(iso));

export function groesse(byte: number): string {
  const stufen = ["B", "KB", "MB", "GB"];
  const i = Math.min(Math.floor(Math.log(Math.max(byte, 1)) / Math.log(1024)), 3);
  const zahl = (byte / 1024 ** i).toLocaleString(sprache, { maximumFractionDigits: i > 1 ? 1 : 0 });
  return `${zahl} ${stufen[i]}`;
}
