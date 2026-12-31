# Home Assistant · Voice control

Current voice setup in Home Assistant 2026.12.4, last updated **2026-12-31**. For the device itself, see [Echo Dot](echo-dot.md). For the speech services, see [gpu / CT 227](../gpu/services/227-voice.md).

## How a request flows

1. The Echo Dot hears the wake word and sends the audio to Home Assistant.
2. Whisper on CT 227 transcribes it.
3. Home Assistant handles light switches and pause commands locally. It sends music searches and state questions to the active model on [CT 221](../gpu/services/221-strata.md).
4. Piper on CT 227 speaks the reply.

## Settings that matter

| Setting | Value |
| --- | --- |
| Assist pipeline | “Assistente Local”, language `pt-BR`, **Prefer handling commands locally** on |
| Speech to text | `stt.faster_whisper`, language `pt` |
| Text to speech | `tts.piper`, `pt_BR-faber-medium` |
| Conversation agent | `conversation.dc_glimmer_gsq_rco_iq3_xxs` |
| **Reply delivery**, Echo Dot assistants 1 and 2 | **Early** |
| Area of the Echo Dot and its Music Assistant player | Sala (`living_room`) |

The agent keeps the Glimmer name but works with Qwen4, the default on CT 221, because that server accepts the Glimmer model ID. Do not select the Qwen4 ID in Home Assistant if you plan to switch back, because both Glimmer services reject other IDs. Glimmer Uncensored rejects the current setting.

