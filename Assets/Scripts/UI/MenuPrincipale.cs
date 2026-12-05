using System;
using System.Threading.Tasks;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using Unity.Services.Authentication;
using Unity.Services.Core;
using Unity.Services.Relay;
using Unity.Services.Relay.Models;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem.UI;
#endif

// MENU INIZIALE di SAGRA
// Si crea da solo all'avvio in ogni scena con un NetworkManager (niente da montare)
// e spegne i vecchi pulsanti di prova (NetworkButtons).
//  - sfondo: una telecamera che gira lenta sopra il borgo
//  - logo SAGRA con i festoni, pulsanti animati
//  - CREA PARTITA (Relay) / ENTRA CON CODICE / ESCI
//  - in partita: riquadro col codice da mandare agli amici + pulsante COPIA
public class MenuPrincipale : MonoBehaviour
{
    public int maxGiocatori = 4;

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Avvia()
    {
        if (FindAnyObjectByType<MenuPrincipale>() != null) return;
        if (FindAnyObjectByType<NetworkManager>() == null) return;
        new GameObject("MenuPrincipale").AddComponent<MenuPrincipale>();
    }

    // stato
    string codicePartita = "";
    bool occupato;
    float tCopiato = -10f;
    float tInizio;

    // UI
    RectTransform radice, colonna, pannelloCodice, festoni, logo, cardCodice;
    CanvasGroup gruppoMenu, gruppoCard;
    Text stato, testoCodiceCard, testoCopia;
    Image spinner;
    InputField campoCodice;
    readonly System.Collections.Generic.List<RectTransform> bandierine = new System.Collections.Generic.List<RectTransform>();
    readonly System.Collections.Generic.List<(RectTransform rt, float ritardo)> entrate = new System.Collections.Generic.List<(RectTransform, float)>();
    float alphaMenu = 1f;
    bool codiceAperto;

    // telecamera di sfondo
    Camera camMenu;
    float angolo;
    public Vector3 centroGiro = new Vector3(0f, 0f, 2f);
    public float raggioGiro = 26f, altezzaGiro = 10f;

    void Start()
    {
        tInizio = Time.time;
        var vecchio = FindAnyObjectByType<NetworkButtons>();
        if (vecchio != null) vecchio.enabled = false;
        if (EventSystem.current == null)
        {
            var es = new GameObject("EventSystem");
            es.AddComponent<EventSystem>();
#if ENABLE_INPUT_SYSTEM
            es.AddComponent<InputSystemUIInputModule>();
#else
            es.AddComponent<StandaloneInputModule>();
#endif
        }
        CreaCamera();
        Costruisci();
    }

    // ------------------------------------------------------------------ TELECAMERA
    void CreaCamera()
    {
        var go = new GameObject("CameraMenu");
        camMenu = go.AddComponent<Camera>();
        go.AddComponent<AudioListener>();
        camMenu.farClipPlane = 1200f;
        camMenu.fieldOfView = 50f;
        camMenu.GetUniversalAdditionalCameraData().renderPostProcessing = true;
        var pent = GameObject.Find("Pentolone");
        if (pent != null) centroGiro = new Vector3(pent.transform.position.x * 0.5f, 0f, pent.transform.position.z * 0.5f);
    }

    void MuoviCamera()
    {
        angolo += Time.deltaTime * 3.5f;
        float a = angolo * Mathf.Deg2Rad;
        float h = altezzaGiro + Mathf.Sin(Time.time * 0.15f) * 1.5f;
        camMenu.transform.position = centroGiro + new Vector3(Mathf.Sin(a) * raggioGiro, h, Mathf.Cos(a) * raggioGiro);
        camMenu.transform.LookAt(centroGiro + Vector3.up * 2f);
    }

