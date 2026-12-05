using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;
using UnityEngine.UI;

// HUD della partita, nello stile delle altre UI (legno scuro e oro):
//  - in alto: monete (punteggio) con "+12"/"-5" che volano, e il tempo con l'anello che si svuota
//    (rosso e pulsante negli ultimi 30 secondi)
//  - mirino a pallino al centro
//  - FINE SERATA: punteggio che conta, stelle, clienti serviti/arrabbiati, pulsante RIGIOCA (host)
// Si crea da solo: niente da montare.
public class HUDPartita : MonoBehaviour
{
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Avvia()
    {
        if (FindAnyObjectByType<HUDPartita>() == null && FindAnyObjectByType<GameManager>() != null)
            new GameObject("HUDPartita").AddComponent<HUDPartita>();
    }

    public int stella1 = 20, stella2 = 60, stella3 = 110;

    CanvasGroup gruppoHud, gruppoFine;
    RectTransform pillPunti, pillTempo, fine, pannelloFine;
    Text punti, tempo, titoloFine, puntiFine, statFine, attesaFine;
    Image anelloTempo, fondoTempo;
    RectTransform bottoneRigioca;
    readonly List<(Text t, float t0)> delta = new List<(Text, float)>();
    readonly Image[] stelle = new Image[3];
    int punteggioPrec = int.MinValue;
    float popPunti = 1f, tremaPunti, tFine = -1f;
    bool eraFinita;

    void Start() { Costruisci(); }