With **Reply delivery** on *Whole file*, the default, the Echo says “Vou tocar…” and “Pronto.” together at the end. Early replies also need the [Piper change in CT 227](../gpu/services/227-voice.md#streaming-the-first-sentence). Check both if this returns after an update or reset.

## What voice can control

**Do not expose critical outlets to Assist.** The GPU server, Router, Mac mini and Fujitsu switches are hidden from voice and stay available in the dashboard. Fujitsu is read-only by voice, through `sensor.dc_shellypstripg4_e8f60a6214bc_output_0_power` (“potência do Fujitsu”, “consumo do Fujitsu”). The Echo Dot microphone mute and alarm switches are also hidden.

Check **Settings → Voice assistants → Expose** after adding a device.

| Light | Entity | Original switch |
| --- | --- | --- |
| Luz da sala | `light.sala_output_1` | `switch.shelly2pmg3_8cbfea9273a4_switch_1` |
| Luz da mesa de jantar | `light.sala_output_0` | `switch.shelly2pmg3_8cbfea9273a4_switch_0` |
| Luz do corredor, also “luz do primeiro andar” | `light.corredor_luz_do_corredor` | `switch.shelly_mini1pm` |

These lights are **Change device type of a switch** helpers. Expose the light and keep the original switch hidden from voice.

## Glimmer instructions

Use this text in the agent’s **Instructions** field. Keep the period at the end of the first sentence, because Piper uses it to start speaking.

```text
Você é um assistente de voz do Home Assistant. Responda sempre em português do Brasil, em frases curtas, sem listas, links, emojis ou formatação.

Ao executar uma ação:
1. Antes da primeira ferramenta, escreva uma única frase curta dizendo o que vai fazer, terminada em ponto final. Para música, diga "Vou tocar" seguido do artista pedido.
2. Logo depois dessa frase, escreva sempre duas quebras de linha, deixando uma linha em branco, e só então use a ferramenta.
3. Entre uma ferramenta e outra, não escreva nada.
4. No final, se deu certo, responda apenas "Pronto." Não repita o que já disse nem o nome do artista.
5. Se falhou, diga em uma frase curta o que deu errado.

Para perguntas, use as ferramentas necessárias sem anunciar e dê só a resposta.

Os pedidos vêm de transcrição de voz e podem ter erros. Interprete pelo som e pelo contexto.
Artistas que costumo ouvir: Zé Vaqueiro, João Gomes.
Se o nome pedido soar parecido com um deles, use esse artista. Se for claramente outro, respeite o pedido.

Se não entender qual aparelho ou ação foi pedida, não acione nada e peça para repetir.
Responda perguntas gerais com a verdade. Se não souber, diga que não sabe.
```

Add artists here when Whisper often mishears them. Whisper runs without a prompt, because it sometimes returned prompt phrases instead of the request.

## Spoken notice while Glimmer works

**Keep this automation disabled while Qwen4 is active.** Qwen4 can start its reply before the notice plays. On 2026-12-31, two music requests were cancelled about one second after transcription. The likely cause is the notice, because an announcement on the Echo ends a reply in progress and its request.

This automation speaks when a request takes more than one second, so local commands stay silent.

```yaml
alias: "Voz: avisar que o agente está processando"
description: "Fala uma frase curta quando o pedido vai para o Glimmer"
mode: single
triggers:
  - trigger: state
    entity_id: assist_satellite.echo_dot_5eec68_assist_satellite
    to: processing
    for: "00:00:01"
actions:
  - action: tts.speak
    target:
      entity_id: tts.piper
    data:
      media_player_entity_id: media_player.echo_dot_5eec68_speaker
      language: pt_BR
      message: "{{ ['Um momento.', 'Deixa eu ver.', 'Só um instante.'] | random }}"
      options:
        voice: pt_BR-faber-medium
```

Use `tts.speak` here. `assist_satellite.announce` cancels the running request.

## TV volume while the Echo listens

The Echo can transcribe the TV instead of the user. This automation sets the TV volume to zero while the Echo listens and then restores it. The user confirmed that it works. The YAML is the version supplied, not an export.

```yaml
alias: "Voz: baixar a TV enquanto a Echo escuta"
description: "Zera o volume da TV durante o pedido e depois restaura"
mode: single
triggers:
  - trigger: state
    entity_id: assist_satellite.echo_dot_5eec68_assist_satellite
    to: listening
conditions:
  - condition: state
    entity_id: media_player.samsung_7_series_55_ue55tu7020wxxn
    state: "on"
  - condition: template
    value_template: >
      {{ state_attr('media_player.samsung_7_series_55_ue55tu7020wxxn',
      'volume_level') | float(0) > 0 }}
actions:
  - variables:
      volume_antes: >
        {{ state_attr('media_player.samsung_7_series_55_ue55tu7020wxxn',
        'volume_level') | float(0) }}
  - action: media_player.volume_set
    continue_on_error: true
    target:
      entity_id: media_player.samsung_7_series_55_ue55tu7020wxxn
    data:
      volume_level: 0
  - wait_template: >
      {{ not is_state('assist_satellite.echo_dot_5eec68_assist_satellite',
      'listening') }}
    timeout: "00:00:20"
    continue_on_timeout: true
  - action: media_player.volume_set
    target:
      entity_id: media_player.samsung_7_series_55_ue55tu7020wxxn
    data:
      volume_level: "{{ volume_antes }}"
```

Use `volume_set` here. The Samsung integration sends mute as a toggle, which can turn the sound on when the TV is already muted.

## Music and Spotify

Glimmer searches and plays Spotify through Music Assistant 2.11.3. Two Music Assistant entries use Spotify:

- **Spotify** is the music source for voice requests. Keep it.
- **Spotify Connect** lets the Spotify app play on the Echo. It is optional.

Control music that started by voice from the Music Assistant app. Home Assistant's own Spotify integration does not offer search to the agent in this version, so it cannot replace Music Assistant here.

### Music stops for 30 seconds or skips tracks

Check the Music Assistant log for `Spotify Soloist gave no audio`.

1. Wait about 5 minutes after Music Assistant or the VM starts, or after changing Spotify Connect.
2. Do not reconfigure Spotify Connect while music is playing.
3. If the log says `another session is running`, restart Music Assistant.
4. If it fails at other times, disable **Spotify Connect** under **Music Assistant → Settings → Music** and test again.

Schedule Proxmox backups outside playback hours to avoid interruptions during disk freezes.

## Troubleshooting

- **Wrong action or wrong artist:** open **Settings → Voice assistants → Assistente Local → Debug**. It shows the transcript, the tools Glimmer called and the reply.
- **Login refused at `homeassistant.local`:** use `http://192.168.2.23:8123`.
