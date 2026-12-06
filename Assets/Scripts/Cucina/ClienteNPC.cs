using System.Collections.Generic;
using Unity.Collections;
using Unity.Netcode;
using UnityEngine;
using UnityEngine.UI;

// Un cliente della sagra: arriva a piedi, si mette in fila, mostra cosa vuole in un fumetto
// con l'anello della pazienza, e se ne va contento (servito) o arrabbiato (pazienza finita).
// Si serve guardandolo con il piatto giusto in mano e premendo E.
// Prefab: modello + CapsuleCollider + NetworkObject + NetworkTransform + ClienteNPC (lo crea SAGRA > Monta clienti)
public class ClienteNPC : NetworkBehaviour, IInteragibile
{
    public enum Stato : byte { Arriva, Aspetta, Contento, Arrabbiato, Esce }

    public static readonly List<ClienteNPC> Tutti = new List<ClienteNPC>();

    public float velocita = 2.4f;
    public float altezzaFumetto = 2.35f;

    public NetworkVariable<FixedString32Bytes> ordine = new NetworkVariable<FixedString32Bytes>();
    public NetworkVariable<FixedString64Bytes> nomeOrdine = new NetworkVariable<FixedString64Bytes>();
    public NetworkVariable<float> pazienza = new NetworkVariable<float>(1f);
    public NetworkVariable<byte> stato = new NetworkVariable<byte>();
    public NetworkVariable<bool> vip = new NetworkVariable<bool>();
    public bool Vip => vip.Value;

    // solo server
    [HideInInspector] public Vector3 destinazione;
    GestoreClienti gestore;
    float pazienzaSecondi = 60f;
    Vector3 uscita;

    // grafica
    Transform modello;
    Animator anim;
    float velLiscia;
    Vector3 modelloBase, posPrec;
    float passo, tEmote = -10f;
    Canvas fumetto;
    RectTransform fumettoRt, emoteRt;
    Image anello, pallino;
    Text testoOrdine, testoEmote;
    CanvasGroup gruppoFumetto, gruppoEmote;
    byte statoPrec;

    public Stato S => (Stato)stato.Value;

    // chiamato dal gestore PRIMA dello spawn
    public void Prepara(GestoreClienti g, string idPiatto, string nome, float secondiPazienza, Vector3 puntoUscita, bool eVip = false)
    {
        vipIniziale = eVip;
        gestore = g;
        idIniziale = idPiatto;          // le NetworkVariable si scrivono solo dopo lo spawn
        nomeIniziale = nome;
        pazienzaSecondi = secondiPazienza;
        uscita = puntoUscita;
        destinazione = transform.position;
    }

    string idIniziale, nomeIniziale;
    bool vipIniziale;
    Text corona;

    public override void OnNetworkSpawn()
    {
        if (IsServer && idIniziale != null)
        {
            ordine.Value = new FixedString32Bytes(idIniziale);
            nomeOrdine.Value = new FixedString64Bytes(nomeIniziale);
            pazienza.Value = 1f;
            stato.Value = (byte)Stato.Arriva;
            vip.Value = vipIniziale;
        }
        Tutti.Add(this);
        modello = transform.Find("Modello");
        if (modello != null) modelloBase = modello.localPosition;
        anim = GetComponentInChildren<Animator>();
        if (anim != null && anim.runtimeAnimatorController == null)
            anim.runtimeAnimatorController = Resources.Load<RuntimeAnimatorController>("SAGRA/Personaggio");
        posPrec = transform.position;
        CreaFumetto();
    }

    public override void OnNetworkDespawn() { Tutti.Remove(this); }

    void Update()
    {
        if (!IsSpawned) return;
        if (IsServer) Logica();
        Grafica();
    }

