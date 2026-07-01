# HW Smart Charger

Custom Home Assistant integration for BLE chargers that advertise as `HWCDQ*` and use the
`HW Smart Charger` Android application or `RogerCharger` on iOS.

It targets a family of chargers built around Huawei power supply modules such as `R4875G1`,
`R4850N6`, `R4815G2`, `R4830G1`, and similar units with a custom control board, display, and
BLE interface. These chargers are known under names such as `GuLi Hyper Charger`, `Roger Charger`,
and others. They use a shared BLE control-board platform that is OEM-branded for different
sellers.

The integration is focused on safe day-to-day use in Home Assistant: live telemetry, output
on/off control, and a small set of low-risk utility functions.

## Current support

Current features:

- Automatic Bluetooth discovery by service UUID or `HWCDQ*` local name
- Live telemetry:
  - input voltage, current, power, frequency
  - output voltage, current, power
  - temperatures
  - efficiency
  - accumulated charge
  - accumulated energy
- Output control:
  - output on/off switch
  - confirmation based on charger telemetry, without optimistic state updates
- Safe utility actions:
  - firmware version readout
  - reset accumulated statistics button
- Connection behavior controls:
  - continuous mode
  - periodic connect/disconnect mode
  - connected time
  - cooldown time
  - preserve last values while disconnected

Not in scope for the current release:

- voltage/current setting changes
- charger configuration editing
- advanced charger options from the mobile app

## Requirements

- Home Assistant with the built-in `Bluetooth` integration enabled
- A connectable Bluetooth path to the charger
- For the common deployment model: ESPHome BLE Proxy or another Home Assistant Bluetooth proxy

The integration does not scan outside Home Assistant. The charger must first be visible to the
Home Assistant Bluetooth stack.

## Installation

### Install with HACS

1. Open `HACS -> Integrations`.
2. Open the top-right menu and choose `Custom repositories`.
3. Add repository URL:

```text
https://github.com/osnwt/ha-hw-smart-charger-integration
```

4. Select repository type `Integration`.
5. Find `HW Smart Charger` in HACS and install it.
6. Restart Home Assistant.
7. Add `HW Smart Charger` from `Settings -> Devices & Services`.

### Manual installation

1. Copy `custom_components/hw_smart_charger` into your Home Assistant `config/custom_components/` directory.
2. Restart Home Assistant.
3. Add `HW Smart Charger` from `Settings -> Devices & Services`.

## Usage notes

- Device discovery may still require entering the BLE MAC address manually in some setups.
- The device page is shown as `HW Smart Charger`.
- Current charger settings are not writable from Home Assistant yet by design.

## Screenshots

### Integration

![Integration page](assets/screenshots/integration.png)

### Dashboard

![Dashboard view](assets/screenshots/dashboard.png)

### Device page

![Device page](assets/screenshots/device_info_1.png)

### Configuration and diagnostics

![Configuration and diagnostics](assets/screenshots/device_info_2.png)
