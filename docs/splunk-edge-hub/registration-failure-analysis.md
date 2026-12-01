# Splunk Edge Hub: registration failure analysis

**Hub:** `splunkedgehub-14949851`, model SPLKEH201GL, serial ACT-076-2723-0006
**puckId:** `7d11abdd-918a-42b1-86f9-3a7097da5b19`
**Firmware:** v2.4.0 (bootloader 2022.04-6.4.0)
**Source:** `hub-logs.zip` (journal exports, `dmesg`, `NetworkManager.log`, `top.txt` and others)
**Times:** hub local time (Europe/Stockholm, CET = UTC+1) unless marked UTC

## 1. Summary

Two separate problems prevent the hub from registering with Splunk Secure Gateway (SSG) through Spacebridge.

| # | Problem | Where it fails | Depends on IP mode? |
|---|---------|----------------|---------------------|
| A | Spacebridge answers `RegisterPublicKeysRequest` with **HTTP 400** | Hub to Spacebridge, before the hub talks to the SSG or the Splunk Cloud stack | No. Seen on DHCP, also with NTP and a synced phone (user-reported) |
| B | **Static (fixed) IP settings are not applied** when the registration step starts | Hub-local network setup (`set_network_mode`) | Yes. This is what blocks a DHCP-less server environment |

The Splunk Cloud instance is not implicated. Other hubs register against it. Failure A happens before any Cloud credentials are used.

## 2. Test procedure and environment

Taken from the logs and from the user's description.

- Registration and configuration are done through the mobile app and the Wi-Fi web GUI. There is no CLI access to the hub.
- The hub's own access point (`SplunkEdgeHub-14949851`, `10.250.250.1/24`) is used to reach Advanced Config. The laptop appeared as `10.250.250.103`.
- The target environment is a server network **without DHCP**. Intended fixed IP settings:
  - Address `172.27.52.91/24`, gateway `172.27.52.1`.
  - DNS `172.27.52.245` and `172.27.50.240`.
- User-reported tests:
  - The hub was previously tested on automatic IP (DHCP) with the same outcome.
  - An NTP server was set up on the second attempt, before the logs were collected. The result was the same.
  - The phone is always connected to the network and clock-synchronized.

## 3. Timeline from the logs

### 3.1 Attempts 1 and 2: DHCP network, HTTP 400 (11 Nov)

| Time | Event |
|------|-------|
| 10:10:31 | `network0` gets a DHCP lease about 5 s after boot. The network works. |
| 10:26:36 | Registration #1 started (`splunk-registration`) |
| 10:26:56 | Network set to client mode. `ip_method: auto`, `ip_address` empty |
| 10:27:05 | Reachability check **SUCCESS** for `http.eu-central-1.spacebridge.splunkcx.com` (HTTP 200) |
| 10:27:05 | `Starting registration with SSG` |
| 10:27:10 | **`HTTP error during RegisterPublicKeysRequest (400)`**, body `[20B blob data]` |
| 10:27:10 | `Spacebridge registration failed`, then "Rolling back registration changes" |
| 10:32:36 | Registration #2 started from Advanced Config |
| 10:33:04 | Reachability SUCCESS (same host) |
| 10:33:09 | **Same HTTP 400** on `RegisterPublicKeysRequest`, then rollback |

Failure location in the stack trace:

```
iotpuck/spacebridge/registration.py:32  register_with_spacebridge
cloudgateway/registration_auth_v2.py:81  authenticate_client_v2 -> send_public_keys
cloudgateway/private/registration/registration_utils.py:236  RegistrationError
```

### 3.2 Move to the fixed-IP network (11 Nov)

| Time | Event |
|------|-------|
| 10:34:06 | Ethernet link down (`dmesg`). Network services restart at 10:34:21 (`NetworkManager` re-initialised). |
| 10:34:27 | Link up 1 Gbps. DHCP starts and then **times out every 45 s**: 10:35:12, 10:35:57, 10:36:42, 10:37:27 and on. No DHCP server is present. |
| 10:35:23 to 25 | `aktualizr-torizon`: `curl error 6, Couldn't resolve host name`. This is a side effect of having no network. |

### 3.3 Attempt 3: fixed IP, "Failed to set network mode" (started 11 Nov, ran on 1 Dec)