    void Costruisci()
    {
        var go = new GameObject("UI_HUD");
        go.transform.SetParent(transform, false);
        var c = go.AddComponent<Canvas>();
        c.renderMode = RenderMode.ScreenSpaceOverlay;
        c.sortingOrder = 30;
        var sc = go.AddComponent<CanvasScaler>();
        sc.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        sc.referenceResolution = new Vector2(1920, 1080);
        sc.matchWidthOrHeight = 0.5f;
        go.AddComponent<GraphicRaycaster>();
        var root = (RectTransform)go.transform;

        // ---------------- HUD
        var hud = UIStile.Nodo(root, "HUD");
        Stira(hud);
        gruppoHud = hud.gameObject.AddComponent<CanvasGroup>();
        gruppoHud.blocksRaycasts = false;

        pillPunti = Pillola(hud, "Punti", new Vector2(-120, -26), 210);
        var moneta = Icona(pillPunti, UIStile.Cerchio(), UIStile.Giallo, 30, 44);
        Icona(moneta.rectTransform, UIStile.Cerchio(), new Color(0.75f, 0.5f, 0.1f), 0, 26);
        Icona(moneta.rectTransform, UIStile.Anello(), new Color(1f, 0.92f, 0.5f), 0, 44);
        punti = UIStile.Testo(pillPunti, "Punti", 40, UIStile.Crema, TextAnchor.MiddleLeft);
        Riempi(punti.rectTransform, 62, 0, 16, 0);

        pillTempo = Pillola(hud, "Tempo", new Vector2(120, -26), 190);
        fondoTempo = pillTempo.GetComponent<Image>();
        Icona(pillTempo, UIStile.Anello(), new Color(0, 0, 0, 0.45f), 30, 44);
        anelloTempo = Icona(pillTempo, UIStile.Anello(), UIStile.Crema, 30, 44);
        anelloTempo.type = Image.Type.Filled; anelloTempo.fillMethod = Image.FillMethod.Radial360;
        anelloTempo.fillOrigin = (int)Image.Origin360.Top; anelloTempo.fillClockwise = false;
        tempo = UIStile.Testo(pillTempo, "Tempo", 40, UIStile.Crema, TextAnchor.MiddleLeft);
        Riempi(tempo.rectTransform, 62, 0, 16, 0);

        // mirino
        var mirinoOmbra = UIStile.Nodo(hud, "MirinoOmbra");
        mirinoOmbra.anchorMin = mirinoOmbra.anchorMax = new Vector2(0.5f, 0.5f);
        mirinoOmbra.sizeDelta = new Vector2(12, 12);
        var mo = mirinoOmbra.gameObject.AddComponent<Image>(); mo.sprite = UIStile.Cerchio(); mo.color = new Color(0, 0, 0, 0.5f); mo.raycastTarget = false;
        var mirino = UIStile.Nodo(hud, "Mirino");
        mirino.anchorMin = mirino.anchorMax = new Vector2(0.5f, 0.5f);
        mirino.sizeDelta = new Vector2(7, 7);
        var mi = mirino.gameObject.AddComponent<Image>(); mi.sprite = UIStile.Cerchio(); mi.color = UIStile.Crema; mi.raycastTarget = false;

        // ---------------- FINE SERATA
        fine = UIStile.Nodo(root, "Fine");
        Stira(fine);
        gruppoFine = fine.gameObject.AddComponent<CanvasGroup>();
        var velo = fine.gameObject.AddComponent<Image>();
        velo.color = new Color(0.04f, 0.02f, 0.01f, 0.72f);
        velo.raycastTarget = true;

        pannelloFine = UIStile.Nodo(fine, "Pannello");
        pannelloFine.anchorMin = pannelloFine.anchorMax = new Vector2(0.5f, 0.5f);
        pannelloFine.sizeDelta = new Vector2(720, 560);
        var ombra = UIStile.Pannello(pannelloFine, "Ombra", UIStile.Ombra, 36); Riempi(ombra.rectTransform, -8, -18, 8, -4);
        var bordo = UIStile.Pannello(pannelloFine, "Bordo", UIStile.Bordo, 36); Riempi(bordo.rectTransform, 0, 0, 0, 0);
        var fondo = UIStile.Pannello(pannelloFine, "Fondo", UIStile.Fondo, 33); Riempi(fondo.rectTransform, 4, 4, 4, 4);

        titoloFine = UIStile.Testo(pannelloFine, "Titolo", 84, UIStile.Crema, TextAnchor.MiddleCenter);
        Alto(titoloFine.rectTransform, 30, 100);
        titoloFine.text = "FINE SERATA!";
        var ol = titoloFine.gameObject.AddComponent<Outline>();
        ol.effectColor = new Color(0.55f, 0.3f, 0.08f); ol.effectDistance = new Vector2(4, -4);

        for (int i = 0; i < 3; i++)
        {
            var s = UIStile.Nodo(pannelloFine, "Stella" + i);
            s.anchorMin = s.anchorMax = new Vector2(0.5f, 1f);
            s.sizeDelta = new Vector2(i == 1 ? 110 : 90, i == 1 ? 110 : 90);
            s.anchoredPosition = new Vector2((i - 1) * 120f, i == 1 ? -200 : -190);
            stelle[i] = s.gameObject.AddComponent<Image>();
            stelle[i].sprite = Stella();
            stelle[i].raycastTarget = false;
        }

        puntiFine = UIStile.Testo(pannelloFine, "Punti", 64, UIStile.Giallo, TextAnchor.MiddleCenter);
        Alto(puntiFine.rectTransform, 262, 80);
        statFine = UIStile.Testo(pannelloFine, "Stat", 28, UIStile.CremaScura, TextAnchor.MiddleCenter);
        Alto(statFine.rectTransform, 340, 80);
        statFine.lineSpacing = 1.2f;

        bottoneRigioca = BottoneSemplice(pannelloFine, "RIGIOCA", () =>
        {
            var gm = GameManager.Instance;
            if (gm != null) gm.RichiediRiavvioRpc();
        });
        bottoneRigioca.anchorMin = bottoneRigioca.anchorMax = new Vector2(0.5f, 0f);
        bottoneRigioca.pivot = new Vector2(0.5f, 0f);
        bottoneRigioca.anchoredPosition = new Vector2(0, 40);
        attesaFine = UIStile.Testo(pannelloFine, "Attesa", 26, UIStile.CremaScura, TextAnchor.MiddleCenter);
        attesaFine.rectTransform.anchorMin = attesaFine.rectTransform.anchorMax = new Vector2(0.5f, 0f);
        attesaFine.rectTransform.anchoredPosition = new Vector2(0, 80);
        attesaFine.rectTransform.sizeDelta = new Vector2(680, 40);
        attesaFine.text = "Aspetta che chi ha creato la partita faccia ripartire la serata";

        gruppoHud.alpha = 0f;
        gruppoFine.alpha = 0f;
        fine.gameObject.SetActive(false);
    }

