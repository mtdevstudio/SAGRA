using Unity.Netcode;
using UnityEngine;
#if ENABLE_INPUT_SYSTEM
using UnityEngine.InputSystem;
#endif

// Va sul prefab del Player (al posto di PlayerInteraction).
//  E            = interagisci (prendi, metti, servi, prendi l'acqua al pozzo...)
//  Tasto sinistro tenuto su una postazione = la lavori:
//      calderone / spiedo = muovi il mouse IN CERCHIO (mestolo / manovella)
//      tagliere           = muovi il mouse SU E GIU' (coltello)
//  Se corri sopra il cibo per terra, scivoli (e ti cade quello che hai in mano)
//  Q            = posa l'oggetto davanti a te
//  Tasto destro = tieni premuto per caricare, rilascia per lanciare
public class ManiGiocatore : NetworkBehaviour
{
    public static ManiGiocatore Locale;
    public const ulong NESSUNO = ulong.MaxValue;

    // Il FirstPersonController deve smettere di girare la visuale quando e' true
    // (mentre giri il mestolo il mouse serve per mescolare). Vedi istruzioni.
    public static bool BloccaVisuale;

    [Header("Interazione")]
    public float portata = 2.2f;
    public float forzaLancio = 11f;
    public float caricaMax = 0.8f;
    [Tooltip("Lascia vuoto: viene creato davanti alla camera")]
    public Transform mano;
    public Camera cam;

    [Header("Mescolare")]
    [Tooltip("Gradi al secondo di 'giro col mouse' che valgono mescolata al 100%")]
    public float giriPerVelocitaMax = 600f;
    [Tooltip("Pixel al secondo di mouse su-giu' che valgono taglio al 100%")]
    public float taglioPerVelocitaMax = 1500f;

    public NetworkVariable<ulong> oggettoId = new NetworkVariable<ulong>(NESSUNO);

    PromptInterazione prompt;
    float carica;
    bool caricando;
    // mescolata
    bool mescolando;
    float angoloPrec, accumGiro, inviaTimer, velMescolata;
    Vector3 manoBase;
    bool gestoSuGiu;
    float tScivolata = -10f;
    readonly Collider[] vicini = new Collider[16];
    FirstPersonController fpc;

    public Ingrediente InMano
    {
        get
        {
            if (oggettoId.Value == NESSUNO || NetworkManager == null) return null;
            return NetworkManager.SpawnManager.SpawnedObjects.TryGetValue(oggettoId.Value, out var no)
                ? no.GetComponent<Ingrediente>() : null;
        }
    }

    public override void OnNetworkSpawn()
    {
        if (!IsOwner) return;
        Locale = this;
        if (cam == null) cam = GetComponentInChildren<Camera>(true);
        if (mano == null && cam != null)
        {
            mano = new GameObject("Mano").transform;
            mano.SetParent(cam.transform, false);
            mano.localPosition = new Vector3(0.32f, -0.3f, 0.6f);
        }
        if (mano != null) manoBase = mano.localPosition;
        prompt = PromptInterazione.Crea();
        fpc = GetComponent<FirstPersonController>();
    }

    public override void OnNetworkDespawn()
    {
        if (Locale == this) { Locale = null; BloccaVisuale = false; }
        if (prompt != null) Destroy(prompt.gameObject);
    }

