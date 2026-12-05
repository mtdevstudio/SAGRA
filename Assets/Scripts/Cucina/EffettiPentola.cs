using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

// Bolle e fumo low-poly fatti con piccole sfere: niente particle system da configurare,
// e stanno bene con lo stile del gioco. Solo grafica, gira su ogni client.
public class EffettiPentola : MonoBehaviour
{
    class P { public Transform t; public Renderer r; public float vita, durata, dim; public Vector3 start, vel; }

    readonly List<P> bolle = new List<P>();
    readonly List<P> fumi = new List<P>();
    float accB, accF;

    public static EffettiPentola Crea(string nome)
    {
        return new GameObject("FX_" + nome).AddComponent<EffettiPentola>();
    }

    P Nuova(List<P> pool)
    {
        foreach (var p in pool) if (!p.t.gameObject.activeSelf) return p;
        var s = GameObject.CreatePrimitive(PrimitiveType.Sphere);
        Destroy(s.GetComponent<Collider>());
        s.transform.SetParent(transform, false);
        var r = s.GetComponent<Renderer>();
        r.shadowCastingMode = ShadowCastingMode.Off;
        var n = new P { t = s.transform, r = r };
        pool.Add(n);
        return n;
    }

    // intensita' 0..1 (anche oltre per esagerare)
    public void Aggiorna(Vector3 centro, float raggio, float bolleInt, Color coloreBolle,
                         float fumoInt, Color coloreFumo, float scala = 1f)
    {
        float dt = Time.deltaTime;
        accB += dt * bolleInt * 16f;
        while (accB >= 1f)
        {
            accB -= 1f;
            var p = Nuova(bolle);
            var d = Random.insideUnitCircle * raggio * 0.85f;
            p.start = centro + new Vector3(d.x, 0f, d.y);
            p.vita = 0f; p.durata = Random.Range(0.35f, 0.75f);
            p.dim = Random.Range(0.035f, 0.08f) * scala;
            p.r.material.color = Color.Lerp(coloreBolle, Color.white, 0.25f);
            p.t.gameObject.SetActive(true);
        }
        accF += dt * fumoInt * 6f;
        while (accF >= 1f)
        {
            accF -= 1f;
            var p = Nuova(fumi);
            var d = Random.insideUnitCircle * raggio * 0.5f;
            p.start = centro + new Vector3(d.x, 0.05f, d.y);
            p.vita = 0f; p.durata = Random.Range(1.2f, 2.2f);
            p.dim = Random.Range(0.12f, 0.24f) * scala;
            p.vel = new Vector3(Random.Range(-0.12f, 0.12f), Random.Range(0.45f, 0.8f), Random.Range(-0.12f, 0.12f));
            p.r.material.color = coloreFumo;
            p.t.gameObject.SetActive(true);
        }
        foreach (var p in bolle)
        {
            if (!p.t.gameObject.activeSelf) continue;
            p.vita += dt;
            float k = p.vita / p.durata;
            if (k >= 1f) { p.t.gameObject.SetActive(false); continue; }
            p.t.position = p.start + Vector3.up * (k * 0.05f);
            p.t.localScale = Vector3.one * (p.dim * Mathf.Sin(k * Mathf.PI));
        }
        foreach (var p in fumi)
        {
            if (!p.t.gameObject.activeSelf) continue;
            p.vita += dt;
            float k = p.vita / p.durata;
            if (k >= 1f) { p.t.gameObject.SetActive(false); continue; }
            p.t.position = p.start + p.vel * p.vita;
            p.t.localScale = Vector3.one * (p.dim * (0.4f + k) * (1f - k * k));
        }
    }
}