    // ------------------------------------------------------------------ SERVER
    void Logica()
    {
        switch (S)
        {
            case Stato.Arriva:
            case Stato.Aspetta:
                Cammina(destinazione);
                if (S == Stato.Arriva && Vector3.Distance(transform.position, destinazione) < 0.05f)
                    stato.Value = (byte)Stato.Aspetta;
                if (S == Stato.Aspetta)
                {
                    pazienza.Value = Mathf.Max(0f, pazienza.Value - Time.deltaTime / pazienzaSecondi);
                    if (pazienza.Value <= 0f)
                    {
                        stato.Value = (byte)Stato.Arrabbiato;
                        if (gestore != null) gestore.Arrabbiato(this);
                    }
                }
                break;
            default:
                Cammina(uscita);
                if (Vector3.Distance(transform.position, uscita) < 0.1f) NetworkObject.Despawn(true);
                break;
        }
    }

    void Cammina(Vector3 verso)
    {
        var p = transform.position;
        var d = verso - p; d.y = 0f;
        if (d.sqrMagnitude < 0.0004f)
        {
            // fermo: guarda verso il bancone
            if (S == Stato.Aspetta && gestore != null)
                transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(-gestore.direzioneFila), Time.deltaTime * 5f);
            return;
        }
        transform.position = Vector3.MoveTowards(p, new Vector3(verso.x, p.y, verso.z), velocita * Time.deltaTime);
        transform.rotation = Quaternion.Slerp(transform.rotation, Quaternion.LookRotation(d.normalized), Time.deltaTime * 8f);
    }

    public void VaiVia()
    {
        if (S == Stato.Arriva || S == Stato.Aspetta) stato.Value = (byte)Stato.Esce;
    }

    // ------------------------------------------------------------------ SERVIRE
    public bool VuoleQuesto(Ingrediente ing) =>
        (S == Stato.Aspetta || S == Stato.Arriva) && ing != null && ing.piatto && ing.id == ordine.Value.ToString();

    public string Testo(ManiGiocatore m)
    {
        var ing = m.InMano;
        if (VuoleQuesto(ing)) return "Servi " + ing.nome;
        return null;
    }

    public void Interagisci(ManiGiocatore m)
    {
        var ing = m.InMano;
        if (!VuoleQuesto(ing)) return;
        ing.ServerVolaDentro(transform.position + Vector3.up * 1.3f);
        m.ServerPrendi();
        stato.Value = (byte)Stato.Contento;
        if (gestore != null) gestore.Servito(this);
    }

    // ------------------------------------------------------------------ GRAFICA
    void Grafica()
    {
        // camminata: saltella e dondola (il modello non ha uno scheletro)
        var p = transform.position;
        float v = (p - posPrec).magnitude / Mathf.Max(Time.deltaTime, 0.0001f);
        posPrec = p;
        if (anim != null)
        {
            // personaggio con scheletro: animazioni vere
            velLiscia = Mathf.Lerp(velLiscia, v, Time.deltaTime * 10f);
            anim.SetFloat("Velocita", velLiscia);
            if (modello != null)
            {
                float rabbia = S == Stato.Aspetta && pazienza.Value < 0.3f ? Mathf.Sin(Time.time * 30f) * 2f : 0f;
                modello.localRotation = Quaternion.Euler(0f, 0f, rabbia);
            }
        }
        else if (modello != null)
        {
            if (v > 0.2f) passo += Time.deltaTime * 11f;
            else passo = Mathf.MoveTowards(passo, Mathf.Round(passo / Mathf.PI) * Mathf.PI, Time.deltaTime * 6f);
            float salto = Mathf.Abs(Mathf.Sin(passo)) * 0.07f;
            float respiro = S == Stato.Aspetta ? Mathf.Sin(Time.time * 2f) * 0.01f : 0f;
            modello.localPosition = modelloBase + Vector3.up * (salto + respiro);
            float rabbia = S == Stato.Aspetta && pazienza.Value < 0.3f ? Mathf.Sin(Time.time * 30f) * 2.5f : 0f;
            modello.localRotation = Quaternion.Euler(0f, 0f, Mathf.Sin(passo) * 5f + rabbia);
        }

        // fumetto con l'ordine
        bool mostra = S == Stato.Aspetta || S == Stato.Arriva;
        gruppoFumetto.alpha = Mathf.MoveTowards(gruppoFumetto.alpha, mostra ? 1f : 0f, Time.deltaTime * 5f);
        if (gruppoFumetto.alpha > 0f)
        {
            string id = ordine.Value.ToString();
            testoOrdine.text = nomeOrdine.Value.ToString();
            pallino.color = Ingrediente.Colore(id);
            float pz = pazienza.Value;
            anello.fillAmount = pz;
            anello.color = pz > 0.5f ? Color.Lerp(UIStile.Giallo, UIStile.Verde, (pz - 0.5f) * 2f) : Color.Lerp(UIStile.Rosso, UIStile.Giallo, pz * 2f);
            float w = testoOrdine.preferredWidth + 96f;
            fumettoRt.sizeDelta = new Vector2(w, 70f);
            float pulsa = pz < 0.25f && S == Stato.Aspetta ? 1f + Mathf.Sin(Time.time * 12f) * 0.06f : 1f;
            fumettoRt.localScale = Vector3.one * pulsa;
            corona.gameObject.SetActive(Vip);
            if (Vip) corona.rectTransform.anchoredPosition = new Vector2(0f, 62f + Mathf.Sin(Time.time * 3f) * 4f);
        }

        // emote quando se ne va
        if (stato.Value != statoPrec)
        {
            if (anim != null && S == Stato.Contento) anim.SetTrigger("Contento");
            if (anim != null && S == Stato.Arrabbiato) anim.SetTrigger("Arrabbiato");
            if (S == Stato.Contento)
            {
                testoEmote.text = Vip ? (Random.value < 0.5f ? "DEGNO DEL RE!" : "LAUTA MANCIA!") : (Random.value < 0.5f ? "BUONOOO!" : "GRAZIE!");
                testoEmote.color = Vip ? UIStile.Giallo : UIStile.Verde; tEmote = Time.time;
            }
            if (S == Stato.Arrabbiato)
            {
                testoEmote.text = Vip ? (Random.value < 0.5f ? "ALLA GOGNA!" : "TUTTI IN PRIGIONE!") : (Random.value < 0.5f ? "VERGOGNA!" : "MAI PIU'!");
                testoEmote.color = UIStile.Rosso; tEmote = Time.time;
            }
            statoPrec = stato.Value;
        }
        float te = Time.time - tEmote;
        gruppoEmote.alpha = te < 2f ? Mathf.Clamp01((2f - te) * 2f) : 0f;
        emoteRt.anchoredPosition = new Vector2(0f, 40f + te * 60f);
        emoteRt.localScale = Vector3.one * Mathf.LerpUnclamped(0.5f, 1f, UIStile.EaseOutBack(Mathf.Clamp01(te * 4f)));

        // sempre rivolto alla telecamera del giocatore
        var m = ManiGiocatore.Locale;
        if (m != null && m.cam != null)
            fumetto.transform.rotation = Quaternion.LookRotation(fumetto.transform.position - m.cam.transform.position);
    }

    void CreaFumetto()
    {
        var go = new GameObject("Fumetto", typeof(RectTransform));
        go.transform.SetParent(transform, false);
        var ls = transform.lossyScale;
        go.transform.localPosition = Vector3.up * altezzaFumetto / Mathf.Max(0.0001f, ls.y);
        const float s = 0.0062f;
        go.transform.localScale = new Vector3(s / ls.x, s / ls.y, s / ls.z);
        fumetto = go.AddComponent<Canvas>();
        fumetto.renderMode = RenderMode.WorldSpace;
        go.AddComponent<CanvasScaler>().dynamicPixelsPerUnit = 3f;
        ((RectTransform)go.transform).sizeDelta = new Vector2(400, 200);

        var cont = UIStile.Nodo(go.transform, "Ordine");
        cont.anchorMin = cont.anchorMax = new Vector2(0.5f, 0.5f);
        gruppoFumetto = cont.gameObject.AddComponent<CanvasGroup>();
        gruppoFumetto.alpha = 0f;
        var ombra = UIStile.Pannello(cont, "Ombra", UIStile.Ombra, 30);
        Stira(ombra.rectTransform, new Vector2(0, -6));
        var bordo = UIStile.Pannello(cont, "Bordo", UIStile.Bordo, 30);
        Stira(bordo.rectTransform, Vector2.zero);
        var fondo = UIStile.Pannello(bordo.rectTransform, "Fondo", UIStile.Fondo, 27);
        var fr = fondo.rectTransform; fr.anchorMin = Vector2.zero; fr.anchorMax = Vector2.one; fr.offsetMin = new Vector2(3, 3); fr.offsetMax = new Vector2(-3, -3);
        fumettoRt = cont;

        // anello della pazienza con il pallino del piatto al centro
        var fondoAnello = Img(cont, UIStile.Anello(), new Color(0, 0, 0, 0.5f), new Vector2(40, 0), 54);
        anello = Img(cont, UIStile.Anello(), UIStile.Verde, new Vector2(40, 0), 54);
        anello.type = Image.Type.Filled; anello.fillMethod = Image.FillMethod.Radial360; anello.fillOrigin = (int)Image.Origin360.Top;
        pallino = Img(cont, UIStile.Cerchio(), Color.white, new Vector2(40, 0), 28);

        // etichetta VIP sopra il fumetto (solo per il sovrano)
        corona = UIStile.Testo(cont, "VIP", 34, UIStile.Giallo, TextAnchor.MiddleCenter);
        corona.text = "* OSPITE VIP *  paga di piu'!";
        var crt = corona.rectTransform;
        crt.anchorMin = crt.anchorMax = new Vector2(0.5f, 0.5f);
        crt.sizeDelta = new Vector2(500, 50);
        var oc = corona.gameObject.AddComponent<Outline>();
        oc.effectColor = new Color(0.25f, 0.12f, 0.02f, 1f); oc.effectDistance = new Vector2(3, -3);
        corona.gameObject.SetActive(false);

        testoOrdine = UIStile.Testo(cont, "Testo", 30, UIStile.Crema, TextAnchor.MiddleLeft);
        var tr = testoOrdine.rectTransform;
        tr.anchorMin = new Vector2(0, 0); tr.anchorMax = new Vector2(1, 1);
        tr.offsetMin = new Vector2(78, 0); tr.offsetMax = new Vector2(-16, 0);

        // emote
        emoteRt = UIStile.Nodo(go.transform, "Emote");
        emoteRt.anchorMin = emoteRt.anchorMax = new Vector2(0.5f, 0.5f);
        emoteRt.sizeDelta = new Vector2(400, 60);
        gruppoEmote = emoteRt.gameObject.AddComponent<CanvasGroup>();
        gruppoEmote.alpha = 0f;
        testoEmote = UIStile.Testo(emoteRt, "Testo", 44, UIStile.Verde, TextAnchor.MiddleCenter);
        Stira(testoEmote.rectTransform, Vector2.zero);
        var o = testoEmote.gameObject.AddComponent<Outline>();
        o.effectColor = new Color(0.1f, 0.06f, 0.03f, 1f); o.effectDistance = new Vector2(3, -3);
    }

    static void Stira(RectTransform rt, Vector2 offset)
    {
        rt.anchorMin = Vector2.zero; rt.anchorMax = Vector2.one;
        rt.offsetMin = offset; rt.offsetMax = offset;
    }

    static Image Img(RectTransform parent, Sprite sp, Color c, Vector2 posDaSinistra, float size)
    {
        var rt = UIStile.Nodo(parent, "Img");
        rt.anchorMin = rt.anchorMax = new Vector2(0f, 0.5f);
        rt.pivot = new Vector2(0.5f, 0.5f);
        rt.anchoredPosition = posDaSinistra;
        rt.sizeDelta = new Vector2(size, size);
        var i = rt.gameObject.AddComponent<Image>();
        i.sprite = sp; i.color = c; i.raycastTarget = false;
        return i;
    }
}
