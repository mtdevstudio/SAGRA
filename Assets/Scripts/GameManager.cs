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

    // SERVER: parte quando si preme RIGIOCA (le postazioni si svuotano, il fuoco si spegne...)
    public static event System.Action NuovaSerata;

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

    // RIGIOCA dalla schermata di fine serata (solo chi ha creato la partita)
    [Rpc(SendTo.Server)]
    public void RichiediRiavvioRpc(RpcParams p = default)
    {
        if (p.Receive.SenderClientId != Unity.Netcode.NetworkManager.ServerClientId) return;
        Score.Value = 0;
        TimeLeft.Value = matchDuration;
        Playing.Value = true;
        if (GestoreClienti.Istanza != null) GestoreClienti.Istanza.ServerReset();
        Ingrediente.ServerRipulisciTutto();
        NuovaSerata?.Invoke();
    }

    // punteggio, tempo, mirino e fine serata ora li disegna HUDPartita
}