    // ------------------------------------------------------------------ COSTRUZIONE UI
    void Costruisci()
    {
        var go = new GameObject("UI_Menu");
        go.transform.SetParent(transform, false);
        var c = go.AddComponent<Canvas>();
        c.renderMode = RenderMode.ScreenSpaceOverlay;
        c.sortingOrder = 100;
        var sc = go.AddComponent<CanvasScaler>();
        sc.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        sc.referenceResolution = new Vector2(1920, 1080);
        sc.matchWidthOrHeight = 0.5f;
        go.AddComponent<GraphicRaycaster>();
        var root = (RectTransform)go.transform;

        // ---- menu
        radice = UIStile.Nodo(root, "Menu");
        Stira(radice);
        gruppoMenu = radice.gameObject.AddComponent<CanvasGroup>();

        // sfumatura scura a sinistra, cosi' il testo si legge sopra il borgo
        var sfum = UIStile.Nodo(radice, "Sfumatura");
        sfum.anchorMin = new Vector2(0, 0); sfum.anchorMax = new Vector2(0, 1); sfum.pivot = new Vector2(0, 0.5f);
        sfum.sizeDelta = new Vector2(1250, 0);
        var si = sfum.gameObject.AddComponent<Image>();
        si.sprite = Sfumatura(); si.color = new Color(0.06f, 0.035f, 0.02f, 1f); si.raycastTarget = false;
        // vignetta in basso
        var basso = UIStile.Nodo(radice, "Basso");
        basso.anchorMin = new Vector2(0, 0); basso.anchorMax = new Vector2(1, 0); basso.pivot = new Vector2(0.5f, 0);
        basso.sizeDelta = new Vector2(0, 220);
        var bi = basso.gameObject.AddComponent<Image>();
        bi.sprite = SfumaturaVerticale(); bi.color = new Color(0.04f, 0.02f, 0.01f, 0.85f); bi.raycastTarget = false;

        CreaFestoni();

        // ---- logo
        logo = UIStile.Nodo(radice, "Logo");
        UIStile.AltoSinistra(logo, 130, 150, 900, 260);
        var ombraLogo = UIStile.Testo(logo, "Ombra", 210, new Color(0, 0, 0, 0.55f), TextAnchor.MiddleLeft);
        Stira(ombraLogo.rectTransform); ombraLogo.rectTransform.anchoredPosition = new Vector2(6, -12);
        var titolo = UIStile.Testo(logo, "SAGRA", 210, UIStile.Crema, TextAnchor.MiddleLeft);
        Stira(titolo.rectTransform);
        titolo.text = ombraLogo.text = "SAGRA";
        var ol = titolo.gameObject.AddComponent<Outline>();
        ol.effectColor = new Color(0.55f, 0.3f, 0.08f, 1f); ol.effectDistance = new Vector2(5, -5);
        var ol2 = titolo.gameObject.AddComponent<Outline>();
        ol2.effectColor = UIStile.Bordo; ol2.effectDistance = new Vector2(2, -2);
        entrate.Add((logo, 0.05f));

        var sotto = UIStile.Testo(radice, "Sottotitolo", 38, UIStile.CremaScura, TextAnchor.MiddleLeft);
        UIStile.AltoSinistra(sotto.rectTransform, 140, 400, 1000, 50);
        sotto.text = "La festa di paese piu' caotica del Medioevo";
        entrate.Add((sotto.rectTransform, 0.15f));

        // ---- pulsanti
        colonna = UIStile.Nodo(radice, "Colonna");
        UIStile.AltoSinistra(colonna, 140, 500, 560, 520);
        var b1 = Bottone(colonna, "CREA PARTITA", 0, true, CreaPartita);
        var b2 = Bottone(colonna, "ENTRA CON CODICE", 104, false, () => ApriCodice(!codiceAperto));
        var b3 = Bottone(colonna, "ESCI", 208, false, Esci, 0.7f);
        entrate.Add((b1, 0.25f)); entrate.Add((b2, 0.33f)); entrate.Add((b3, 0.41f));

        // pannello del codice (si apre sotto ENTRA)
        pannelloCodice = UIStile.Nodo(radice, "PannelloCodice");
        UIStile.AltoSinistra(pannelloCodice, 720, 604, 520, 96);
        var fondoCod = UIStile.Pannello(pannelloCodice, "Fondo", UIStile.Fondo, 24);
        Stira(fondoCod.rectTransform);
        fondoCod.gameObject.AddComponent<Outline>().effectColor = new Color(UIStile.Bordo.r, UIStile.Bordo.g, UIStile.Bordo.b, 0.7f);
        campoCodice = CampoTesto(pannelloCodice);
        var vai = Bottone(pannelloCodice, "VAI", 0, true, () => EntraConCodice(campoCodice.text), 1f, 130, 72);
        vai.anchoredPosition = new Vector2(370, -12);
        pannelloCodice.gameObject.SetActive(false);

        // stato + rotellina
        spinner = UIStile.Nodo(radice, "Rotella").gameObject.AddComponent<Image>();
        spinner.sprite = UIStile.Anello(); spinner.type = Image.Type.Filled; spinner.fillMethod = Image.FillMethod.Radial360;
        spinner.fillAmount = 0.3f; spinner.color = UIStile.Bordo; spinner.raycastTarget = false;
        UIStile.AltoSinistra(spinner.rectTransform, 140, 830, 44, 44);
        spinner.rectTransform.pivot = new Vector2(0.5f, 0.5f);
        spinner.rectTransform.anchoredPosition = new Vector2(162, -852);
        stato = UIStile.Testo(radice, "Stato", 30, UIStile.Crema, TextAnchor.MiddleLeft);
        UIStile.AltoSinistra(stato.rectTransform, 200, 828, 1000, 48);

        var crediti = UIStile.Testo(radice, "Crediti", 22, new Color(1, 1, 1, 0.45f), TextAnchor.LowerLeft);
        crediti.rectTransform.anchorMin = crediti.rectTransform.anchorMax = new Vector2(0, 0);
        crediti.rectTransform.pivot = new Vector2(0, 0);
        crediti.rectTransform.anchoredPosition = new Vector2(140, 36);
        crediti.rectTransform.sizeDelta = new Vector2(900, 30);
        crediti.text = "MTDEVSTUDIO   -   prototipo v0.1";

        // ---- riquadro col codice, in partita
        cardCodice = UIStile.Nodo(root, "CardCodice");
        cardCodice.anchorMin = cardCodice.anchorMax = new Vector2(0, 1);
        cardCodice.pivot = new Vector2(0, 1);
        cardCodice.anchoredPosition = new Vector2(28, -28);
        cardCodice.sizeDelta = new Vector2(330, 96);
        gruppoCard = cardCodice.gameObject.AddComponent<CanvasGroup>();
        var fc = UIStile.Pannello(cardCodice, "Fondo", UIStile.Fondo, 22);
        Stira(fc.rectTransform);
        fc.gameObject.AddComponent<Outline>().effectColor = new Color(UIStile.Bordo.r, UIStile.Bordo.g, UIStile.Bordo.b, 0.6f);
        var et = UIStile.Testo(cardCodice, "Etichetta", 18, UIStile.CremaScura, TextAnchor.UpperLeft);
        UIStile.AltoSinistra(et.rectTransform, 20, 12, 200, 24);
        et.text = "CODICE PER GLI AMICI";
        testoCodiceCard = UIStile.Testo(cardCodice, "Codice", 42, UIStile.Crema, TextAnchor.MiddleLeft);
        UIStile.AltoSinistra(testoCodiceCard.rectTransform, 20, 38, 200, 48);
        var copia = Bottone(cardCodice, "COPIA", 0, true, Copia, 1f, 100, 52);
        copia.anchoredPosition = new Vector2(214, -26);
        testoCopia = copia.GetComponentInChildren<Text>();
        cardCodice.gameObject.SetActive(false);
    }

