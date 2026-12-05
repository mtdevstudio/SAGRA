using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

// Barra dei comandi in basso al centro: tasti disegnati come veri tasti (E, Q, mouse)
// dentro una pillola scura, con animazione quando cambia. Durante la mescolata
// mostra un anello al centro dello schermo che si riempie con la velocita' del giro.
public class PromptInterazione : MonoBehaviour
{
    public enum Tasto { E, Q, MouseSx, MouseDx }

    struct Segmento { public Tasto tasto; public string testo; }

    class Pezzo
    {
        public RectTransform rt;
        public Image tastoOmbra, tasto, icona;
        public Text lettera, testo;
    }

    const int MaxPezzi = 3;
    RectTransform barra, pillola;
    CanvasGroup gruppoBarra;
    readonly List<Pezzo> pezzi = new List<Pezzo>();
    readonly List<Segmento> attuali = new List<Segmento>();
    string firma = "";
    float pop = 1f, alpha;

    // mescolata
    RectTransform anelloRt, pallinoOrbita;
    Image anelloFondo, anelloPieno;
    Text testoMescola;
    CanvasGroup gruppoMescola;
    float alphaMescola, orbita;
    bool mescola;
    float velMescola;

    public static PromptInterazione Crea()
    {
        var go = new GameObject("UI_Comandi");
        var c = go.AddComponent<Canvas>();
        c.renderMode = RenderMode.ScreenSpaceOverlay;
        c.sortingOrder = 50;
        var sc = go.AddComponent<CanvasScaler>();
        sc.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        sc.referenceResolution = new Vector2(1920, 1080);
        sc.matchWidthOrHeight = 0.5f;
        var p = go.AddComponent<PromptInterazione>();
        p.Costruisci((RectTransform)go.transform);
        return p;
    }

    void Costruisci(RectTransform root)
    {
        barra = UIStile.Nodo(root, "Barra");
        barra.anchorMin = barra.anchorMax = new Vector2(0.5f, 0f);
        barra.pivot = new Vector2(0.5f, 0f);
        barra.anchoredPosition = new Vector2(0, 150);
        gruppoBarra = barra.gameObject.AddComponent<CanvasGroup>();

        var ombra = UIStile.Pannello(barra, "Ombra", UIStile.Ombra, 34);
        var pill = UIStile.Pannello(barra, "Pillola", new Color(UIStile.Fondo.r, UIStile.Fondo.g, UIStile.Fondo.b, 0.88f), 34);
        pillola = pill.rectTransform;
        var bordo = pill.gameObject.AddComponent<Outline>();   // filo dorato attorno alla pillola
        bordo.effectColor = new Color(UIStile.Bordo.r, UIStile.Bordo.g, UIStile.Bordo.b, 0.6f);
        bordo.effectDistance = new Vector2(2f, -2f);
        Centra(ombra.rectTransform); Centra(pillola);
        ombra.rectTransform.anchoredPosition = new Vector2(0, -5);
        ombraBarra = ombra.rectTransform;

        for (int i = 0; i < MaxPezzi; i++) pezzi.Add(NuovoPezzo(pillola));

        // --- anello mescolata al centro
        var m = UIStile.Nodo(root, "Mescola");
        m.anchorMin = m.anchorMax = new Vector2(0.5f, 0.5f);
        m.anchoredPosition = new Vector2(0, -150);
        m.sizeDelta = new Vector2(150, 150);
        gruppoMescola = m.gameObject.AddComponent<CanvasGroup>();
        anelloRt = m;
        anelloFondo = Img(m, "Fondo", UIStile.Anello(), new Color(0, 0, 0, 0.45f), 150);
        anelloPieno = Img(m, "Pieno", UIStile.Anello(), UIStile.Verde, 150);
        anelloPieno.type = Image.Type.Filled;
        anelloPieno.fillMethod = Image.FillMethod.Radial360;
        anelloPieno.fillOrigin = (int)Image.Origin360.Top;
        var mouseIco = Img(m, "Mouse", UIStile.Mouse(), UIStile.Crema, 0);
        mouseIco.rectTransform.sizeDelta = new Vector2(42, 56);
        pallinoOrbita = Img(m, "Orbita", UIStile.Cerchio(), UIStile.Crema, 22).rectTransform;
        testoMescola = UIStile.Testo(m, "Testo", 38, UIStile.Crema, TextAnchor.MiddleCenter);
        testoMescola.rectTransform.anchoredPosition = new Vector2(0, -110);
        testoMescola.rectTransform.sizeDelta = new Vector2(600, 50);
        gruppoMescola.alpha = 0f;
    }

    RectTransform ombraBarra;

    static void Centra(RectTransform rt)
    {
        rt.anchorMin = rt.anchorMax = new Vector2(0.5f, 0f);
        rt.pivot = new Vector2(0.5f, 0f);
        rt.anchoredPosition = Vector2.zero;
    }

    static Image Img(RectTransform p, string n, Sprite s, Color c, float size)
    {
        var rt = UIStile.Nodo(p, n);
        rt.anchorMin = rt.anchorMax = new Vector2(0.5f, 0.5f);
        rt.sizeDelta = new Vector2(size, size);
        var i = rt.gameObject.AddComponent<Image>();
        i.sprite = s; i.color = c; i.raycastTarget = false;
        return i;
    }

