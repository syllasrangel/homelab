"""
title: Chatterbox V3 pt-BR
description: Gera locução em português brasileiro e anexa um WAV ao chat.
version: 1.0.0
"""
import json
from uuid import UUID

from open_webui.models.config import Config
from open_webui.models.users import UserModel
from open_webui.routers.images import upload_image
from open_webui.utils.session_pool import get_session


class Tools:
    async def gerar_narracao(
        self,
        roteiro: str,
        expressividade: float = 0.6,
        dispositivo: str = "cuda",
        __request__=None,
        __user__=None,
        __event_emitter__=None,
        __chat_id__=None,
        __message_id__=None,
    ) -> str:
        """Narra um roteiro em português brasileiro e anexa um WAV para baixar e editar.
        Use quando o usuário pedir locução, voz para vídeo ou narração em áudio.

        :param roteiro: Texto exato da locução, sem instruções de cena, até 1.800 caracteres.
        :param expressividade: De 0,25 para leitura mais neutra até 1,0 para mais interpretação.
        :param dispositivo: cuda para RTX ou cpu para gerar sem ocupar a GPU.
        """
        if __request__ is None or not __user__:
            return json.dumps({"error": "A narração precisa ser solicitada em um chat autenticado."})
        if dispositivo not in ("cpu", "cuda"):
            return json.dumps({"error": "Use cuda ou cpu."})
        user = UserModel(**__user__)
        connections = await Config.get("images.connections") or []
        provider = next((entry for entry in connections if entry.get("id") == "flux3-lxc223"), None)
        if not provider or not provider.get("key"):
            return json.dumps({"error": "A conexão local de mídia não está configurada."})
        payload = {
            "input": roteiro, "model": "chatterbox-v3-pt-br", "voice": "locutora-br",
            "exaggeration": expressividade, "device": dispositivo, "response_format": "wav",
        }
        status = "Não foi possível gerar a narração"
        if __event_emitter__:
            await __event_emitter__({"type": "status", "data": {"description": "Gerando narração em pt-BR", "done": False}})
        try:
            session = await get_session()
            headers = {"Authorization": "Bearer " + provider["key"]}
            async with session.post("http://192.168.2.223:1235/v1/audio/speech", json=payload, headers=headers) as response:
                if response.status != 200:
                    error = await response.json(content_type=None)
                    message = (error.get("error") or {}).get("message") or f"HTTP {response.status}"
                    return json.dumps({"error": message, "status": response.status})
                audio = await response.read()
                backend = response.headers.get("X-Flux-Backend")
                if not audio.startswith(b"RIFF") or not 1024 <= len(audio) <= 25 * 1024 * 1024:
                    return json.dumps({"error": "O gerador não retornou um WAV válido."})
            metadata = {"generator": "Chatterbox V3 pt-BR", "backend": backend}
            if __chat_id__ and __message_id__:
                try:
                    UUID(__chat_id__)
                    metadata.update(chat_id=__chat_id__, message_id=__message_id__)
                except (TypeError, ValueError):
                    pass
            _, file = await upload_image(__request__, audio, "audio/wav", metadata, user, name="narracao-chatterbox")
            if __event_emitter__:
                await __event_emitter__({"type": "files", "data": {"files": [{"type": "audio", **file}]}})
            status = "Narração gerada"
            return json.dumps({"wav": file["url"], "file_id": file["id"], "backend": backend,
                               "download": f"[Baixar WAV]({file['url']})"})
        finally:
            if __event_emitter__:
                await __event_emitter__({"type": "status", "data": {"description": status, "done": True}})
