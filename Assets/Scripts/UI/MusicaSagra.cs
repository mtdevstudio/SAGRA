using UnityEngine;

// MUSICA di sottofondo della sagra (Assets/Resources/Audio/Musica_Sagra.ogg, in loop).
// Si crea da sola all'avvio. Tace durante l'intro, poi entra piano.
// In partita va un po' piu' bassa; negli ultimi 30 secondi accelera (panico!), a fine serata rallenta.
public class MusicaSagra : MonoBehaviour
{
    public static MusicaSagra Istanza;

    public float volumeMenu = 0.4f;
    public float volumePartita = 0.25f;

    AudioSource src;
    float vol;

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    static void Avvia()
    {
        if (Istanza != null) return;
        var clip = Resources.Load<AudioClip>("Audio/Musica_Sagra");
        if (clip == null) return;
        var go = new GameObject("MusicaSagra");
        DontDestroyOnLoad(go);
        Istanza = go.AddComponent<MusicaSagra>();
        Istanza.src = go.AddComponent<AudioSource>();
        Istanza.src.clip = clip;
        Istanza.src.loop = true;
        Istanza.src.spatialBlend = 0f;
        Istanza.src.volume = 0f;
        Istanza.src.Play();
    }

    void Update()
    {
        float bersaglio = volumeMenu;
        float pitch = 1f;
        var gm = GameManager.Instance;
        bool inPartita = gm != null && gm.IsSpawned;
        if (inPartita)
        {
            bersaglio = volumePartita;
            if (gm.IsPlaying && gm.TimeLeft.Value < 30f) pitch = 1.1f;           // ultimi secondi: corre
            if (!gm.IsPlaying) { pitch = 0.92f; bersaglio = volumePartita * 0.7f; } // fine serata
        }
        if (IntroSplash.InCorso) bersaglio = 0f;
        vol = Mathf.MoveTowards(vol, bersaglio, Time.unscaledDeltaTime * 0.35f);
        src.volume = vol;
        src.pitch = Mathf.MoveTowards(src.pitch, pitch, Time.unscaledDeltaTime * 0.2f);
    }
}
