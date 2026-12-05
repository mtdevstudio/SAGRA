using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

// Cosa mostrare nel pannello di una postazione
public class DatiPostazione
{
    public string titolo = "";
    public string stato = "";
    public Color coloreStato = UIStile.Grigio;
    public bool pulsaStato;
    public bool trema;
    public string vuoto = "";                                        // testo se non ci sono ingredienti
    public readonly List<(string testo, Color colore)> chips = new List<(string, Color)>();
    public string riga1 = "";
    public Color coloreRiga1 = UIStile.Crema;
    public string riga2 = "";
    public Color coloreRiga2 = UIStile.CremaScura;
    public float barra1 = -1f; public Color coloreBarra1 = UIStile.Giallo; public string testoBarra1 = "";
    public float barra2 = -1f; public Color coloreBarra2 = UIStile.Arancio; public string testoBarra2 = "";

    public void Pulisci()
    {
        titolo = stato = vuoto = riga1 = riga2 = testoBarra1 = testoBarra2 = "";
        pulsaStato = trema = false;
        chips.Clear();
        coloreRiga1 = UIStile.Crema; coloreRiga2 = UIStile.CremaScura;
        barra1 = barra2 = -1f;
    }
}

// Pannello a destra dello schermo, tipo "modale" di un sito: entra scorrendo quando sei
// vicino a una postazione, esce quando ti allontani. Mostra sempre la postazione piu' vicina.
// Le postazioni chiamano UIPostazione.Proponi(dati, distanza) ogni frame.
public class UIPostazione : MonoBehaviour
{
    const float L = 440f;          // larghezza pannello (px su 1920x1080)
    const float Pad = 26f;
    const int MaxChips = 8;

    static UIPostazione istanza;
    static DatiPostazione proposto;
    static float distProposta = float.MaxValue;
    static int frameProposta = -1;

    RectTransform pannello, contenuto, badge;
    CanvasGroup gruppo;
    Image badgeImg;
    Text titolo, badgeTxt, vuoto, riga1, riga2;
    readonly List<(RectTransform rt, Image pallino, Text txt)> chips = new List<(RectTransform, Image, Text)>();
    Barra b1, b2;
    float entrata;            // 0 fuori schermo .. 1 dentro
    float pop = 1f;
    string ultimoTitolo = "";

    class Barra { public RectTransform rt, piena; public Image pienaImg; public Text txt; }

    // ------------------------------------------------------------------ API per le postazioni
    public static float Distanza(Transform t)
    {
        var m = ManiGiocatore.Locale;
        if (m == null || m.cam == null) return float.MaxValue;
        return Vector3.Distance(m.cam.transform.position, t.position);
    }

    public static bool Vicino(Transform t, float distanza) => Distanza(t) < distanza;

    public static void Proponi(DatiPostazione d, float distanza)
    {
        if (istanza == null) Crea();
        if (frameProposta != Time.frameCount) { frameProposta = Time.frameCount; distProposta = float.MaxValue; proposto = null; }
        if (distanza < distProposta) { distProposta = distanza; proposto = d; }
    }

    static void Crea()
    {
        var go = new GameObject("UI_PannelloPostazione");
        var c = go.AddComponent<Canvas>();
        c.renderMode = RenderMode.ScreenSpaceOverlay;
        c.sortingOrder = 40;
        var sc = go.AddComponent<CanvasScaler>();
        sc.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        sc.referenceResolution = new Vector2(1920, 1080);
        sc.matchWidthOrHeight = 0.5f;
        istanza = go.AddComponent<UIPostazione>();
        istanza.Costruisci((RectTransform)go.transform);
    }

    void OnDestroy() { if (istanza == this) istanza = null; }

