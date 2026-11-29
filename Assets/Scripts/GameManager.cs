using Unity.Netcode;
using UnityEngine;

public class GameManager : NetworkBehaviour
{
    public static GameManager Instance;

    public float matchDuration = 180f; // 3 minuti

    public NetworkVariable<int> Score = new NetworkVariable<int>(0);
    public NetworkVariable<float> TimeLeft = new NetworkVariable<float>(0f);
    public NetworkVariable<bool> Playing = new NetworkVariable<bool>(false);

    public bool IsPlaying => Playing.Value;

    void Awake()
    {
        Instance = this;
    }

    public override void OnNetworkSpawn()
    {
        if (IsServer)
        {
            Score.Value = 0;
            TimeLeft.Value = matchDuration;
            Playing.Value = true;
        }
    }

    void Update()
    {
        if (!IsServer || !Playing.Value) return;

        TimeLeft.Value -= Time.deltaTime;
        if (TimeLeft.Value <= 0f)
        {
            TimeLeft.Value = 0f;
            Playing.Value = false;
        }
    }

    public void AddScore(int amount)
    {
        if (IsServer) Score.Value += amount;
    }

    void OnGUI()
    {
        if (!IsSpawned) return;

        var style = new GUIStyle(GUI.skin.label) { fontSize = 28, alignment = TextAnchor.UpperCenter };
        style.normal.textColor = Color.white;

        int seconds = Mathf.CeilToInt(TimeLeft.Value);
        string time = $"{seconds / 60}:{seconds % 60:00}";
        GUI.Label(new Rect(0, 10, Screen.width, 40), $"Punteggio: {Score.Value}     Tempo: {time}", style);

        // Mirino al centro
        var cross = new GUIStyle(style) { alignment = TextAnchor.MiddleCenter, fontSize = 24 };
        GUI.Label(new Rect(Screen.width / 2f - 20, Screen.height / 2f - 20, 40, 40), "+", cross);

        if (!Playing.Value)
        {
            var big = new GUIStyle(style) { fontSize = 48, alignment = TextAnchor.MiddleCenter };
            GUI.Label(new Rect(0, Screen.height / 2f - 60, Screen.width, 80),
                      $"FINE SERATA! Punteggio: {Score.Value}", big);
        }
    }
}