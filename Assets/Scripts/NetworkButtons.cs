using System.Threading.Tasks;
using Unity.Netcode;
using Unity.Netcode.Transports.UTP;
using Unity.Services.Authentication;
using Unity.Services.Core;
using Unity.Services.Relay;
using Unity.Services.Relay.Models;
using UnityEngine;

public class NetworkButtons : MonoBehaviour
{
    public int maxPlayers = 4;

    string joinCodeInput = "";
    string hostJoinCode = "";
    string status = "";
    bool busy;

    async Task EnsureSignedIn()
    {
        if (UnityServices.State != ServicesInitializationState.Initialized)
        {
            // Profilo casuale: serve per testare più giocatori sullo stesso PC
            var options = new InitializationOptions();
            options.SetProfile("player" + Random.Range(0, 1000000));
            await UnityServices.InitializeAsync(options);
        }

        if (!AuthenticationService.Instance.IsSignedIn)
            await AuthenticationService.Instance.SignInAnonymouslyAsync();
    }

    async void StartHostWithRelay()
    {
        busy = true;
        status = "Creo la partita...";
        try
        {
            await EnsureSignedIn();

            Allocation allocation = await RelayService.Instance.CreateAllocationAsync(maxPlayers - 1);
            hostJoinCode = await RelayService.Instance.GetJoinCodeAsync(allocation.AllocationId);

            var transport = NetworkManager.Singleton.GetComponent<UnityTransport>();
            transport.SetRelayServerData(
                allocation.RelayServer.IpV4,
                (ushort)allocation.RelayServer.Port,
                allocation.AllocationIdBytes,
                allocation.Key,
                allocation.ConnectionData);

            NetworkManager.Singleton.StartHost();
            status = "";
        }
        catch (System.Exception e)
        {
            status = "Errore: " + e.Message;
            Debug.LogException(e);
        }
        busy = false;
    }

    async void JoinWithRelay(string code)
    {
        busy = true;
        status = "Mi connetto...";
        try
        {
            await EnsureSignedIn();

            JoinAllocation join = await RelayService.Instance.JoinAllocationAsync(code.Trim().ToUpper());

            var transport = NetworkManager.Singleton.GetComponent<UnityTransport>();
            transport.SetRelayServerData(
                join.RelayServer.IpV4,
                (ushort)join.RelayServer.Port,
                join.AllocationIdBytes,
                join.Key,
                join.ConnectionData,
                join.HostConnectionData);

            NetworkManager.Singleton.StartClient();
            status = "";
        }
        catch (System.Exception e)
        {
            status = "Errore: " + e.Message;
            Debug.LogException(e);
        }
        busy = false;
    }

    void OnGUI()
    {
        var nm = NetworkManager.Singleton;
        if (nm == null) return;

        GUILayout.BeginArea(new Rect(10, 10, 280, 240));

        if (!nm.IsClient && !nm.IsServer)
        {
            GUI.enabled = !busy;

            if (GUILayout.Button("CREA PARTITA (HOST)", GUILayout.Height(40)))
                StartHostWithRelay();

            GUILayout.Space(10);
            GUILayout.Label("Codice partita:");
            joinCodeInput = GUILayout.TextField(joinCodeInput, 10);

            if (GUILayout.Button("ENTRA", GUILayout.Height(40)))
                JoinWithRelay(joinCodeInput);

            GUI.enabled = true;
        }
        else if (nm.IsHost)
        {
            GUILayout.Label("Codice da mandare agli amici:");
            GUILayout.TextField(hostJoinCode);
        }
        else
        {
            GUILayout.Label("Connesso!");
        }

        if (!string.IsNullOrEmpty(status))
            GUILayout.Label(status);

        GUILayout.EndArea();
    }
}