using System.Collections.Generic;
using Unity.Netcode;
using UnityEngine;
using UnityEngine.Rendering;

// Dà un corpo animato al giocatore (fornaio, oste, garzone, massaia...): ognuno ha un personaggio
// diverso in base all'ordine di entrata. Gli altri ti vedono camminare, correre e raccogliere;
// tu vedi solo la tua ombra (la telecamera e' dentro la testa).
// Va sul prefab del Player (lo mette SAGRA > Monta personaggi).
public class CorpoGiocatore : NetworkBehaviour
{
    [Tooltip("Modelli dei personaggi giocabili (FBX), uno per giocatore in ordine di entrata")]
    public List<GameObject> personaggi = new List<GameObject>();
    public RuntimeAnimatorController animazioni;
    public float scala = 0.8f;
    [Tooltip("Altezza dei piedi rispetto al centro del Player (CharacterController alto 2 = -1)")]
    public float piediY = -1f;
    public float rotazioneY = 0f;

    Animator anim;
    Vector3 posPrec;
    float velocitaLiscia;
    ManiGiocatore mani;

    public override void OnNetworkSpawn()
    {
        Crea();
    }

    void Crea()
    {
        if (personaggi.Count == 0) { Debug.LogWarning("[SAGRA] CorpoGiocatore: lista personaggi vuota"); return; }
        var pf = personaggi[(int)(OwnerClientId % (ulong)personaggi.Count)];
        if (pf == null) { Debug.LogWarning("[SAGRA] CorpoGiocatore: prefab personaggio nullo"); return; }

        // se e' rimasto il vecchio cuoco statico sul prefab, spegnilo (se no si vedono due personaggi)
        var vecchio = transform.Find("Garzone");
        if (vecchio != null) vecchio.gameObject.SetActive(false);

        var corpo = Instantiate(pf, transform);
        corpo.name = "Corpo";
        corpo.transform.localPosition = new Vector3(0f, piediY, 0f);
        corpo.transform.localRotation = Quaternion.Euler(0f, rotazioneY, 0f);
        corpo.transform.localScale = Vector3.one * scala;
        foreach (var c in corpo.GetComponentsInChildren<Collider>()) Destroy(c);

        anim = corpo.GetComponentInChildren<Animator>();
        if (anim == null) anim = corpo.AddComponent<Animator>();
        if (animazioni == null) animazioni = Resources.Load<RuntimeAnimatorController>("SAGRA/Personaggio");
        anim.runtimeAnimatorController = animazioni;
        anim.applyRootMotion = false;
        anim.cullingMode = AnimatorCullingMode.AlwaysAnimate;

        // la vecchia capsula non serve piu'
        var capsula = GetComponent<MeshRenderer>();
        if (capsula != null) capsula.enabled = false;

        // il proprietario vede solo l'ombra del proprio corpo
        if (IsOwner)
            foreach (var r in corpo.GetComponentsInChildren<Renderer>()) r.shadowCastingMode = ShadowCastingMode.ShadowsOnly;

        mani = GetComponent<ManiGiocatore>();
        if (mani != null) mani.oggettoId.OnValueChanged += QuandoPrende;
        posPrec = transform.position;
    }

    public override void OnNetworkDespawn()
    {
        if (mani != null) mani.oggettoId.OnValueChanged -= QuandoPrende;
    }

    // scivolato sul cibo per terra: gli altri lo vedono cadere
    public void Scivolato()
    {
        if (anim != null) anim.SetTrigger("Arrabbiato");
    }

    void QuandoPrende(ulong prima, ulong dopo)
    {
        if (anim != null && dopo != ManiGiocatore.NESSUNO && prima == ManiGiocatore.NESSUNO) anim.SetTrigger("Prendi");
    }

    void Update()
    {
        if (anim == null) return;
        var p = transform.position;
        var d = p - posPrec; d.y = 0f;
        posPrec = p;
        float v = d.magnitude / Mathf.Max(Time.deltaTime, 0.0001f);
        velocitaLiscia = Mathf.Lerp(velocitaLiscia, v, Time.deltaTime * 10f);
        anim.SetFloat("Velocita", velocitaLiscia);
    }
}