    // ------------------------------------------------------------------ ELEMENTI
    RectTransform Bottone(RectTransform parent, string testo, float y, bool principale, Action azione,
                          float importanza = 1f, float w = 520f, float h = 86f)
    {
        var img = UIStile.Pannello(parent, "Bottone_" + testo, principale ? UIStile.Bordo : new Color(0.16f, 0.11f, 0.07f, 0.92f), (int)(h * 0.32f));
        img.raycastTarget = true;
        var rt = img.rectTransform;
        UIStile.AltoSinistra(rt, 0, y, w, h);
        if (!principale)
        {
            var o = img.gameObject.AddComponent<Outline>();
            o.effectColor = new Color(UIStile.Bordo.r, UIStile.Bordo.g, UIStile.Bordo.b, 0.75f);
            o.effectDistance = new Vector2(2, -2);
        }
        var t = UIStile.Testo(rt, "Testo", (int)(h * 0.42f), principale ? new Color(0.2f, 0.11f, 0.04f) : UIStile.Crema, TextAnchor.MiddleCenter);
        Stira(t.rectTransform);
        t.text = testo;
        if (principale) { var s = t.GetComponent<Shadow>(); if (s) s.effectColor = new Color(1, 1, 1, 0.25f); }
        var b = img.gameObject.AddComponent<BottoneMenu>();
        b.azione = azione;
        b.img = img;
        b.coloreBase = img.color;
        b.importanza = importanza;
        return rt;
    }

