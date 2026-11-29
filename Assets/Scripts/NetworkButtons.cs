using Unity.Netcode;
using UnityEngine;

public class NetworkButtons : MonoBehaviour
{
    void OnGUI()
    {
        var nm = NetworkManager.Singleton;
        if (nm == null) return;

        GUILayout.BeginArea(new Rect(10, 10, 200, 120));
        if (!nm.IsClient && !nm.IsServer)
        {
            if (GUILayout.Button("HOST", GUILayout.Height(40))) nm.StartHost();
            if (GUILayout.Button("CLIENT", GUILayout.Height(40))) nm.StartClient();
        }
        else
        {
            GUILayout.Label(nm.IsHost ? "Sei l'host" : "Sei connesso come client");
        }
        GUILayout.EndArea();
    }
}