    // ------------------------------------------------------------------
    void LateUpdate()
    {
        var gm = GameManager.Instance;
        bool attivo = gm != null && gm.IsSpawned && ManiGiocatore.Locale != null;
        gruppoHud.alpha = Mathf.MoveTowards(gruppoHud.alpha, attivo ? 1f : 0f, Time.deltaTime * 3f);
        if (!attivo) { fine.gameObject.SetActive(false); return; }

        // punteggio con "+12" che vola
        int p = gm.Score.Value;
        if (punteggioPrec == int.MinValue) punteggioPrec = p;
        if (p != punteggioPrec)
        {
            int d = p - punteggioPrec;
            punteggioPrec = p;
            popPunti = 0f;
            if (d < 0) tremaPunti = 0.4f;
            NuovoDelta(d);
        }
        punti.text = p.ToString();
        popPunti = Mathf.MoveTowards(popPunti, 1f, Time.deltaTime * 4f);
        tremaPunti = Mathf.Max(0f, tremaPunti - Time.deltaTime);
        pillPunti.localScale = Vector3.one * Mathf.LerpUnclamped(1.25f, 1f, UIStile.EaseOutBack(popPunti));
        pillPunti.anchoredPosition = new Vector2(-120 + Mathf.Sin(Time.time * 60f) * 6f * tremaPunti, -26);
        for (int i = delta.Count - 1; i >= 0; i--)
        {
            var (t, t0) = delta[i];
            float k = (Time.time - t0) / 1.2f;
            if (k >= 1f) { Destroy(t.gameObject); delta.RemoveAt(i); continue; }
            t.rectTransform.anchoredPosition = new Vector2(-120, -100 - k * 60f);
            var col = t.color; col.a = 1f - k * k; t.color = col;
        }

        // tempo
        float tl = Mathf.Max(0f, gm.TimeLeft.Value);
        int sec = Mathf.CeilToInt(tl);
        tempo.text = $"{sec / 60}:{sec % 60:00}";
        anelloTempo.fillAmount = gm.matchDuration > 0f ? tl / gm.matchDuration : 0f;
        bool ultimi = tl <= 30f && gm.IsPlaying;
        anelloTempo.color = ultimi ? UIStile.Rosso : UIStile.Crema;
        tempo.color = ultimi ? new Color(1f, 0.55f, 0.5f) : UIStile.Crema;
        pillTempo.localScale = Vector3.one * (ultimi ? 1f + Mathf.Abs(Mathf.Sin(Time.time * 4f)) * 0.06f : 1f);

        // fine serata
        bool finita = !gm.IsPlaying;
        if (finita && !eraFinita) tFine = Time.time;
        eraFinita = finita;
        fine.gameObject.SetActive(finita || gruppoFine.alpha > 0f);
        gruppoFine.alpha = Mathf.MoveTowards(gruppoFine.alpha, finita ? 1f : 0f, Time.deltaTime * 3f);
        gruppoFine.blocksRaycasts = finita;
        if (finita) AggiornaFine(gm);
    }

    void AggiornaFine(GameManager gm)
    {
        Cursor.lockState = CursorLockMode.None;
        Cursor.visible = true;
        float t = Time.time - tFine;
        pannelloFine.localScale = Vector3.one * Mathf.LerpUnclamped(0.7f, 1f, UIStile.EaseOutBack(Mathf.Clamp01(t * 2.5f)));
        int finale = gm.Score.Value;
        int mostrato = Mathf.RoundToInt(Mathf.Lerp(0, finale, Mathf.Clamp01((t - 0.3f) / 1.5f)));
        puntiFine.text = mostrato + " monete";

        int nStelle = finale >= stella3 ? 3 : finale >= stella2 ? 2 : finale >= stella1 ? 1 : 0;
        for (int i = 0; i < 3; i++)
        {
            bool accesa = i < nStelle;
            float ti = Mathf.Clamp01((t - 1.0f - i * 0.35f) / 0.3f);
            stelle[i].color = accesa && ti > 0f ? UIStile.Giallo : new Color(0, 0, 0, 0.45f);
            float s = accesa ? Mathf.LerpUnclamped(1.6f, 1f, UIStile.EaseOutBack(ti)) : 1f;
            stelle[i].rectTransform.localScale = Vector3.one * (accesa && ti <= 0f ? 1f : s);
        }

        var g = GestoreClienti.Istanza;
        statFine.text = g != null
            ? $"Clienti serviti: <color=#8CE07A>{g.serviti.Value}</color>     Andati via arrabbiati: <color=#FF7A66>{g.arrabbiati.Value}</color>"
            : "";
        bool host = NetworkManager.Singleton != null && NetworkManager.Singleton.IsHost;
        bottoneRigioca.gameObject.SetActive(host);
        attesaFine.gameObject.SetActive(!host);
    }

    void NuovoDelta(int d)
    {
        var t = UIStile.Testo(gruppoHud.transform, "Delta", 36, d >= 0 ? UIStile.Verde : UIStile.Rosso, TextAnchor.MiddleCenter);
        var rt = t.rectTransform;
        rt.anchorMin = rt.anchorMax = new Vector2(0.5f, 1f);
        rt.sizeDelta = new Vector2(200, 50);
        rt.anchoredPosition = new Vector2(-120, -100);
        t.text = (d >= 0 ? "+" : "") + d;
        t.gameObject.AddComponent<Outline>().effectColor = new Color(0.1f, 0.06f, 0.03f);
        delta.Add((t, Time.time));
    }