    InputField CampoTesto(RectTransform parent)
    {
        var bg = UIStile.Pannello(parent, "Campo", new Color(0, 0, 0, 0.35f), 18);
        bg.raycastTarget = true;
        UIStile.AltoSinistra(bg.rectTransform, 14, 12, 340, 72);
        var testo = UIStile.Testo(bg.rectTransform, "Testo", 44, UIStile.Crema, TextAnchor.MiddleCenter);
        Stira(testo.rectTransform);
        testo.supportRichText = false;
        var ph = UIStile.Testo(bg.rectTransform, "Placeholder", 36, new Color(1, 1, 1, 0.3f), TextAnchor.MiddleCenter);
        Stira(ph.rectTransform);
        ph.text = "CODICE";
        var f = bg.gameObject.AddComponent<InputField>();
        f.textComponent = testo;
        f.placeholder = ph;
        f.characterLimit = 8;
        f.caretColor = UIStile.Bordo;
        f.customCaretColor = true;
        f.caretWidth = 3;
        f.selectionColor = new Color(UIStile.Bordo.r, UIStile.Bordo.g, UIStile.Bordo.b, 0.4f);
        f.onValidateInput = (s, i, ch) => char.IsLetterOrDigit(ch) ? char.ToUpperInvariant(ch) : '\0';
        f.onEndEdit.AddListener(s =>
        {
#if ENABLE_INPUT_SYSTEM
            var kb = UnityEngine.InputSystem.Keyboard.current;
            if (kb != null && (kb.enterKey.wasPressedThisFrame || kb.numpadEnterKey.wasPressedThisFrame)) EntraConCodice(s);
#else
            if (Input.GetKeyDown(KeyCode.Return)) EntraConCodice(s);
#endif
        });
        return f;
    }

    void CreaFestoni()
    {
        festoni = UIStile.Nodo(radice, "Festoni");
        festoni.anchorMin = new Vector2(0, 1); festoni.anchorMax = new Vector2(1, 1); festoni.pivot = new Vector2(0.5f, 1);
        festoni.sizeDelta = new Vector2(0, 140);
        Color[] col = { UIStile.Rosso, UIStile.Giallo, new Color(0.25f, 0.5f, 0.85f), UIStile.Verde, UIStile.Crema };
        const int n = 24;
        // corda
        for (int i = 0; i < n; i++)
        {
            float t = (i + 0.5f) / n;
            var b = UIStile.Nodo(festoni, "Bandierina");
            b.anchorMin = b.anchorMax = new Vector2(t, 1);
            b.pivot = new Vector2(0.5f, 1);
            float abbassa = Mathf.Sin(t * Mathf.PI) * 46f + 18f;
            b.anchoredPosition = new Vector2(0, -abbassa);
            b.sizeDelta = new Vector2(54, 66);
            var im = b.gameObject.AddComponent<Image>();
            im.sprite = Triangolo(); im.color = col[i % col.Length]; im.raycastTarget = false;
            bandierine.Add(b);
        }
    }

    static void Stira(RectTransform rt)
    {
        rt.anchorMin = Vector2.zero; rt.anchorMax = Vector2.one;
        rt.offsetMin = rt.offsetMax = Vector2.zero;
    }

    // ------------------------------------------------------------------ OGNI FRAME
    void Update()
    {
        var nm = NetworkManager.Singleton;
        bool inPartita = nm != null && (nm.IsClient || nm.IsServer);
        bool giocatorePronto = inPartita && ManiGiocatore.Locale != null;
        bool mostraMenu = !giocatorePronto;

        alphaMenu = Mathf.MoveTowards(alphaMenu, mostraMenu ? 1f : 0f, Time.deltaTime * 2.5f);
        gruppoMenu.alpha = alphaMenu;
        gruppoMenu.blocksRaycasts = gruppoMenu.interactable = mostraMenu && !occupato;
        radice.gameObject.SetActive(alphaMenu > 0.001f);
        if (camMenu != null) camMenu.gameObject.SetActive(mostraMenu);
        if (mostraMenu)
        {
            Cursor.lockState = CursorLockMode.None;
            Cursor.visible = true;
        }
        if (radice.gameObject.activeSelf) AnimaMenu();
        if (camMenu != null && camMenu.gameObject.activeSelf) MuoviCamera();

        // riquadro codice (solo l'host ha il codice da condividere)
        bool card = giocatorePronto && nm.IsHost && !string.IsNullOrEmpty(codicePartita);
        cardCodice.gameObject.SetActive(card);
        if (card)
        {
            testoCodiceCard.text = codicePartita;
            testoCopia.text = Time.time - tCopiato < 1.5f ? "OK!" : "COPIA";
        }

        spinner.gameObject.SetActive(occupato);
        if (occupato) spinner.rectTransform.Rotate(0, 0, -360f * Time.deltaTime);
    }

