# passkeys: a credential you cannot re-enter

the owner's question, which is the right one: *"we did do hardware keys but what about passkeys,
because for windows and stuff they allow windows hello as a passkey too."* that splits one word
into three, and only one of the three can be ours to run.

| kind | where the private key lives | who holds it | our answer |
|---|---|---|---|
| **portable** | on a hardware key | the person holding the key | the `eclectics:hardware-key` entry: usb passthrough, one key at a time, the touch is a human act, attestation is the vendor's |
| **platform** | in a tpm or secure enclave inside the machine | the machine | buildable on windows, refused on macos and linux, and only honest if the binding state is snapshotted |
| **synced** | in a cloud account, end-to-end replicated | apple, google or microsoft, on the customer's behalf | **refused**: enrolling one means holding or driving their account, which is the borrowed-identity rule wearing a passkey |

## platform: the case the owner raised

a windows guest with a **virtual tpm (swtpm)** can enrol **windows hello with a pin**, and edge or
chrome will then offer that credential as a platform authenticator. that is a real passkey inside a
guest, and it is the only platform story that survives contact with a vm.

what it costs, stated rather than implied:

- **the ceremony is a pin, not a finger.** a vm has no fingerprint reader and no ir camera, so user
  verification is something a person types. it is a weaker factor than the physical machine it
  imitates, and the card says so.
- **macos is refused** because a guest has no secure enclave, so there is nothing to bind a touch id
  credential to. its icloud path is refused for the other reason: it is synced, not platform.
- **linux is refused** because there is no os-level webauthn backend. chromium on linux falls back
  to a hardware key or the phone hybrid flow, so the honest answer is the portable lane or a phone
  in proximity, never a software authenticator wearing linux's name. `twofa.py` already refuses the
  `fido:`/`cable:` qr because that handshake is not a payload; the *flow* is legitimate, and it
  needs a phone, not a decode.

## the snapshot rule, which is all-or-nothing

a platform passkey survives a stop **only if the binding state is in the snapshot**:

- the virtual tpm state
- the same network address on thaw
- the same machine identity: machine-id, hostname, mac

the site enrolled a credential on one device. come back with a fresh tpm, a new address and a new
hostname, and that is a different device presenting a credential it cannot prove it owns. this is
also why the maritime read mattered: their restore recreates the network tap with the address the
guest had when it slept, which is exactly the discipline a platform credential needs.

**if the snapshot cannot carry a tpm state, do not enrol one.** a passkey that dies at the first
burn is worse than a password that comes back.

## recovery exists before the burn, or not at all

a password comes back from a vault in one step. a passkey does not: it cannot be typed back in.
so `recovery()` refuses a plan that has neither a second credential nor a recovery code, because
after the machine stops there is nothing left to type and no honest report brings the account back.

`check()` reuses `session.check` rather than growing a second implementation, because the question
is identical: a profile that carries a credential, and a page only a signed-in user can see. what
it adds is the sentence that matters afterwards: **there is no re-auth here.**

## where it lives

`src/spawnables/passkey.py` — `platform_authenticator(os)`, `synced(provider)`, `portable()`,
`snapshot_rule()`, `recovery()`, `check()`, `plan()`, `card()`. it sits beside `twofa.py` because
the shape is the same: an enrolment device and a steady-state device, and the ceremony in between.

`verified: false` until a windows guest has enrolled a hello passkey against a swtpm, been
snapshotted, thawed, and answered a signed-in page. documentation is not laundered into experience.
