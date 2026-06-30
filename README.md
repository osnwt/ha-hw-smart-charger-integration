# Huawei Charger Integration

Custom Home Assistant integration for GuLi / HW Smart Charger BLE chargers based on
Huawei R4875G1 modules.

Current scope:

- BLE discovery by service or `HWCDQ*` name.
- Telemetry polling and notifications.
- Read-only: no commands ot settings is currently sent.

## Local Development

Start a disposable Home Assistant container:

```sh
./scripts/start.sh
```

Open Home Assistant at `http://localhost:8123`.

Restart after integration changes:

```sh
./scripts/restart.sh
```

Runtime Home Assistant state is stored in `data/` and is intentionally ignored by git.

## Integration Path

Home Assistant loads the integration from:

```text
custom_components/huawei_charger
```
