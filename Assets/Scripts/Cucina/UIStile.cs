using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;

// Stile grafico condiviso dalle UI della cucina: font, colori e sprite
// (angoli arrotondati, cerchi, anelli, icona del mouse) generati da codice:
// niente immagini da importare, restano nitidi a ogni risoluzione.
public static class UIStile
{
    // palette "sagra": legno scuro, crema, oro, accenti caldi
    public static readonly Color Fondo = new Color(0.11f, 0.075f, 0.05f, 0.94f);
    public static readonly Color Bordo = new Color(0.86f, 0.64f, 0.3f, 1f);
    public static readonly Color Crema = new Color(1f, 0.93f, 0.78f, 1f);
    public static readonly Color CremaScura = new Color(0.8f, 0.72f, 0.58f, 1f);
    public static readonly Color Ombra = new Color(0f, 0f, 0f, 0.45f);
    public static readonly Color Verde = new Color(0.45f, 0.85f, 0.35f, 1f);
    public static readonly Color Giallo = new Color(1f, 0.78f, 0.22f, 1f);
    public static readonly Color Arancio = new Color(1f, 0.55f, 0.15f, 1f);
    public static readonly Color Rosso = new Color(0.95f, 0.25f, 0.2f, 1f);
    public static readonly Color Grigio = new Color(0.55f, 0.5f, 0.45f, 1f);

    static Font font;
    public static Font Font
    {
        get
        {
            if (font == null) font = Resources.Load<Font>("Fonts/LilitaOne-Regular");
            if (font == null) font = Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf");
            return font;
        }
    }

    static readonly Dictionary<int, Sprite> arrotondati = new Dictionary<int, Sprite>();
    static Sprite cerchio, anello, mouse;

    // rettangolo con angoli arrotondati (9-slice): raggio in unita' UI
    public static Sprite Arrotondato(int raggio)
    {
        if (arrotondati.TryGetValue(raggio, out var sp)) return sp;
        int s = raggio * 2 + 4;
        var tex = NuovaTex(s, s);
        float half = s / 2f;
        var px = new Color32[s * s];
        for (int y = 0; y < s; y++)
            for (int x = 0; x < s; x++)
            {
                float qx = Mathf.Abs(x + 0.5f - half) - (half - raggio);
                float qy = Mathf.Abs(y + 0.5f - half) - (half - raggio);
                float d = new Vector2(Mathf.Max(qx, 0), Mathf.Max(qy, 0)).magnitude + Mathf.Min(Mathf.Max(qx, qy), 0) - raggio;
                px[y * s + x] = new Color32(255, 255, 255, (byte)(Mathf.Clamp01(0.5f - d) * 255));
            }
        tex.SetPixels32(px);
        tex.Apply();
        float b = raggio + 1;
        sp = Sprite.Create(tex, new Rect(0, 0, s, s), new Vector2(0.5f, 0.5f), 100f, 0, SpriteMeshType.FullRect, new Vector4(b, b, b, b));
        arrotondati[raggio] = sp;
        return sp;
    }

    public static Sprite Cerchio()
    {
        if (cerchio == null) cerchio = Arrotondato(32);
        return cerchio;
    }

    // anello (per l'indicatore radiale della mescolata)
    public static Sprite Anello()
    {
        if (anello != null) return anello;
        const int s = 128;
        var tex = NuovaTex(s, s);
        var px = new Color32[s * s];
        for (int y = 0; y < s; y++)
            for (int x = 0; x < s; x++)
            {
                float r = new Vector2(x + 0.5f - s / 2f, y + 0.5f - s / 2f).magnitude;
                float d = Mathf.Abs(r - 54f) - 7f;
                px[y * s + x] = new Color32(255, 255, 255, (byte)(Mathf.Clamp01(0.5f - d) * 255));
            }
        tex.SetPixels32(px);
        tex.Apply();
        anello = Sprite.Create(tex, new Rect(0, 0, s, s), new Vector2(0.5f, 0.5f), 100f);
        return anello;
    }