    void AnimaMenu()
    {
        float t = Time.time - tInizio;
        // entrata a cascata da sinistra
        foreach (var (rt, ritardo) in entrate)
        {
            float k = Mathf.Clamp01((t - ritardo) / 0.5f);
            var cg = rt.GetComponent<CanvasGroup>();
            if (cg == null) cg = rt.gameObject.AddComponent<CanvasGroup>();
            cg.alpha = k;
            float off = (1f - UIStile.EaseOutBack(k)) * -80f;
            rt.anchoredPosition = new Vector2(PosBase(rt) + off, rt.anchoredPosition.y);
        }
        // il logo respira
        logo.localRotation = Quaternion.Euler(0, 0, -2.5f + Mathf.Sin(Time.time * 0.8f) * 0.8f);
        logo.localScale = Vector3.one * (1f + Mathf.Sin(Time.time * 1.3f) * 0.012f);
        // festoni che dondolano al vento
        for (int i = 0; i < bandierine.Count; i++)
            bandierine[i].localRotation = Quaternion.Euler(0, 0, Mathf.Sin(Time.time * 1.6f + i * 0.7f) * 7f);
        // pannello codice
        if (pannelloCodice.gameObject.activeSelf)
        {
            float k = Mathf.Clamp01((Time.time - tCodice) / 0.25f);
            pannelloCodice.localScale = new Vector3(Mathf.LerpUnclamped(0.6f, 1f, UIStile.EaseOutBack(k)), 1f, 1f);
        }
    }

    // posizione x "a riposo" degli elementi animati
    readonly System.Collections.Generic.Dictionary<RectTransform, float> basi = new System.Collections.Generic.Dictionary<RectTransform, float>();
    float PosBase(RectTransform rt)
    {
        if (!basi.TryGetValue(rt, out var x)) { x = rt.anchoredPosition.x; basi[rt] = x; }
        return x;
    }

    float tCodice;
    void ApriCodice(bool apri)
    {
        codiceAperto = apri;
        pannelloCodice.gameObject.SetActive(apri);
        if (apri)
        {
            tCodice = Time.time;
            campoCodice.text = "";
            campoCodice.ActivateInputField();
        }
    }

    void Copia()
    {
        GUIUtility.systemCopyBuffer = codicePartita;
        tCopiato = Time.time;
    }

    void Esci()
    {
#if UNITY_EDITOR
        UnityEditor.EditorApplication.isPlaying = false;
#else
        Application.Quit();
#endif
    }

    // ------------------------------------------------------------------ RETE (Relay)
    async Task Accedi()
    {
        if (UnityServices.State != ServicesInitializationState.Initialized)
        {
            // profilo casuale: serve per provare piu' giocatori sullo stesso PC
            var opzioni = new InitializationOptions();
            opzioni.SetProfile("player" + UnityEngine.Random.Range(0, 1000000));
            await UnityServices.InitializeAsync(opzioni);
        }
        if (!AuthenticationService.Instance.IsSignedIn)
            await AuthenticationService.Instance.SignInAnonymouslyAsync();
    }

    async void CreaPartita()
    {
        if (occupato) return;
        occupato = true;
        stato.text = "Apro le cucine...";
        try
        {
            await Accedi();
            Allocation alloc = await RelayService.Instance.CreateAllocationAsync(maxGiocatori - 1);
            codicePartita = await RelayService.Instance.GetJoinCodeAsync(alloc.AllocationId);
            var tr = NetworkManager.Singleton.GetComponent<UnityTransport>();
            tr.SetRelayServerData(alloc.RelayServer.IpV4, (ushort)alloc.RelayServer.Port,
                                  alloc.AllocationIdBytes, alloc.Key, alloc.ConnectionData);
            NetworkManager.Singleton.StartHost();
            stato.text = "";
        }
        catch (Exception e)
        {
            stato.text = "<color=#ff8866>Non riesco a creare la partita. Controlla la connessione.</color>";
            Debug.LogException(e);
        }
        occupato = false;
    }

