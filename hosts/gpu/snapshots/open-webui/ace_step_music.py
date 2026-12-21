"""
title: ACE-Step 1.5
description: Gera música localmente e anexa um MP3 ao chat.
version: 1.0.0
"""
import json
from uuid import UUID

from open_webui.models.config import Config
from open_webui.models.users import UserModel
from open_webui.routers.images import upload_image
from open_webui.utils.session_pool import get_session


class Tools:
    async def gerar_musica(
        self,
        prompt: str,
        duracao_segundos: int = 30,
        instrumental: bool = True,
        letra: str = "",
        idioma: str = "",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
    ) -> str:
        """Gera uma música inédita e anexa um MP3. Use quando o usuário pedir para criar uma música.

        :param prompt: Descreva gênero, instrumentos, ritmo, clima e tipo de voz.
        :param duracao_segundos: Duração de 10 a 600 segundos. O padrão é 30.
        :param instrumental: True para uma música sem voz. Para cantar, use False.
        :param letra: Letra que deve ser cantada, se fornecida ou criada a pedido.
        :param idioma: Código de duas letras da voz, como pt ou en.
        """
        if __request__ is None or not __user__:
            return json.dumps({"error": "A geração precisa ser solicitada em um chat autenticado."})
        user = UserModel(**__user__)
        connections = await Config.get("images.connections") or []
        provider = next((entry for entry in connections if entry.get("id") == "flux3-lxc223"), None)
        if not provider or not provider.get("key"):
            return json.dumps({"error": "A conexão local de mídia não está configurada."})
        payload = {
            "prompt": prompt, "duration": duracao_segundos,
            "instrumental": instrumental, "lyrics": letra, "language": idioma,
        }
        if __event_emitter__:
            await __event_emitter__({"type": "status", "data": {"description": "Gerando música com ACE-Step", "done": False}})
        status = "Não foi possível gerar a música"
        try:
            session = await get_session()
            headers = {"Authorization": "Bearer " + provider["key"]}
            async with session.post("http://192.168.2.223:1235/v1/audio/music", json=payload, headers=headers) as response:
                if response.status == 429:
                    return json.dumps({"error": "O gerador está ocupado. Tente novamente quando o pedido atual terminar."})
                if response.status != 200:
                    return json.dumps({"error": f"O gerador retornou HTTP {response.status}."})
                audio = await response.read()
                backend = response.headers.get("X-Flux-Backend")
                if not audio or len(audio) > 16 * 1024 * 1024 or response.content_type != "audio/mpeg":
                    return json.dumps({"error": "O gerador não retornou um MP3 válido."})
            metadata = {"generator": "ACE-Step 1.5", "seconds_requested": duracao_segundos}
            if __chat_id__ and __message_id__:
                try:
                    UUID(__chat_id__)
                    metadata.update(chat_id=__chat_id__, message_id=__message_id__)
                except (TypeError, ValueError):
                    pass
            _, file = await upload_image(__request__, audio, "audio/mpeg", metadata, user, name="musica-ace-step")
            if __event_emitter__:
                await __event_emitter__({"type": "files", "data": {"files": [{"type": "audio", **file}]}})
            status = "Música gerada"
            return json.dumps({
                "mp3": file["url"], "file_id": file["id"], "backend": backend,
                "download": f"[Baixar MP3]({file['url']})",
            })
        finally:
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": status, "done": True}})