    // icona mouse con il tasto sinistro evidenziato
    public static Sprite Mouse()
    {
        if (mouse != null) return mouse;
        const int w = 48, h = 64;
        var tex = NuovaTex(w, h);
        var px = new Color32[w * h];
        const float r = 22f;
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                float qx = Mathf.Abs(x + 0.5f - w / 2f) - (w / 2f - r - 2);
                float qy = Mathf.Abs(y + 0.5f - h / 2f) - (h / 2f - r - 2);
                float d = new Vector2(Mathf.Max(qx, 0), Mathf.Max(qy, 0)).magnitude + Mathf.Min(Mathf.Max(qx, qy), 0) - r;
                float esterno = Mathf.Clamp01(0.5f - d);
                float interno = Mathf.Clamp01(0.5f - (d + 4f));
                float bordo = esterno - interno;
                bool sopra = y > h * 0.55f;
                bool sinistro = sopra && x < w / 2f - 2;
                bool linea = sopra && Mathf.Abs(x + 0.5f - w / 2f) < 2f;
                bool separatore = Mathf.Abs(y + 0.5f - h * 0.55f) < 2f;
                float a = bordo;
                if (interno > 0f && (sinistro || linea || separatore)) a = Mathf.Max(a, interno);
                px[y * w + x] = new Color32(255, 255, 255, (byte)(a * 255));
            }
        tex.SetPixels32(px);
        tex.Apply();
        mouse = Sprite.Create(tex, new Rect(0, 0, w, h), new Vector2(0.5f, 0.5f), 100f);
        return mouse;
    }

    static Texture2D NuovaTex(int w, int h)
    {
        var t = new Texture2D(w, h, TextureFormat.RGBA32, false);
        t.wrapMode = TextureWrapMode.Clamp;
        t.filterMode = FilterMode.Bilinear;
        t.hideFlags = HideFlags.DontSave;
        return t;
    }

    // ------------------------------------------------------------ costruttori UI
    public static RectTransform Nodo(Transform parent, string nome)
    {
        var go = new GameObject(nome, typeof(RectTransform));
        go.transform.SetParent(parent, false);
        return (RectTransform)go.transform;
    }

    public static Image Pannello(Transform parent, string nome, Color col, int raggio)
    {
        var rt = Nodo(parent, nome);
        var img = rt.gameObject.AddComponent<Image>();
        img.sprite = Arrotondato(raggio);
        img.type = Image.Type.Sliced;
        img.color = col;
        img.raycastTarget = false;
        return img;
    }

    public static Text Testo(Transform parent, string nome, int size, Color col, TextAnchor allinea)
    {
        var rt = Nodo(parent, nome);
        var t = rt.gameObject.AddComponent<Text>();
        t.font = Font;
        t.fontSize = size;
        t.color = col;
        t.alignment = allinea;
        t.horizontalOverflow = HorizontalWrapMode.Overflow;
        t.verticalOverflow = VerticalWrapMode.Overflow;
        t.raycastTarget = false;
        t.supportRichText = true;
        var sh = rt.gameObject.AddComponent<Shadow>();
        sh.effectColor = new Color(0, 0, 0, 0.6f);
        sh.effectDistance = new Vector2(0, -2);
        return t;
    }

    // ancora in alto a sinistra: comodo per impaginare a mano in pixel
    public static void AltoSinistra(RectTransform rt, float x, float y, float w, float h)
    {
        rt.anchorMin = rt.anchorMax = new Vector2(0f, 1f);
        rt.pivot = new Vector2(0f, 1f);
        rt.anchoredPosition = new Vector2(x, -y);
        rt.sizeDelta = new Vector2(w, h);
    }

    public static float EaseOutBack(float t)
    {
        const float c1 = 1.70158f, c3 = c1 + 1f;
        t = Mathf.Clamp01(t) - 1f;
        return 1f + c3 * t * t * t + c1 * t * t;
    }
}