    Pezzo NuovoPezzo(RectTransform parent)
    {
        var p = new Pezzo();
        p.rt = UIStile.Nodo(parent, "Pezzo");
        p.rt.anchorMin = p.rt.anchorMax = new Vector2(0f, 0.5f);
        p.rt.pivot = new Vector2(0f, 0.5f);
        // tasto con "spessore": ombra scura sotto + tasto crema sopra
        p.tastoOmbra = UIStile.Pannello(p.rt, "TastoOmbra", new Color(0.55f, 0.45f, 0.32f), 10);
        p.tasto = UIStile.Pannello(p.rt, "Tasto", UIStile.Crema, 10);
        foreach (var t in new[] { p.tastoOmbra.rectTransform, p.tasto.rectTransform })
        {
            t.anchorMin = t.anchorMax = new Vector2(0f, 0.5f); t.pivot = new Vector2(0f, 0.5f);
            t.sizeDelta = new Vector2(46, 46);
        }
        p.tastoOmbra.rectTransform.anchoredPosition = new Vector2(0, -4);
        p.tasto.rectTransform.anchoredPosition = new Vector2(0, 0);
        p.lettera = UIStile.Testo(p.tasto.rectTransform, "Lettera", 30, new Color(0.18f, 0.12f, 0.08f), TextAnchor.MiddleCenter);
        var lr = p.lettera.rectTransform; lr.anchorMin = Vector2.zero; lr.anchorMax = Vector2.one; lr.offsetMin = lr.offsetMax = Vector2.zero;
        Object.Destroy(p.lettera.GetComponent<Shadow>());
        p.icona = Img(p.tasto.rectTransform, "Icona", UIStile.Mouse(), new Color(0.18f, 0.12f, 0.08f), 0);
        p.icona.rectTransform.sizeDelta = new Vector2(24, 32);
        p.testo = UIStile.Testo(p.rt, "Testo", 32, UIStile.Crema, TextAnchor.MiddleLeft);
        var tr = p.testo.rectTransform;
        tr.anchorMin = tr.anchorMax = new Vector2(0f, 0.5f); tr.pivot = new Vector2(0f, 0.5f);
        tr.anchoredPosition = new Vector2(60, 2);
        tr.sizeDelta = new Vector2(400, 50);
        return p;
    }

    // ------------------------------------------------------------------ API
    public void Pulisci() { attuali.Clear(); }
    public void Aggiungi(Tasto t, string testo) { if (attuali.Count < MaxPezzi) attuali.Add(new Segmento { tasto = t, testo = testo }); }
    public void Mescola(bool attivo, float velocita) { mescola = attivo; velMescola = velocita; }

    void LateUpdate()
    {
        // ---- barra comandi
        string f = "";
        foreach (var s in attuali) f += (int)s.tasto + s.testo + "|";
        if (f != firma)
        {
            firma = f;
            if (attuali.Count > 0) { Impagina(); pop = 0f; }
        }
        bool mostra = attuali.Count > 0 && !mescola;
        alpha = Mathf.MoveTowards(alpha, mostra ? 1f : 0f, Time.deltaTime * 8f);
        pop = Mathf.MoveTowards(pop, 1f, Time.deltaTime * 6f);
        gruppoBarra.alpha = alpha;
        barra.localScale = Vector3.one * Mathf.LerpUnclamped(0.88f, 1f, UIStile.EaseOutBack(pop));

        // ---- anello mescolata
        alphaMescola = Mathf.MoveTowards(alphaMescola, mescola ? 1f : 0f, Time.deltaTime * 8f);
        gruppoMescola.alpha = alphaMescola;
        if (alphaMescola > 0f)
        {
            float v = Mathf.Clamp01(velMescola);
            anelloPieno.fillAmount = Mathf.Lerp(anelloPieno.fillAmount, v, Time.deltaTime * 10f);
            anelloPieno.color = v < 0.35f ? Color.Lerp(UIStile.Rosso, UIStile.Giallo, v / 0.35f)
                                          : Color.Lerp(UIStile.Giallo, UIStile.Verde, (v - 0.35f) / 0.65f);
            orbita += Time.deltaTime * Mathf.Lerp(90f, 720f, v);
            float a = orbita * Mathf.Deg2Rad;
            pallinoOrbita.anchoredPosition = new Vector2(Mathf.Sin(a), Mathf.Cos(a)) * 54f;
            testoMescola.text = v < 0.3f ? "GIRA IL MOUSE IN CERCHIO!" : v < 0.75f ? "PIU' VELOCE!" : "PERFETTO!";
            anelloRt.localScale = Vector3.one * (1f + Mathf.Sin(Time.time * 12f) * 0.03f * v);
        }
    }

    void Impagina()
    {
        float x = 22f;
        for (int i = 0; i < pezzi.Count; i++)
        {
            var p = pezzi[i];
            bool on = i < attuali.Count;
            p.rt.gameObject.SetActive(on);
            if (!on) continue;
            var s = attuali[i];
            bool mouse = s.tasto == Tasto.MouseSx || s.tasto == Tasto.MouseDx;
            p.lettera.gameObject.SetActive(!mouse);
            p.icona.gameObject.SetActive(mouse);
            p.lettera.text = s.tasto == Tasto.E ? "E" : "Q";
            p.icona.rectTransform.localScale = new Vector3(s.tasto == Tasto.MouseDx ? -1f : 1f, 1f, 1f);
            p.testo.text = s.testo;
            p.testo.fontSize = i == 0 ? 32 : 26;
            p.testo.color = i == 0 ? UIStile.Crema : UIStile.CremaScura;
            float w = 60f + p.testo.preferredWidth;
            p.rt.anchoredPosition = new Vector2(x, 0);
            p.rt.sizeDelta = new Vector2(w, 50);
            x += w + 30f;
        }
        float larghezza = x - 30f + 22f;
        pillola.sizeDelta = new Vector2(larghezza, 72);
        ombraBarra.sizeDelta = new Vector2(larghezza, 72);
        foreach (var p in pezzi) p.rt.anchoredPosition = new Vector2(p.rt.anchoredPosition.x, 0);
    }
}
