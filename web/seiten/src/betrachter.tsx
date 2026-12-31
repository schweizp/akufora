// SPDX-License-Identifier: GPL-3.0-or-later
// 3D-Ansicht: zeigt die Modelle, die Akufora in die Projektdatei gelegt hat (akufora/webansicht.py).
import { useEffect, useRef, useState } from "react";
import {
  Box3, Color, DirectionalLight, type Group, HemisphereLight, type Mesh, PerspectiveCamera, Scene,
  Vector3, WebGLRenderer,
} from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { api, type Fehler, type Stand } from "./api";
import { t } from "./sprache";
import { Feld, Hinweis } from "./teile";

const GRUND = "#e9edf1"; // hell wie in Akufora, auch im dunklen Farbschema: Karten und Kanten bleiben lesbar

/** Alles, was three.js braucht; React kennt davon nur diese Klasse. */
class Buehne {
  private szene = new Scene();
  private kamera = new PerspectiveCamera(45, 1, 0.1, 2000);
  private maler: WebGLRenderer;
  private steuerung: OrbitControls;
  private beobachter: ResizeObserver;
  private teile = new Map<string, Group>();
  private bestellt = 0;

  constructor(rahmen: HTMLElement) {
    this.maler = new WebGLRenderer({ antialias: true });
    this.maler.setPixelRatio(Math.min(devicePixelRatio, 2));
    rahmen.append(this.maler.domElement);
    this.szene.background = new Color(GRUND);
    const sonne = new DirectionalLight("white", 1.6);
    sonne.position.set(-1, 3, 2);
    this.szene.add(new HemisphereLight("white", "#8a929a", 2.2), sonne);
    this.steuerung = new OrbitControls(this.kamera, this.maler.domElement);
    this.steuerung.addEventListener("change", this.bestelle);
    this.steuerung.listenToKeyEvents(rahmen);
    this.beobachter = new ResizeObserver(() => {
      const { clientWidth: b, clientHeight: h } = rahmen;
      if (!b || !h) return;
      this.maler.setSize(b, h);
      this.kamera.aspect = b / h;
      this.kamera.updateProjectionMatrix();
      this.bestelle();
    });
    this.beobachter.observe(rahmen);
  }

  /** Zeichnet nur, wenn sich etwas geaendert hat; das schont den Akku. */
  private bestelle = () => {
    this.bestellt ||= requestAnimationFrame(() => {
      this.bestellt = 0;
      this.maler.render(this.szene, this.kamera);
    });
  };

  setze(name: "saal" | "karte", modell?: Group) {
    const alt = this.teile.get(name);
    if (alt) {
      this.szene.remove(alt);
      raeume(alt);
      this.teile.delete(name);
    }
    if (modell) {
      this.szene.add(modell);
      this.teile.set(name, modell);
    }
    this.bestelle();
  }

  /** Buehne in Akufora bei x = 0, Blick von hinten oben auf sie; oder genau von oben. */
  blicke(von: "schraeg" | "oben") {
    const saal = this.teile.get("saal");
    if (!saal) return;
    const kasten = new Box3().setFromObject(saal);
    const mitte = kasten.getCenter(new Vector3());
    const radius = kasten.getSize(new Vector3()).length() / 2;
    const richtung = von === "oben" ? new Vector3(0.001, 1, 0) : new Vector3(0.9, 0.8, 0.6);
    const weite = radius / Math.sin((this.kamera.fov * Math.PI) / 360) / Math.min(1, this.kamera.aspect);
    this.kamera.position.copy(mitte).addScaledVector(richtung.normalize(), weite);
    this.kamera.near = weite / 500;
    this.kamera.far = weite * 6;
    this.kamera.updateProjectionMatrix();
    this.steuerung.target.copy(mitte);
    this.steuerung.maxDistance = weite * 3;
    this.steuerung.update();
    this.bestelle();
  }

  schliesse() {
    cancelAnimationFrame(this.bestellt);
    this.beobachter.disconnect();
    this.steuerung.dispose();
    for (const teil of this.teile.values()) raeume(teil);
    this.maler.dispose();
    this.maler.domElement.remove();
  }
}

/** Speicher der Grafikkarte freigeben; three.js macht das nicht von selbst. */
function raeume(teil: Group) {
  teil.traverse((o) => {
    const netz = o as Mesh;
    netz.geometry?.dispose();
    for (const stoff of [netz.material ?? []].flat()) {
      (stoff as { map?: { dispose(): void } }).map?.dispose();
      stoff.dispose();
    }
  });
}