    void Update()
    {
        if (!IsOwner || !IsSpawned || cam == null) return;

        // --- cosa sto guardando?
        IInteragibile mirato = null;
        NetworkObject miratoNo = null;
        if (Physics.Raycast(cam.transform.position, cam.transform.forward, out var hit, portata,
                            Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore))
        {
            mirato = hit.collider.GetComponentInParent<IInteragibile>();
            if (mirato != null) miratoNo = ((Component)mirato).GetComponentInParent<NetworkObject>();
        }

        var tenuto = InMano;
        string testo = mirato != null ? mirato.Testo(this) : null;
        var mesc = mirato as IMescolabile;
        string testoMesc = (mesc != null && tenuto == null) ? mesc.TestoMescola(this) : null;

        // --- lavorare una postazione (tasto sinistro tenuto + mouse in cerchio o su-giu')
        bool vuoleMescolare = testoMesc != null && SinistroTenuto();
        if (!mescolando) gestoSuGiu = mirato is IGestoSuGiu;
        if (vuoleMescolare && miratoNo != null) AggiornaMescolata(miratoNo);
        else if (mescolando) FermaMescolata(miratoNo);

        // --- comandi a schermo
        prompt.Pulisci();
        prompt.Mescola(mescolando, velMescolata);
        if (testo != null) prompt.Aggiungi(PromptInterazione.Tasto.E, testo);
        if (testoMesc != null) prompt.Aggiungi(PromptInterazione.Tasto.MouseSx,
            (mirato is IGestoSuGiu ? "Tieni premuto e muovi su e giu': " : "Tieni premuto e gira: ") + testoMesc);
        if (testo == null && testoMesc == null && tenuto != null)
        {
            prompt.Aggiungi(PromptInterazione.Tasto.Q, "Posa");
            prompt.Aggiungi(PromptInterazione.Tasto.MouseDx, "Tieni: lancia");
        }

        // --- interazione
        if (PremutoE() && testo != null && miratoNo != null)
            InteragisciRpc(miratoNo.NetworkObjectId);

        // --- posa / lancio
        if (tenuto != null && tenuto.IsOwner)
        {
            if (PremutoQ())
                Rilascia(tenuto, cam.transform.forward * 1.5f);

            if (DestroPremuto()) { caricando = true; carica = 0f; }
            if (caricando)
            {
                carica = Mathf.Min(carica + Time.deltaTime, caricaMax);
                mano.localPosition = manoBase + new Vector3(0.05f, 0.05f, -0.15f) * (carica / caricaMax);
                if (DestroRilasciato())
                {
                    caricando = false;
                    mano.localPosition = manoBase;
                    float f = Mathf.Lerp(0.3f, 1f, carica / caricaMax) * forzaLancio;
                    Rilascia(tenuto, cam.transform.forward * f + Vector3.up * 1.2f);
                }
            }
        }
        else if (caricando) { caricando = false; if (mano) mano.localPosition = manoBase; }

        ControllaScivolata();
    }

    // ------------------------------------------------------------------
    // SCIVOLATA: corri sopra il cibo per terra e voli
    // ------------------------------------------------------------------
    void ControllaScivolata()
    {
        if (fpc == null || Time.time - tScivolata < 2f || !fpc.VaVeloce) return;
        var piedi = transform.position + Vector3.down * 0.85f;
        int n = Physics.OverlapSphereNonAlloc(piedi, 0.38f, vicini, Physics.DefaultRaycastLayers, QueryTriggerInteraction.Ignore);
        for (int i = 0; i < n; i++)
        {
            var ing = vicini[i].GetComponentInParent<Ingrediente>();
            if (ing == null || ing.Tenuto || ing.InVolo || ing.utensile) continue;
            tScivolata = Time.time;
            fpc.Scivola(transform.forward);
            var t = InMano;
            if (t != null && t.IsOwner) Rilascia(t, transform.forward * 3.5f + Vector3.up * 3.5f);
            ScivolataRpc();
            return;
        }
    }

    [Rpc(SendTo.Everyone)]
    void ScivolataRpc()
    {
        var corpo = GetComponent<CorpoGiocatore>();
        if (corpo != null) corpo.Scivolato();
    }

    // ------------------------------------------------------------------
    // MESCOLATA: misura quanto stai girando il mouse in cerchio
    // ------------------------------------------------------------------
    void AggiornaMescolata(NetworkObject pentola)
    {
        if (!mescolando) { mescolando = true; BloccaVisuale = true; accumGiro = 0f; angoloPrec = float.NaN; }
        Vector2 d = DeltaMouse();
        if (gestoSuGiu) accumGiro += Mathf.Abs(d.y);          // coltello: conta quanto vai su e giu'
        else if (d.sqrMagnitude > 0.5f)
        {
            float ang = Mathf.Atan2(d.y, d.x) * Mathf.Rad2Deg;
            if (!float.IsNaN(angoloPrec))
            {
                float diff = Mathf.DeltaAngle(angoloPrec, ang);
                if (Mathf.Abs(diff) < 100f) accumGiro += Mathf.Abs(diff);   // avanti-indietro non vale: solo cerchi
            }
            angoloPrec = ang;
        }
        // la mano gira davvero in tondo (o va su e giu' col coltello)
        float t = Time.time * (gestoSuGiu ? 14f : 8f);
        if (mano) mano.localPosition = manoBase + (gestoSuGiu
            ? new Vector3(0f, Mathf.Abs(Mathf.Sin(t)) * 0.08f, 0f)
            : new Vector3(Mathf.Cos(t), 0f, Mathf.Sin(t)) * 0.06f) * Mathf.Clamp01(velMescolata);

        inviaTimer += Time.deltaTime;
        if (inviaTimer >= 0.1f)
        {
            velMescolata = Mathf.Clamp01((accumGiro / inviaTimer) / (gestoSuGiu ? taglioPerVelocitaMax : giriPerVelocitaMax));
            MescolaRpc(pentola.NetworkObjectId, velMescolata);
            accumGiro = 0f;
            inviaTimer = 0f;
        }
    }

