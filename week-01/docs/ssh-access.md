# SSH Access Guide

This guide describes the access pattern without publishing student identifiers,
keys, IP addresses, or internal server details. Obtain the current hostnames and
authorization from the project supervisor.

**For the [student notebook](../../docs/student/02-shared-data.md), you need
only the controller.** Ask your instructor for its approved address, host
fingerprint and key setup procedure. Check that login works without a prompt
before class. A password and Duo login alone cannot run inside the notebook.

## Prerequisites

1. Connect through the network access method approved by UConn. During the
   on-campus setup used for this project, this was the `UConn-Secure` Wi-Fi
   network.
2. Confirm that the student's regular NetID has been granted access to the VMs.
3. Open a terminal with OpenSSH. The examples use PowerShell.
4. Substitute the assigned NetID and hostname for the placeholders below.

## First login

```powershell
ssh YOUR_NETID@CONTROLLER_HOST
```

On first contact, verify the server's host-key fingerprint through an approved
source before accepting it. Complete password and Duo authentication when
prompted. After login, verify the destination:

```bash
whoami
hostname -f
```

Use `exit` to return to the local terminal. The same login command works
in macOS and Linux shells. For key paths there, use `"$HOME/.ssh/KEY_NAME"`.
Keep using an existing approved key if you already have one.

## Dedicated SSH key

For a new key, choose an unused filename. Decline any overwrite prompt:

```powershell
ssh-keygen -t rsa -b 4096 -f "$env:USERPROFILE\.ssh\id_rsa_uconn_hadoop" -C "uconn-hadoop"
```

This creates two files:

- `id_rsa_uconn_hadoop`: private key; never share or commit it.
- `id_rsa_uconn_hadoop.pub`: public key; install this on authorized servers.

Copy the public key to a server using the procedure approved by UConn. Then test
explicitly with the dedicated private key:

```powershell
ssh -i "$env:USERPROFILE\.ssh\id_rsa_uconn_hadoop" YOUR_NETID@CONTROLLER_HOST
```

Only administrators or researchers who need direct worker access should
repeat the approved setup for each authorized worker. Installing a key on
one machine does not authorize it on the others.

## Common outcomes

- `Permission denied`: confirm that the NetID was granted access and that the
  correct account and key were selected.
- Connection timeout: check the approved network or university VPN and hostname.
- Direct SSH to worker 2 has sometimes reset for an unknown reason. If authorized,
  try `ssh -J YOUR_NETID@CONTROLLER_HOST YOUR_NETID@WORKER_HOST` with the
  approved keys configured locally for both hosts.
- Host-key warning: do not bypass it automatically; verify whether the server was
  rebuilt or its key legitimately changed.
- Too many authentication failures: select the intended key explicitly with
  `ssh -i` and contact an administrator if the problem persists.

## Information that must remain private

Do not commit passwords, Duo codes, private keys, public keys tied to a person,
NetIDs, authentication transcripts, server fingerprints, or internal IP
addresses. Server administrators may retain connection and activity logs.