export default function Betrachter({ pfad, abgemeldet }: { pfad: string; abgemeldet: () => void }) {
  const rahmen = useRef<HTMLDivElement>(null);
  const [buehne, setzeBuehne] = useState<Buehne>();
  const [staende, setzeStaende] = useState<Stand[]>();
  const [nr, setzeNr] = useState(0);
  const [karte, setzeKarte] = useState(0); // -1: ohne Karte
  const [laedt, setzeLaedt] = useState(true);
  const [fehler, setzeFehler] = useState("");

  useEffect(() => {
    api<{ staende: Stand[] }>("GET", pfad).then((a) => setzeStaende(a.staende), (e: Fehler) =>
      e.status === 401 ? abgemeldet() : setzeFehler(e.message));
  }, [pfad, abgemeldet]);

  useEffect(() => {
    let b: Buehne;
    try {
      b = new Buehne(rahmen.current!);
    } catch {
      setzeFehler("Dieser Browser kann keine 3D-Bilder zeigen (WebGL fehlt).");
      return;
    }
    setzeBuehne(b);
    return () => b.schliesse();
  }, []);

  const stand = staende?.[nr];
  const gewaehlt = stand?.karten[karte];
  function useModell(teil: "saal" | "karte", datei?: string) {
    useEffect(() => {
      if (!buehne) return;
      if (!datei) return buehne.setze(teil);
      let gilt = true; // sonst gewaenne nach schnellem Umschalten das langsamere Modell
      setzeLaedt(true);
      setzeFehler("");
      new GLTFLoader().loadAsync(`/api${pfad}/${datei}`).then(
        ({ scene }) => {
          if (!gilt) return raeume(scene);
          buehne.setze(teil, scene);
          if (teil === "saal") buehne.blicke("schraeg");
          setzeLaedt(false);
        },
        () => {
          if (!gilt) return;
          setzeFehler("Die 3D-Ansicht lässt sich nicht laden. Bitte die Seite neu laden.");
          setzeLaedt(false);
        },
      );
      return () => { gilt = false; };
    }, [teil, datei]);
  }
  useModell("saal", stand?.saal);
  useModell("karte", gewaehlt?.modell);

  return (
    <div className="betrachter">
      <Hinweis fehler={fehler} />
      {staende && (
        <div className="knoepfe">
          {staende.length > 1 && (
            <Feld text={t("Variante")}>
              <select value={nr} onChange={(e) => { setzeNr(+e.target.value); setzeKarte(0); }}>
                {staende.map((s, i) => <option key={i} value={i}>{s.name}</option>)}
              </select>
            </Feld>
          )}
          {!!stand?.karten.length && (
            <Feld text={t("Karte")}>
              <select value={karte} onChange={(e) => setzeKarte(+e.target.value)}>
                {stand.karten.map((k, i) => <option key={i} value={i}>{k.titel}</option>)}
                <option value={-1}>{t("Ohne Karte")}</option>
              </select>
            </Feld>
          )}
          <button onClick={() => buehne?.blicke("schraeg")}>{t("Ganzer Saal")}</button>
          <button onClick={() => buehne?.blicke("oben")}>{t("Von oben")}</button>
          {stand?.report && (
            <a className="knopf" href={`/api${pfad}/${stand.report}`} download={`${stand.name} - Report.pdf`}>
              {t("Report (PDF)")}
            </a>
          )}
        </div>
      )}
      <div className="bild">
        <div ref={rahmen} className="buehne" tabIndex={0} role="img"
          aria-label={`${t("3D-Ansicht")}: ${stand?.name ?? ""}, ${gewaehlt?.text ?? ""}`} />
        {gewaehlt && (
          <img className="legende" src={`/api${pfad}/${gewaehlt.legende}`} alt={`${t("Legende")}: ${gewaehlt.text}`} />
        )}
        {laedt && !fehler && <p className="laedt" role="status">{t("Wird geladen …")}</p>}
      </div>
      <p className="klein">{t("Drehen: linke Maustaste oder ein Finger. Zoomen: Mausrad oder zwei Finger. Verschieben: rechte Maustaste, zwei Finger oder Pfeiltasten.")}</p>
    </div>
  );
}