    void FermaMescolata(NetworkObject pentola)
    {
        mescolando = false;
        BloccaVisuale = false;
        velMescolata = 0f;
        if (mano) mano.localPosition = manoBase;
    }

    [Rpc(SendTo.Server)]
    void MescolaRpc(ulong pentolaId, float velocita)
    {
        if (NetworkManager.SpawnManager.SpawnedObjects.TryGetValue(pentolaId, out var no))
        {
            var c = no.GetComponent<IMescolabile>();
            if (c != null && Vector3.Distance(no.transform.position, transform.position) < portata + 3f)
                c.ServerMescola(velocita);
        }
    }

    // ------------------------------------------------------------------
    void Rilascia(Ingrediente ing, Vector3 vel)
    {
        ing.RilascioLocale(vel);
        RilasciaRpc();
    }

    [Rpc(SendTo.Server)]
    void InteragisciRpc(ulong bersaglioId)
    {
        if (!NetworkManager.SpawnManager.SpawnedObjects.TryGetValue(bersaglioId, out var no)) return;
        if (Vector3.Distance(no.transform.position, transform.position) > portata + 4f) return;
        var i = no.GetComponent<IInteragibile>();
        if (i == null) i = no.GetComponentInChildren<IInteragibile>();
        i?.Interagisci(this);
    }

    [Rpc(SendTo.Server)]
    void RilasciaRpc()
    {
        var h = InMano;
        if (h != null) h.possessore.Value = NESSUNO;
        oggettoId.Value = NESSUNO;
    }

    // ---------------- API SERVER (usate da casse, pentole, clienti) ----------------
    public void ServerDai(Ingrediente ing)
    {
        if (ing.NetworkObject.OwnerClientId != OwnerClientId) ing.NetworkObject.ChangeOwnership(OwnerClientId);
        ing.possessore.Value = OwnerClientId;
        oggettoId.Value = ing.NetworkObjectId;
    }

    public Ingrediente ServerPrendi()
    {
        var h = InMano;
        oggettoId.Value = NESSUNO;
        if (h != null) h.possessore.Value = NESSUNO;
        return h;
    }

    public void ServerCreaInMano(GameObject prefab)
    {
        if (prefab == null) return;
        var pos = transform.position + Vector3.up * 1.3f + transform.forward * 0.5f;
        var go = Instantiate(prefab, pos, Quaternion.identity);
        go.GetComponent<NetworkObject>().SpawnWithOwnership(OwnerClientId);
        ServerDai(go.GetComponent<Ingrediente>());
    }

    // ---------------- INPUT (funziona sia col vecchio Input Manager che col nuovo Input System) ----------------
#if ENABLE_INPUT_SYSTEM
    static bool PremutoE() => Keyboard.current != null && Keyboard.current.eKey.wasPressedThisFrame;
    static bool PremutoQ() => Keyboard.current != null && Keyboard.current.qKey.wasPressedThisFrame;
    static bool DestroPremuto() => Mouse.current != null && Mouse.current.rightButton.wasPressedThisFrame;
    static bool DestroRilasciato() => Mouse.current != null && Mouse.current.rightButton.wasReleasedThisFrame;
    static bool SinistroTenuto() => Mouse.current != null && Mouse.current.leftButton.isPressed;
    static Vector2 DeltaMouse() => Mouse.current != null ? Mouse.current.delta.ReadValue() : Vector2.zero;
#else
    static bool PremutoE() => Input.GetKeyDown(KeyCode.E);
    static bool PremutoQ() => Input.GetKeyDown(KeyCode.Q);
    static bool DestroPremuto() => Input.GetMouseButtonDown(1);
    static bool DestroRilasciato() => Input.GetMouseButtonUp(1);
    static bool SinistroTenuto() => Input.GetMouseButton(0);
    static Vector2 DeltaMouse() => new Vector2(Input.GetAxisRaw("Mouse X"), Input.GetAxisRaw("Mouse Y")) * 20f;
#endif
}
