# Home Assistant · Echo Dot in the living room

The Echo Dot 5th generation (C2N6L4, `cannoli`) runs TECHO5 v1.0.119 on the device. It connects over Wi-Fi to Home Assistant and Music Assistant. On **2026-12-31**, the Mac reached all four endpoints below.

| Service | LAN endpoint |
| --- | --- |
| Echo Dot · ESPHome native API | `192.168.2.31:6053` |
| Echo Dot · Sendspin | `192.168.2.31:8928` |
| Home Assistant | [homeassistant.local](http://homeassistant.local:8123/) · `192.168.2.23:8123` |
| Music Assistant | [Player settings](http://192.168.2.23:8095/#/settings/players) · `192.168.2.23:8095` |

## Voice and music

Say **Alexa** to wake the local assistant. If the ring is red, press the microphone button on the Echo to unmute it. The Portuguese Assist pipeline uses [Whisper and Piper on gpu / CT 227](../gpu/services/227-voice.md). Both assistant slots use **Early** reply delivery.

The Echo and its Music Assistant player share the **Sala** area. For music requests by name, expose the Music Assistant player to Assist. If playback fails, select the Sendspin player in Music Assistant and try a track there first. [Voice control, music and troubleshooting](voice.md) · [TECHO5 music guide](https://github.com/HuskerMinion/techo5/blob/main/docs/music-assistant.md)

## Startup and recovery

Power on normally to start TECHO5 from slot B. Hold **Volume +** while connecting power to start rooted Fire OS 6.5.7.5 (build 8349) from slot A. Both choices were tested in RAM on 2026-12-30. A normal reboot then brought TECHO5 back online and reconnected it to Home Assistant.

The upgrade to 8349 prevents a return to the original factory build. To restore unmodified Fire OS, reconnect the USB pin guide and follow the [Firebreak stock restore guide](https://github.com/Gamer92000/gamer-firebreak/blob/main/docs/cannoli.md#restore-stock). The restore replaces both slots and preserves user data. [TECHO5 recovery options](https://github.com/HuskerMinion/techo5-dot/blob/main/docs/cannoli-details.md#going-back)

## Backups

The only local copy of the recovery files is in `backups/echo-dot/` in this Mac checkout. Git ignores this directory. The Firebreak backup was taken after the 8349 upgrade. The TECHO5 backup predates installation and includes the TWRP image, the original modules and the compiled audio driver.

Verify the checkout copy from the repository root on macOS.

```sh
cd backups/echo-dot
shasum -a 256 -c SHA256SUMS
```