    // ------------------------------------------------------------------ costruzione
    void Costruisci(RectTransform root)
    {
        pannello = UIStile.Nodo(root, "Pannello");
        pannello.anchorMin = pannello.anchorMax = new Vector2(1f, 0.5f);
        pannello.pivot = new Vector2(1f, 0.5f);
        pannello.sizeDelta = new Vector2(L, 300);
        gruppo = pannello.gameObject.AddComponent<CanvasGroup>();
        gruppo.alpha = 0f;

        var ombra = UIStile.Pannello(pannello, "Ombra", UIStile.Ombra, 28);
        Riempi(ombra.rectTransform, -6, -14, 6, -2);
        var bordo = UIStile.Pannello(pannello, "Bordo", UIStile.Bordo, 28);
        Riempi(bordo.rectTransform, 0, 0, 0, 0);
        var fondo = UIStile.Pannello(pannello, "Fondo", UIStile.Fondo, 25);
        Riempi(fondo.rectTransform, 3, 3, 3, 3);
        // fascia del titolo, un filo piu' chiara
        var testata = UIStile.Pannello(fondo.rectTransform, "Testata", new Color(1f, 0.85f, 0.55f, 0.07f), 25);
        var tr = testata.rectTransform;
        tr.anchorMin = new Vector2(0, 1); tr.anchorMax = new Vector2(1, 1); tr.pivot = new Vector2(0.5f, 1);
        tr.offsetMin = new Vector2(0, -76); tr.offsetMax = new Vector2(0, 0);

        contenuto = UIStile.Nodo(pannello, "Contenuto");
        Riempi(contenuto, 0, 0, 0, 0);

        titolo = UIStile.Testo(contenuto, "Titolo", 38, UIStile.Crema, TextAnchor.MiddleLeft);
        UIStile.AltoSinistra(titolo.rectTransform, Pad, 14, 260, 50);

        badgeImg = UIStile.Pannello(contenuto, "Badge", UIStile.Grigio, 18);
        badge = badgeImg.rectTransform;
        badgeTxt = UIStile.Testo(badge, "Testo", 21, Color.white, TextAnchor.MiddleCenter);
        Riempi(badgeTxt.rectTransform, 0, 0, 0, 0);

        vuoto = UIStile.Testo(contenuto, "Vuoto", 23, UIStile.CremaScura, TextAnchor.UpperLeft);
        vuoto.horizontalOverflow = HorizontalWrapMode.Wrap;
        vuoto.lineSpacing = 1.15f;

        for (int i = 0; i < MaxChips; i++)
        {
            var p = UIStile.Pannello(contenuto, "Chip", new Color(1, 1, 1, 0.08f), 19);
            var dot = UIStile.Pannello(p.rectTransform, "Pallino", Color.white, 32);
            var r = dot.rectTransform;
            r.anchorMin = r.anchorMax = new Vector2(0f, 0.5f); r.pivot = new Vector2(0f, 0.5f);
            r.anchoredPosition = new Vector2(10, 0); r.sizeDelta = new Vector2(20, 20);
            var t = UIStile.Testo(p.rectTransform, "Nome", 22, UIStile.Crema, TextAnchor.MiddleLeft);
            var trr = t.rectTransform;
            trr.anchorMin = Vector2.zero; trr.anchorMax = Vector2.one;
            trr.offsetMin = new Vector2(38, 0); trr.offsetMax = new Vector2(-8, 0);
            chips.Add((p.rectTransform, dot, t));
        }

        riga1 = UIStile.Testo(contenuto, "Riga1", 25, UIStile.Crema, TextAnchor.UpperLeft);
        riga1.horizontalOverflow = HorizontalWrapMode.Wrap;
        riga2 = UIStile.Testo(contenuto, "Riga2", 21, UIStile.CremaScura, TextAnchor.UpperLeft);
        riga2.horizontalOverflow = HorizontalWrapMode.Wrap;
        b1 = NuovaBarra("Barra1");
        b2 = NuovaBarra("Barra2");
    }

    Barra NuovaBarra(string nome)
    {
        var bg = UIStile.Pannello(contenuto, nome, new Color(0, 0, 0, 0.45f), 17);
        var piena = UIStile.Pannello(bg.rectTransform, "Piena", UIStile.Giallo, 17);
        var pr = piena.rectTransform;
        pr.anchorMin = new Vector2(0, 0); pr.anchorMax = new Vector2(0, 1); pr.pivot = new Vector2(0, 0.5f);
        pr.anchoredPosition = Vector2.zero;
        var t = UIStile.Testo(bg.rectTransform, "Testo", 21, Color.white, TextAnchor.MiddleCenter);
        Riempi(t.rectTransform, 0, 0, 0, 0);
        return new Barra { rt = bg.rectTransform, piena = pr, pienaImg = piena, txt = t };
    }

    static void Riempi(RectTransform rt, float l, float b, float r, float t)
    {
        rt.anchorMin = Vector2.zero; rt.anchorMax = Vector2.one;
        rt.offsetMin = new Vector2(l, b); rt.offsetMax = new Vector2(-r, -t);
    }