| Time | Event |
|------|-------|
| 11 Nov 10:42:19 | **Static config saved** in Advanced Config: `dhcpEnabled: False`, address `172.27.52.91/24`, gateway `172.27.52.1`, `autoDnsEnabled: False`, DNS `172.27.52.245` and `172.27.50.240`. The same entry shows `hasNewConfigToApply: False`. |
| 11 Nov 10:42:27 | NetworkManager auto-activates `network0` with **DHCP**, not manual |
| 11 Nov 10:42:34 | Registration #3 started |
| 1 Dec 12:20:39 | Hub clock jumps from 11 Nov to 1 Dec. It is set from the client (`date -u -s @1796124039`, 11:20:39 UTC). The logs have no entries between 11 Nov 10:42 and 1 Dec 12:20, so the clock was about 20 days behind when the phone set it. |
| 1 Dec 12:20:46 | `nmcli con up network0` starts `dhcp4 ... beginning transaction (timeout in 45 seconds)` |
| 1 Dec 12:21:32 | `Error: Connection activation failed: IP configuration could not be reserved (no available address, timeout, etc.)` |
| 1 Dec 12:21:32 | `start_network_client.sh` exits with status 4, then `RegistrationFailedException: Failed to set network mode` (`registration.py:156` and `:304`), then rollback |
| 1 Dec 12:22:17 to 12:23:47 | NetworkManager keeps retrying DHCP on `network0` and failing |

## 4. Findings

### Finding A: HTTP 400 from Spacebridge on `RegisterPublicKeysRequest`

- Network, DNS and TLS to Spacebridge work. The reachability check returned HTTP 200 and registration reached the Spacebridge request stage.
- The failing call registers the hub's public keys with Spacebridge. It happens before the hub is paired with the SSG and before any Splunk Cloud credentials are used.
- The response body (`[20B blob data]`) is hidden in the exported journal, so the real reason for the 400 is not visible in these logs.
- Eliminated causes:
  - Cloud instance health. Other hubs register against it.
  - IP mode. It also fails on DHCP.
  - Clock problems. NTP was used and the phone is synced. Attempt 1 was only about 17 s off the hub clock and still failed.
- Remaining differences to check against working hubs:
  - Firmware v2.4.0 and the mobile app version used.
  - This hub's identity (`puckId`), which may have a stale or blocked record on the Spacebridge side.
  - The region selected, `eu-central-1`. Compare with the region your working hubs use.
- The `us-east-1` Spacebridge host seen in `splunk-network-manager.log` appears only after a rollback. It is most likely the default region and is not evidence of a mismatch.

### Finding B: static IP settings are ignored by the registration step

- Static settings are accepted and logged in Advanced Config at 10:42:19.
- `NetworkManager.log` shows **no** `connection-update` on `network0` with any `ipv4.*` arguments after that point. The profile stayed on `ipv4.method auto`.
- When registration starts, `start_network_client.sh` resets the network to client mode and brings `network0` up. The earlier runs logged `ip_method: auto` with an empty `ip_address` and no DNS servers.
- On a network without DHCP the activation fails, registration aborts at `set_network_mode`, and Spacebridge is never contacted.
- Inference: the registration flow re-applies its own (DHCP) network config and does not pick up the saved static settings. On a DHCP-less server network this cannot succeed.

### Other log noise (unrelated to registration)

- `splunk-logs-router`: `TypeError: can only concatenate str (not "list") to str`.
- `notify-hub-updates`: `'NoneType' object has no attribute 'version'`.
- `splunk-startup`: CAAM encrypted volume mount error at boot.
- `bme688_sensor`: read timeout at 12:21:45 on 1 Dec.
- Both `ntpd` and `systemd-timesyncd` are running (visible in `top.txt`). This is a minor oddity.

## 5. Recommendations

1. Open a Splunk Support case covering both findings. Attach this report and the log zip.
   - For A, request the Spacebridge-side error for the failed requests and a check for a stale or blocked record for this `puckId`.
   - Request times (UTC): `2026-11-11 09:27:10` and `09:33:09`. Add the time of the latest failed attempt.
   - Provide: hub serial `ACT-076-2723-0006`, `puckId` `7d11abdd-918a-42b1-86f9-3a7097da5b19`, region `eu-central-1`, and the stack name.
   - For B, report that static Ethernet settings saved in Advanced Config are not used when registration starts (`ipv4.method auto`). Include the 11 Nov 10:42:19 Advanced Config entry and the 1 Dec 12:20:46 to 12:21:32 failure.
2. Compare with a hub that registered successfully: firmware version, app version and phone or OS used, and the region selected in the app.
3. Until B is fixed, a workaround that avoids DHCP is a temporary DHCP reservation or scope for the hub on the server VLAN. This was not tested.
4. After B is addressed, re-capture logs straight after a failed run and ask support to retrieve the raw 400 response body.

## 6. Open items and unverified points

- The real reason for the 400 is not visible in the logs. It needs Spacebridge-side data.
- The statement that registration ignores the saved static config is an inference from the logs. Firmware source was not available for review.
- The earlier DHCP tests are user-reported. The exported logs contain only the DHCP attempts at 10:27 and 10:33 on 11 Nov.
- The user reports the NTP server was set up for the second attempt (10:32 to 10:33 on 11 Nov). The logs do not show the NTP configuration, so this is not verified.
