using Unity.Netcode;
using UnityEngine;
using UnityEngine.InputSystem;
using UnityEngine.Rendering;

[RequireComponent(typeof(CharacterController))]
public class FirstPersonController : NetworkBehaviour
{
    [Header("Movimento")]
    public float walkSpeed = 4.5f;
    public float sprintSpeed = 7f;
    public float jumpHeight = 1.2f;
    public float gravity = -20f;

    [Header("Visuale")]
    public Transform cameraPivot;
    public float mouseSensitivity = 0.1f;
    public float maxLookAngle = 85f;

    CharacterController controller;
    float verticalVelocity;
    float pitch;

    // scivolata sul cibo per terra
    Vector3 spintaScivolata;
    float tScivolata = -10f;
    const float DurataScivolata = 1.1f;
    public bool VaVeloce => controller != null && controller.isGrounded
                            && new Vector2(controller.velocity.x, controller.velocity.z).magnitude > 2.6f
                            && Time.time - tScivolata > DurataScivolata;

    public void Scivola(Vector3 direzione)
    {
        direzione.y = 0f;
        spintaScivolata = direzione.normalized * 7f;
        tScivolata = Time.time;
        verticalVelocity = 3.2f;
    }

    void Awake()
    {
        controller = GetComponent<CharacterController>();
    }

    public override void OnNetworkSpawn()
    {
        if (!IsOwner)
        {
            // Non � il mio giocatore: spengo la sua camera, il suo audio e i suoi controlli
            cameraPivot.GetComponent<Camera>().enabled = false;
            var listener = cameraPivot.GetComponent<AudioListener>();
            if (listener != null) listener.enabled = false;
            enabled = false;
            return;
        }

        // � il mio giocatore: lo metto in un punto a caso vicino al centro
        // spengo l'audio della telecamera del menu: deve esserci un solo AudioListener (il mio)
        var mio = cameraPivot.GetComponent<AudioListener>();
        foreach (var al in FindObjectsByType<AudioListener>(FindObjectsSortMode.None))
            if (al != mio) al.enabled = false;

        controller.enabled = false;
        transform.position = new Vector3(Random.Range(-3f, 3f), 1f, Random.Range(-3f, 3f));
        controller.enabled = true;

        // Il mio corpo non lo vedo dalla mia camera (ma faccio ancora ombra);
        // gli altri giocatori invece lo vedono normalmente.
        foreach (var r in GetComponentsInChildren<Renderer>())
            r.shadowCastingMode = ShadowCastingMode.ShadowsOnly;

        LockCursor(true);
    }

    void Update()
    {
        if (!IsOwner) return;
        Look();
        Move();
        HandleCursor();
    }

    void Look()
    {
        // mentre giri il mestolo il mouse mescola: la visuale resta ferma
        if (!ManiGiocatore.BloccaVisuale && Mouse.current != null && Cursor.lockState == CursorLockMode.Locked)
        {
            Vector2 delta = Mouse.current.delta.ReadValue() * mouseSensitivity;
            transform.Rotate(Vector3.up * delta.x);
            pitch = Mathf.Clamp(pitch - delta.y, -maxLookAngle, maxLookAngle);
        }
        // scivolata: la testa va all'indietro e di lato
        float k = (Time.time - tScivolata) / DurataScivolata;
        float caduta = k >= 0f && k < 1f ? Mathf.Sin(k * Mathf.PI) : 0f;
        cameraPivot.localRotation = Quaternion.Euler(pitch - 38f * caduta, 0f, 24f * caduta);
    }

    void Move()
    {
        var kb = Keyboard.current;
        if (kb == null) return;

        Vector2 input = Vector2.zero;
        bool scivolando = Time.time - tScivolata < DurataScivolata;
        if (kb.wKey.isPressed) input.y += 1;
        if (kb.sKey.isPressed) input.y -= 1;
        if (kb.dKey.isPressed) input.x += 1;
        if (kb.aKey.isPressed) input.x -= 1;
        input = Vector2.ClampMagnitude(input, 1f);
        if (scivolando) input = Vector2.zero;

        float speed = kb.leftShiftKey.isPressed ? sprintSpeed : walkSpeed;
        Vector3 move = (transform.right * input.x + transform.forward * input.y) * speed;

        if (controller.isGrounded)
        {
            if (verticalVelocity < 0) verticalVelocity = -2f;
            if (kb.spaceKey.wasPressedThisFrame && !scivolando)
                verticalVelocity = Mathf.Sqrt(jumpHeight * -2f * gravity);
        }
        verticalVelocity += gravity * Time.deltaTime;
        move += spintaScivolata;
        spintaScivolata = Vector3.MoveTowards(spintaScivolata, Vector3.zero, Time.deltaTime * 8f);
        move.y = verticalVelocity;

        controller.Move(move * Time.deltaTime);
    }

    void HandleCursor()
    {
        if (Keyboard.current != null && Keyboard.current.escapeKey.wasPressedThisFrame)
            LockCursor(false);

        if (Mouse.current != null && Mouse.current.leftButton.wasPressedThisFrame
            && Cursor.lockState != CursorLockMode.Locked)
            LockCursor(true);
    }

    void LockCursor(bool locked)
    {
        Cursor.lockState = locked ? CursorLockMode.Locked : CursorLockMode.None;
        Cursor.visible = !locked;
    }
}