    // ------------------------------------------------------------------ ogni frame
    void LateUpdate()
    {
        bool c = frameProposta == Time.frameCount && proposto != null;
        entrata = Mathf.MoveTowards(entrata, c ? 1f : 0f, Time.deltaTime * (c ? 4.5f : 6f));
        if (c)
        {
            if (proposto.titolo != ultimoTitolo) { ultimoTitolo = proposto.titolo; pop = 0f; }
            Impagina(proposto);
        }
        pop = Mathf.MoveTowards(pop, 1f, Time.deltaTime * 7f);

        // entra scorrendo da destra (con un piccolo rimbalzo) e sfuma
        float e = c ? UIStile.EaseOutBack(entrata) : entrata * entrata;
        gruppo.alpha = Mathf.Clamp01(entrata * 1.4f);
        pannello.anchoredPosition = new Vector2(Mathf.LerpUnclamped(L + 60f, -36f, e), 0f);
        pannello.localScale = Vector3.one * Mathf.LerpUnclamped(0.94f, 1f, UIStile.EaseOutBack(pop));
    }

    void Impagina(DatiPostazione d)
    {
        titolo.text = d.titolo;

        badge.gameObject.SetActive(!string.IsNullOrEmpty(d.stato));
        if (badge.gameObject.activeSelf)
        {
            badgeTxt.text = d.stato;
            float w = badgeTxt.preferredWidth + 30f;
            UIStile.AltoSinistra(badge, L - Pad - w, 21, w, 36);
            badgeImg.color = d.coloreStato;
            badge.localScale = Vector3.one * (d.pulsaStato ? 1f + Mathf.Sin(Time.time * 9f) * 0.07f : 1f);
        }

        float y = 94f;
        float utile = L - Pad * 2;

        vuoto.gameObject.SetActive(d.chips.Count == 0 && !string.IsNullOrEmpty(d.vuoto));
        if (vuoto.gameObject.activeSelf)
        {
            vuoto.text = d.vuoto;
            UIStile.AltoSinistra(vuoto.rectTransform, Pad, y, utile, 30);
            y += vuoto.preferredHeight + 12f;
        }

        float x = Pad;
        for (int i = 0; i < chips.Count; i++)
        {
            var ch = chips[i];
            bool on = i < d.chips.Count;
            ch.rt.gameObject.SetActive(on);
            if (!on) continue;
            ch.txt.text = d.chips[i].testo;
            ch.pallino.color = d.chips[i].colore;
            float w = ch.txt.preferredWidth + 50f;
            if (x + w > L - Pad && x > Pad) { x = Pad; y += 46f; }
            UIStile.AltoSinistra(ch.rt, x, y, w, 38);
            x += w + 8f;
        }
        if (d.chips.Count > 0) y += 50f;

        y = Riga(riga1, d.riga1, d.coloreRiga1, y, utile);
        y = Riga(riga2, d.riga2, d.coloreRiga2, y, utile);
        y = BarraPos(b1, d.barra1, d.coloreBarra1, d.testoBarra1, y, utile);
        y = BarraPos(b2, d.barra2, d.coloreBarra2, d.testoBarra2, y, utile);

        pannello.sizeDelta = new Vector2(L, y + 16f);
        contenuto.anchoredPosition = d.trema ? new Vector2(Mathf.Sin(Time.time * 70f) * 3f, 0f) : Vector2.zero;
    }

    float Riga(Text t, string testo, Color col, float y, float w)
    {
        bool on = !string.IsNullOrEmpty(testo);
        t.gameObject.SetActive(on);
        if (!on) return y;
        t.text = testo;
        t.color = col;
        UIStile.AltoSinistra(t.rectTransform, Pad, y, w, 30);
        return y + t.preferredHeight + 8f;
    }

    float BarraPos(Barra b, float valore, Color col, string testo, float y, float w)
    {
        bool on = valore >= 0f;
        b.rt.gameObject.SetActive(on);
        if (!on) return y;
        UIStile.AltoSinistra(b.rt, Pad, y + 4f, w, 34);
        float v = Mathf.Clamp01(valore);
        b.piena.gameObject.SetActive(v > 0.005f);
        b.piena.sizeDelta = new Vector2(Mathf.Max(34f, w * v), 0f);
        b.pienaImg.color = col;
        b.txt.text = testo;
        return y + 46f;
    }
}