    // ------------------------------------------------------------------ costruttori
    RectTransform Pillola(RectTransform parent, string nome, Vector2 pos, float w)
    {
        var img = UIStile.Pannello(parent, nome, new Color(UIStile.Fondo.r, UIStile.Fondo.g, UIStile.Fondo.b, 0.9f), 34);
        var o = img.gameObject.AddComponent<Outline>();
        o.effectColor = new Color(UIStile.Bordo.r, UIStile.Bordo.g, UIStile.Bordo.b, 0.7f);
        o.effectDistance = new Vector2(2, -2);
        var rt = img.rectTransform;
        rt.anchorMin = rt.anchorMax = new Vector2(0.5f, 1f);
        rt.pivot = new Vector2(0.5f, 1f);
        rt.anchoredPosition = pos;
        rt.sizeDelta = new Vector2(w, 70);
        return rt;
    }

    static Image Icona(RectTransform parent, Sprite s, Color c, float x, float size)
    {
        var rt = UIStile.Nodo(parent, "Icona");
        rt.anchorMin = rt.anchorMax = new Vector2(0f, 0.5f);
        rt.pivot = new Vector2(0f, 0.5f);
        rt.anchoredPosition = new Vector2(x - size / 2f + 8f, 0);
        rt.sizeDelta = new Vector2(size, size);
        if (x == 0) { rt.anchorMin = rt.anchorMax = new Vector2(0.5f, 0.5f); rt.pivot = new Vector2(0.5f, 0.5f); rt.anchoredPosition = Vector2.zero; }
        var i = rt.gameObject.AddComponent<Image>();
        i.sprite = s; i.color = c; i.raycastTarget = false;
        return i;
    }

    RectTransform BottoneSemplice(RectTransform parent, string testo, System.Action azione)
    {
        var img = UIStile.Pannello(parent, "Bottone_" + testo, UIStile.Bordo, 28);
        img.raycastTarget = true;
        var rt = img.rectTransform;
        rt.sizeDelta = new Vector2(360, 84);
        var t = UIStile.Testo(rt, "Testo", 38, new Color(0.2f, 0.11f, 0.04f), TextAnchor.MiddleCenter);
        Riempi(t.rectTransform, 0, 0, 0, 0);
        t.text = testo;
        var b = img.gameObject.AddComponent<BottoneMenu>();
        b.azione = azione; b.img = img; b.coloreBase = img.color;
        return rt;
    }

    static void Stira(RectTransform rt) { rt.anchorMin = Vector2.zero; rt.anchorMax = Vector2.one; rt.offsetMin = rt.offsetMax = Vector2.zero; }
    static void Riempi(RectTransform rt, float l, float b, float r, float t)
    {
        rt.anchorMin = Vector2.zero; rt.anchorMax = Vector2.one;
        rt.offsetMin = new Vector2(l, b); rt.offsetMax = new Vector2(-r, -t);
    }
    static void Alto(RectTransform rt, float y, float h)
    {
        rt.anchorMin = new Vector2(0f, 1f); rt.anchorMax = new Vector2(1f, 1f); rt.pivot = new Vector2(0.5f, 1f);
        rt.anchoredPosition = new Vector2(0, -y); rt.sizeDelta = new Vector2(-40, h);
    }

    static Sprite stella;
    static Sprite Stella()
    {
        if (stella != null) return stella;
        const int s = 128;
        var tex = new Texture2D(s, s, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
        var punti = new Vector2[10];
        for (int i = 0; i < 10; i++)
        {
            float a = Mathf.PI / 2f + i * Mathf.PI / 5f;
            float r = i % 2 == 0 ? 60f : 26f;
            punti[i] = new Vector2(s / 2f + Mathf.Cos(a) * r, s / 2f + Mathf.Sin(a) * r - 4f);
        }
        var px = new Color32[s * s];
        for (int y = 0; y < s; y++)
            for (int x = 0; x < s; x++)
            {
                int dentro = 0;   // 4x4 campioni per bordi morbidi
                for (int sy = 0; sy < 4; sy++)
                    for (int sx = 0; sx < 4; sx++)
                        if (Dentro(punti, new Vector2(x + (sx + 0.5f) / 4f, y + (sy + 0.5f) / 4f))) dentro++;
                px[y * s + x] = new Color32(255, 255, 255, (byte)(dentro * 255 / 16));
            }
        tex.SetPixels32(px); tex.Apply();
        stella = Sprite.Create(tex, new Rect(0, 0, s, s), new Vector2(0.5f, 0.5f), 100f);
        return stella;
    }

    static bool Dentro(Vector2[] poly, Vector2 p)
    {
        bool c = false;
        for (int i = 0, j = poly.Length - 1; i < poly.Length; j = i++)
            if ((poly[i].y > p.y) != (poly[j].y > p.y) &&
                p.x < (poly[j].x - poly[i].x) * (p.y - poly[i].y) / (poly[j].y - poly[i].y) + poly[i].x) c = !c;
        return c;
    }
}