    async void EntraConCodice(string codice)
    {
        if (occupato) return;
        codice = (codice ?? "").Trim().ToUpperInvariant();
        if (codice.Length < 4) { stato.text = "<color=#ffcc66>Scrivi il codice che ti ha mandato l'amico</color>"; return; }
        occupato = true;
        stato.text = "Cerco la sagra " + codice + "...";
        try
        {
            await Accedi();
            JoinAllocation join = await RelayService.Instance.JoinAllocationAsync(codice);
            var tr = NetworkManager.Singleton.GetComponent<UnityTransport>();
            tr.SetRelayServerData(join.RelayServer.IpV4, (ushort)join.RelayServer.Port,
                                  join.AllocationIdBytes, join.Key, join.ConnectionData, join.HostConnectionData);
            NetworkManager.Singleton.StartClient();
            stato.text = "";
        }
        catch (Exception e)
        {
            stato.text = "<color=#ff8866>Codice sbagliato o partita chiusa.</color>";
            Debug.LogException(e);
        }
        occupato = false;
    }

    // ------------------------------------------------------------------ SPRITE
    static Sprite triangolo, sfumatura, sfumaturaV;

    static Sprite Triangolo()
    {
        if (triangolo != null) return triangolo;
        const int w = 64, h = 80;
        var tex = new Texture2D(w, h, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
        var px = new Color32[w * h];
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                // punta in basso: larghezza che cresce verso l'alto
                float half = (y + 0.5f) / h * (w / 2f);
                float d = Mathf.Abs(x + 0.5f - w / 2f) - half;
                float a = Mathf.Clamp01(0.5f - d);
                // un filo di ombra sul bordo alto (la corda)
                float ombra = y > h - 6 ? 0.75f : 1f;
                byte v = (byte)(255 * ombra);
                px[y * w + x] = new Color32(v, v, v, (byte)(a * 255));
            }
        tex.SetPixels32(px); tex.Apply();
        triangolo = Sprite.Create(tex, new Rect(0, 0, w, h), new Vector2(0.5f, 1f), 100f);
        return triangolo;
    }

    static Sprite Sfumatura()
    {
        if (sfumatura != null) return sfumatura;
        const int w = 256;
        var tex = new Texture2D(w, 1, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
        for (int x = 0; x < w; x++)
        {
            float t = x / (w - 1f);
            float a = Mathf.Lerp(0.92f, 0f, Mathf.SmoothStep(0f, 1f, t));
            tex.SetPixel(x, 0, new Color(1, 1, 1, a));
        }
        tex.Apply();
        sfumatura = Sprite.Create(tex, new Rect(0, 0, w, 1), new Vector2(0.5f, 0.5f), 100f);
        return sfumatura;
    }

    static Sprite SfumaturaVerticale()
    {
        if (sfumaturaV != null) return sfumaturaV;
        const int h = 128;
        var tex = new Texture2D(1, h, TextureFormat.RGBA32, false) { wrapMode = TextureWrapMode.Clamp };
        for (int y = 0; y < h; y++) tex.SetPixel(0, y, new Color(1, 1, 1, Mathf.Lerp(1f, 0f, y / (h - 1f))));
        tex.Apply();
        sfumaturaV = Sprite.Create(tex, new Rect(0, 0, 1, h), new Vector2(0.5f, 0.5f), 100f);
        return sfumaturaV;
    }
}

// Pulsante del menu: si ingrandisce e si illumina al passaggio del mouse, "schiaccia" al click
public class BottoneMenu : MonoBehaviour, IPointerEnterHandler, IPointerExitHandler, IPointerDownHandler, IPointerUpHandler, IPointerClickHandler
{
    public Action azione;
    public Image img;
    public Color coloreBase;
    public float importanza = 1f;
    bool sopra, premuto;
    float s = 1f;

    public void OnPointerEnter(PointerEventData e) => sopra = true;
    public void OnPointerExit(PointerEventData e) { sopra = false; premuto = false; }
    public void OnPointerDown(PointerEventData e) => premuto = true;
    public void OnPointerUp(PointerEventData e) => premuto = false;
    public void OnPointerClick(PointerEventData e) => azione?.Invoke();

    void Update()
    {
        float target = premuto ? 0.96f : sopra ? 1.04f : 1f;
        s = Mathf.Lerp(s, target, Time.unscaledDeltaTime * 14f);
        transform.localScale = Vector3.one * s;
        var c = sopra ? Color.Lerp(coloreBase, Color.white, 0.18f) : coloreBase;
        c.a = coloreBase.a * Mathf.Lerp(0.85f, 1f, importanza);
        img.color = c;
    }
}
