using Unity.Netcode;
using UnityEngine;

[RequireComponent(typeof(BoxCollider))]
public class Fryer : MonoBehaviour
{
    BoxCollider zone;

    void Awake()
    {
        zone = GetComponent<BoxCollider>();
        zone.isTrigger = true;
    }

    void Update()
    {
        var nm = NetworkManager.Singleton;
        if (nm == null || !nm.IsServer) return;
        if (GameManager.Instance == null || !GameManager.Instance.IsPlaying) return;

        Bounds b = zone.bounds;
        foreach (Collider hit in Physics.OverlapBox(b.center, b.extents))
        {
            var item = hit.GetComponentInParent<CookableItem>();
            if (item != null && item.IsSpawned)
                item.ServerCook(Time.deltaTime);
        }
    }
}