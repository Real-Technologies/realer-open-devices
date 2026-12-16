# Realer Open Devices

An early-stage, independent-source-code project for building and maintaining open tools,
SDKs and reference firmware for IoT control devices that connect to Realer.

Realer is an existing IoT platform: https://www.therealer.com/

## First component: read-only device probe

A dependency-free Python 3.10+ diagnostic for developers. The probe reads the
documented device bootstrap endpoint, checks the response and prints only counts
and supported transport names. It does not poll desired states, send feed data,
expose raw catalog details, or operate physical hardware.

Use a short-lived access token for **your own development device**. Obtain it
using the official documentation. The probe does not currently implement token
issuance or renewal. Set credentials in your environment without storing their
values in shell history or the repository. For example, in bash:

```bash
read -r -p "Device ID: " REALER_DEVICE_ID
read -r -s -p "Access token: " REALER_ACCESS_TOKEN
printf '\n'
export REALER_DEVICE_ID REALER_ACCESS_TOKEN
python3 realer_probe.py
unset REALER_DEVICE_ID REALER_ACCESS_TOKEN
```

The endpoint is fixed to the public API origin, TLS verification is enabled, and
redirects are refused. Only perform live checks on a device you control. A live
API read may count toward the device's usage allowance; no live calls are
needed to test this project.

Run offline tests:

```bash
python3 -m unittest -v
```

## Status

Experimental foundation, **not production firmware**. The first implementation
is based solely on publicly documented interfaces and tested with synthetic
responses, not against a live device. It is not a hardware safety assessment,
nor evidence that any board is certified or supported yet.

## Roadmap

1. Confirm the current OAuth contract and add least-privilege token handling.
2. Build transport-independent helpers and fixture-based contract tests.
3. Prototype ESP32 reference firmware with an LED-only demonstration and validate
   it on selected hardware. Compare ESP32, RP2040 Wi-Fi and STM32 variants before
   expanding support.
4. Implement HTTPS and MQTT/TLS adapters, command expiry, ordering, idempotency,
   reconnect handling and reporting in accordance with the public API contract.
5. Establish release, documentation, security reporting and hardware-validation
   practices before any production use.

## References

- https://www.therealer.com/api_docs/home?locale=en
- https://www.therealer.com/api_docs/device_http?locale=en
- https://www.therealer.com/api_docs/device_commands?locale=en

## Contribution and license

Contributions should contain only code that can lawfully be released; never
include private Realer backend code, credentials or device/user data. See
SECURITY.md for precautions. License: Apache-2.0, applicable to this
new repository's original code only, not the Realer platform.
