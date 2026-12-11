import os
import hmac
import hashlib
import httpx
from typing import Dict, Any, Optional, List

WEBHOOK_TOKEN_HEADER = "X-Evo-Webhook-Token"


def build_webhook_token(api_key: str) -> str:
    """Token que Evolution envía en cada webhook. Se deriva de la API key para no exponerla."""
    return hmac.new(api_key.encode("utf-8"), b"evolution-webhook", hashlib.sha256).hexdigest()


class EvolutionClient:
    def __init__(self, base_url: str, api_key: str):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.headers = {
            "apikey": self.api_key,
            "Content-Type": "application/json"
        }
        self._release_cache = {"data": None, "timestamp": 0}
        self._client: Optional[httpx.AsyncClient] = None

    def _get_client(self) -> httpx.AsyncClient:
        """Retorna el cliente HTTP compartido con Keep-Alive connection pooling."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(30.0, connect=10.0),
                limits=httpx.Limits(max_keepalive_connections=20, max_connections=50, keepalive_expiry=60.0)
            )
        return self._client

    async def aclose(self):
        """Cierra el pool de conexiones HTTP persistentes."""
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def get_engine_info(self) -> Dict[str, Any]:
        """Obtiene la información base del motor Evolution API (versión y versión de WhatsApp Web simulada)."""
        client = self._get_client()
        try:
            resp = await client.get(f"{self.base_url}/", timeout=8.0)
            if resp.status_code == 200:
                data = resp.json()
                return {
                    "success": True,
                    "version": data.get("version", "2.3.7"),
                    "whatsapp_web_version": data.get("whatsappWebVersion", "2.3000.x"),
                    "client_name": data.get("clientName", ""),
                    "documentation": data.get("documentation", "")
                }
            return {"success": False, "version": "2.3.7", "whatsapp_web_version": "2.3000.x"}
        except Exception as e:
            return {"success": False, "error": str(e), "version": "2.3.7", "whatsapp_web_version": "2.3000.x"}

    async def check_github_releases(self, force_refresh: bool = False) -> Dict[str, Any]:
        """
        Consulta la API pública de GitHub para detectar nuevas versiones de Evolution API (Escenario 1).
        Utiliza caché de 1 hora para evitar cuellos de botella y límites de tasa (rate limits).
        """
        import time
        now = time.time()
        if not force_refresh and self._release_cache["data"] and (now - self._release_cache["timestamp"] < 3600):
            return self._release_cache["data"]

        engine_info = await self.get_engine_info()
        installed_ver = str(engine_info.get("version", "2.3.7")).lstrip("v").strip()
        wa_web_ver = engine_info.get("whatsapp_web_version", "2.3000.x")

        client = self._get_client()
        try:
            headers = {"User-Agent": "EvolutionAPI-VersionSentinel/1.0"}
            resp = await client.get(
                "https://api.github.com/repos/EvolutionAPI/evolution-api/releases/latest",
                headers=headers,
                timeout=10.0,
                follow_redirects=True
            )
            if resp.status_code == 200:
                gh_data = resp.json()
                latest_tag = str(gh_data.get("tag_name", "")).lstrip("v").strip()
                release_name = gh_data.get("name", "")
                html_url = gh_data.get("html_url", "https://github.com/EvolutionAPI/evolution-api/releases")
                published_at = gh_data.get("published_at", "")
                body = gh_data.get("body", "")
                notes_snippet = body[:250].replace("\r", " ").replace("\n", " ").strip() if body else ""

                update_available = False
                if latest_tag and installed_ver:
                    try:
                        def parse_v(v):
                            return [int(p) for p in v.split(".") if p.isdigit()]
                        update_available = parse_v(latest_tag) > parse_v(installed_ver)
                    except Exception:
                        update_available = (latest_tag != installed_ver)

                result = {
                    "success": True,
                    "installed_version": installed_ver,
                    "whatsapp_web_version": wa_web_ver,
                    "latest_version": latest_tag,
                    "update_available": update_available,
                    "release_name": release_name,
                    "release_url": html_url,
                    "published_at": published_at,
                    "notes_snippet": notes_snippet,
                    "update_command": "docker compose pull && docker compose up -d",
                    "checked_at": time.strftime("%Y-%m-%d %H:%M:%S")
                }
                self._release_cache = {"data": result, "timestamp": now}
                return result
            else:
                fallback = {
                    "success": False,
                    "installed_version": installed_ver,
                    "whatsapp_web_version": wa_web_ver,
                    "latest_version": installed_ver,
                    "update_available": False,
                    "error": f"GitHub API status {resp.status_code}",
                    "update_command": "docker compose pull && docker compose up -d",
                    "checked_at": time.strftime("%Y-%m-%d %H:%M:%S")
                }
                return fallback
        except Exception as e:
            return {
                "success": False,
                "installed_version": installed_ver,
                "whatsapp_web_version": wa_web_ver,
                "latest_version": installed_ver,
                "update_available": False,
                "error": str(e),
                "update_command": "docker compose pull && docker compose up -d",
                "checked_at": time.strftime("%Y-%m-%d %H:%M:%S")
            }

    async def fetch_instances(self) -> Dict[str, Any]:
        """Lista todas las instancias/sesiones de WhatsApp en Evolution API con su número, Proxy y Settings."""
        client = self._get_client()
        try:
            resp = await client.get(
                f"{self.base_url}/instance/fetchInstances",
                headers=self.headers,
                timeout=12.0
            )
            if resp.status_code == 200:
                raw_list = resp.json()
                instances = []
                for item in raw_list:
                    name = item.get("name") or item.get("instance", {}).get("instanceName", "")
                    state = item.get("connectionStatus") or item.get("instance", {}).get("state", "unknown")
                    owner_jid = item.get("ownerJid") or item.get("owner") or ""
                    phone_number = owner_jid.split("@")[0] if owner_jid and "@" in owner_jid else (item.get("number") or "")
                    profile_name = item.get("profileName") or ""
                    profile_pic = item.get("profilePicUrl") or ""
                    proxy_obj = item.get("Proxy") or {}
                    setting_obj = item.get("Setting") or {}
                    instances.append({
                        "id": item.get("id"),
                        "name": name,
                        "state": state,
                        "owner_jid": owner_jid,
                        "phone_number": phone_number,
                        "profile_name": profile_name,
                        "profile_pic": profile_pic,
                        "proxy": {
                            "enabled": bool(proxy_obj.get("enabled", False)),
                            "host": proxy_obj.get("host", ""),
                            "port": proxy_obj.get("port", ""),
                            "protocol": proxy_obj.get("protocol", "http") or "http",
                            "username": proxy_obj.get("username", ""),
                            "password": proxy_obj.get("password", "")
                        },
                        "settings": {
                            "rejectCall": bool(setting_obj.get("rejectCall", False)),
                            "msgCall": setting_obj.get("msgCall", ""),
                            "groupsIgnore": bool(setting_obj.get("groupsIgnore", True)),
                            "alwaysOnline": bool(setting_obj.get("alwaysOnline", False)),
                            "readMessages": bool(setting_obj.get("readMessages", False)),
                            "readStatus": bool(setting_obj.get("readStatus", False)),
                            "syncFullHistory": bool(setting_obj.get("syncFullHistory", False))
                        }
                    })
                return {"success": True, "instances": instances}
            return {"success": False, "instances": [], "status_code": resp.status_code}
        except Exception as e:
            return {"success": False, "instances": [], "error": str(e)}

    async def get_connection_state(self, instance_name: str) -> Dict[str, Any]:
        """Obtiene el estado de conexión de la instancia."""
        client = self._get_client()
        try:
            resp = await client.get(
                f"{self.base_url}/instance/connectionState/{instance_name}",
                headers=self.headers,
                timeout=10.0
            )
            if resp.status_code == 200:
                data = resp.json()
                state = data.get("instance", {}).get("state", "unknown")
                return {"success": True, "state": state, "raw": data}
            elif resp.status_code == 404:
                return {"success": False, "state": "not_created", "message": "Instancia no existe"}
            else:
                return {"success": False, "state": "unknown", "status_code": resp.status_code}
        except Exception as e:
            return {"success": False, "state": "error", "error": str(e)}

    async def create_instance(
        self,
        instance_name: str,
        reject_call: bool = False,
        msg_call: str = ""
    ) -> Dict[str, Any]:
        """Crea la instancia en Evolution API con Baileys y configuración anti-bloqueo/recursos."""
        payload = {
            "instanceName": instance_name,
            "token": self.api_key,
            "qrcode": True,
            "integration": "WHATSAPP-BAILEYS",
            "rejectCall": reject_call,
            "msgCall": msg_call,
            "groupsIgnore": True,
            "alwaysOnline": False,
            "readMessages": False,
            "readStatus": False,
            "syncFullHistory": False
        }
        client = self._get_client()
        try:
            resp = await client.post(
                f"{self.base_url}/instance/create",
                headers=self.headers,
                json=payload,
                timeout=20.0
            )
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
            return {"success": resp.status_code in [200, 201], "data": data}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def delete_instance(self, instance_name: str) -> Dict[str, Any]:
        """Elimina una instancia de Evolution API."""
        client = self._get_client()
        try:
            resp = await client.delete(
                f"{self.base_url}/instance/delete/{instance_name}",
                headers=self.headers,
                timeout=10.0
            )
            return {"success": resp.status_code in [200, 204]}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def get_settings(self, instance_name: str) -> Dict[str, Any]:
        """Obtiene la configuración actual de privacidad y anti-detección de una instancia."""
        client = self._get_client()
        try:
            resp = await client.get(
                f"{self.base_url}/settings/find/{instance_name}",
                headers=self.headers,
                timeout=10.0
            )
            if resp.status_code == 200:
                return {"success": True, "settings": resp.json()}
            return {"success": False, "error": resp.text}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def set_settings(self, instance_name: str, settings: Dict[str, Any] = None) -> Dict[str, Any]:
        """Aplica la configuración estricta de protección (groupsIgnore, alwaysOnline=false, etc.)."""
        if settings is None:
            settings = {
                "rejectCall": False,
                "msgCall": "",
                "groupsIgnore": True,
                "alwaysOnline": False,
                "readMessages": False,
                "readStatus": False,
                "syncFullHistory": False
            }
        client = self._get_client()
        try:
            resp = await client.post(
                f"{self.base_url}/settings/set/{instance_name}",
                headers=self.headers,
                json=settings,
                timeout=10.0
            )
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
            return {"success": resp.status_code in [200, 201], "data": data}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def get_proxy(self, instance_name: str) -> Dict[str, Any]:
        """Obtiene la configuración de Proxy ISP de una instancia."""
        client = self._get_client()
        try:
            resp = await client.get(
                f"{self.base_url}/proxy/find/{instance_name}",
                headers=self.headers,
                timeout=10.0
            )
            if resp.status_code == 200:
                return {"success": True, "proxy": resp.json()}
            return {"success": False, "error": resp.text}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def set_proxy(
        self,
        instance_name: str,
        enabled: bool = False,
        host: str = "",
        port: str = "",
        protocol: str = "http",
        username: str = "",
        password: str = ""
    ) -> Dict[str, Any]:
        """Configura o desactiva el Escudo Proxy ISP para la instancia. Si enabled=False, usa la IP del servidor."""
        payload = {
            "enabled": bool(enabled),
            "host": host.strip() if enabled else (host.strip() or "127.0.0.1"),
            "port": str(port).strip() if enabled else (str(port).strip() or "8080"),
            "protocol": protocol if protocol in ["http", "https", "socks4", "socks5"] else "http",
            "username": username.strip() if enabled else "",
            "password": password.strip() if enabled else ""
        }
        client = self._get_client()
        try:
            resp = await client.post(
                f"{self.base_url}/proxy/set/{instance_name}",
                headers=self.headers,
                json=payload,
                timeout=10.0
            )
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
            return {"success": resp.status_code in [200, 201], "data": data}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def get_qr_code(self, instance_name: str) -> Dict[str, Any]:
        """Solicita el código QR en Base64 para vincular WhatsApp."""
        client = self._get_client()
        try:
            resp = await client.get(
                f"{self.base_url}/instance/connect/{instance_name}",
                headers=self.headers,
                timeout=15.0
            )
            if resp.status_code == 200:
                data = resp.json()
                base64_code = data.get("base64") or data.get("qrcode", {}).get("base64")
                pairing_code = data.get("pairingCode")
                count = data.get("count", 0)
                return {
                    "success": True,
                    "base64": base64_code,
                    "pairingCode": pairing_code,
                    "count": count,
                    "raw": data
                }
            else:
                return {"success": False, "status_code": resp.status_code, "error": resp.text}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def logout_instance(self, instance_name: str) -> Dict[str, Any]:
        """Cierra la sesión de WhatsApp en la instancia."""
        client = self._get_client()
        try:
            resp = await client.delete(
                f"{self.base_url}/instance/logout/{instance_name}",
                headers=self.headers,
                timeout=10.0
            )
            return {"success": resp.status_code in [200, 204]}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def check_whatsapp_number(self, instance_name: str, phone: str) -> Dict[str, Any]:
        """Consulta en WhatsApp si el número existe y tiene cuenta activa."""
        payload = {"numbers": [phone]}
        client = self._get_client()
        try:
            resp = await client.post(
                f"{self.base_url}/chat/whatsappNumbers/{instance_name}",
                headers=self.headers,
                json=payload,
                timeout=10.0
            )
            if resp.status_code == 200:
                data = resp.json()
                if isinstance(data, list) and len(data) > 0:
                    exists = data[0].get("exists", False)
                    jid = data[0].get("jid", f"{phone}@s.whatsapp.net")
                    return {"success": True, "exists": exists, "jid": jid}
                return {"success": True, "exists": True}
            return {"success": False, "error": resp.text}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def send_text_message(self, instance_name: str, phone: str, message: str, delay_ms: int = 2000, quoted_message_id: Optional[str] = None) -> Dict[str, Any]:
        """Envía un mensaje de texto con simulación de delay y cita opcional (reply_to)."""
        payload: Dict[str, Any] = {
            "number": phone,
            "text": message,
            "delay": delay_ms,
            "linkPreview": True
        }
        if quoted_message_id and str(quoted_message_id).strip():
            clean_q = str(quoted_message_id).strip()
            if clean_q.startswith("in_"):
                clean_q = clean_q[3:]
            payload["quoted"] = {"key": {"id": clean_q}}
        client = self._get_client()
        try:
            resp = await client.post(
                f"{self.base_url}/message/sendText/{instance_name}",
                headers=self.headers,
                json=payload,
                timeout=25.0
            )
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
            return {"success": resp.status_code in [200, 201], "status_code": resp.status_code, "data": data}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def send_media_message(
        self, 
        instance_name: str, 
        phone: str, 
        media_url_or_base64: str, 
        mediatype: str, # image, video, document
        caption: str = "", 
        filename: str = "archivo",
        delay_ms: int = 2000
    ) -> Dict[str, Any]:
        """Envía imagen, video o documento (PDF) con caption."""
        clean_media = media_url_or_base64
        if clean_media.startswith("data:") and ";base64," in clean_media:
            clean_media = clean_media.split(";base64,")[1]

        payload = {
            "number": phone,
            "mediatype": mediatype,
            "media": clean_media,
            "caption": caption,
            "fileName": filename,
            "delay": delay_ms
        }
        client = self._get_client()
        try:
            resp = await client.post(
                f"{self.base_url}/message/sendMedia/{instance_name}",
                headers=self.headers,
                json=payload,
                timeout=35.0
            )
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
            return {"success": resp.status_code in [200, 201], "status_code": resp.status_code, "data": data}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def send_whatsapp_audio(self, instance_name: str, phone: str, audio_url_or_base64: str, delay_ms: int = 3500) -> Dict[str, Any]:
        """Envía nota de voz grabada nativa (PTT con ondas y micrófono azul)."""
        clean_audio = audio_url_or_base64
        if clean_audio.startswith("data:") and ";base64," in clean_audio:
            clean_audio = clean_audio.split(";base64,")[1]

        payload = {
            "number": phone,
            "audio": clean_audio,
            "delay": delay_ms,
            "encoding": True
        }
        client = self._get_client()
        try:
            resp = await client.post(
                f"{self.base_url}/message/sendWhatsAppAudio/{instance_name}",
                headers=self.headers,
                json=payload,
                timeout=30.0
            )
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
            return {"success": resp.status_code in [200, 201], "status_code": resp.status_code, "data": data}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def send_location(self, instance_name: str, phone: str, latitude: float, longitude: float, name: str, address: str) -> Dict[str, Any]:
        """Envía ubicación GPS del crematorio o punto de retiro."""
        payload = {
            "number": phone,
            "name": name,
            "address": address,
            "latitude": latitude,
            "longitude": longitude
        }
        client = self._get_client()
        try:
            resp = await client.post(
                f"{self.base_url}/message/sendLocation/{instance_name}",
                headers=self.headers,
                json=payload,
                timeout=20.0
            )
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
            return {"success": resp.status_code in [200, 201], "data": data}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def send_contact(self, instance_name: str, phone: str, contact_name: str, contact_phone: str, org: str = "") -> Dict[str, Any]:
        """Envía ficha de contacto vCard para que el cliente agende."""
        payload = {
            "number": phone,
            "contact": [
                {
                    "fullName": contact_name,
                    "wuid": contact_phone,
                    "phoneNumber": contact_phone,
                    "organization": org
                }
            ]
        }
        client = self._get_client()
        try:
            resp = await client.post(
                f"{self.base_url}/message/sendContact/{instance_name}",
                headers=self.headers,
                json=payload,
                timeout=20.0
            )
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
            return {"success": resp.status_code in [200, 201], "data": data}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def send_poll(self, instance_name: str, phone: str, name: str, values: List[str], selectable_count: int = 1) -> Dict[str, Any]:
        """Envía encuesta nativa interactiva de WhatsApp."""
        payload = {
            "number": phone,
            "name": name,
            "values": values,
            "selectableCount": selectable_count
        }
        client = self._get_client()
        try:
            resp = await client.post(
                f"{self.base_url}/message/sendPoll/{instance_name}",
                headers=self.headers,
                json=payload,
                timeout=20.0
            )
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
            return {"success": resp.status_code in [200, 201], "data": data}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def send_reaction(self, instance_name: str, remote_jid: str, message_id: str, emoji: str) -> Dict[str, Any]:
        """Reacciona a un mensaje recibido con un emoji."""
        payload = {
            "key": {
                "remoteJid": remote_jid,
                "fromMe": False,
                "id": message_id
            },
            "reaction": emoji
        }
        client = self._get_client()
        try:
            resp = await client.post(
                f"{self.base_url}/message/sendReaction/{instance_name}",
                headers=self.headers,
                json=payload,
                timeout=15.0
            )
            return {"success": resp.status_code in [200, 201]}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # --- Módulo de Grupos ---

    async def create_group(self, instance_name: str, subject: str, participants: List[str], description: str = "") -> Dict[str, Any]:
        """Crea un grupo de WhatsApp."""
        payload: Dict[str, Any] = {
            "subject": subject,
            "participants": participants or [],
        }
        if description:
            payload["description"] = description
        client = self._get_client()
        try:
            resp = await client.post(
                f"{self.base_url}/group/create/{instance_name}",
                headers=self.headers,
                json=payload,
                timeout=20.0
            )
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
            return {"success": resp.status_code in [200, 201], "status_code": resp.status_code, "data": data}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def update_group_setting(self, instance_name: str, group_jid: str, action: str = "announcement") -> Dict[str, Any]:
        """
        Configura permisos del grupo en WhatsApp:
        - 'announcement': Solo los administradores (el Bot) pueden enviar mensajes.
        - 'not_announcement': Todos los participantes pueden enviar mensajes.
        - 'locked': Solo los administradores pueden editar la info del grupo.
        - 'unlocked': Todos pueden editar la info del grupo.
        """
        client = self._get_client()
        try:
            resp = await client.post(
                f"{self.base_url}/group/updateSetting/{instance_name}?groupJid={group_jid}",
                headers=self.headers,
                json={"action": action},
                timeout=15.0
            )
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
            return {"success": resp.status_code in [200, 201], "status_code": resp.status_code, "data": data}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def get_group_invite_code(self, instance_name: str, group_jid: str) -> Dict[str, Any]:
        """Obtiene el enlace o código de invitación seguro del grupo."""
        client = self._get_client()
        try:
            resp = await client.get(
                f"{self.base_url}/group/inviteCode/{instance_name}?groupJid={group_jid}",
                headers=self.headers,
                timeout=15.0
            )
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
            if resp.status_code == 200 and isinstance(data, dict):
                code = data.get("inviteCode") or data.get("code")
                invite_url = data.get("inviteUrl") or (f"https://chat.whatsapp.com/{code}" if code else None)
                return {"success": True, "inviteCode": code, "inviteUrl": invite_url}
            return {"success": False, "error": data}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def revoke_group_invite_code(self, instance_name: str, group_jid: str) -> Dict[str, Any]:
        """Revoca el código de invitación actual del grupo y genera uno nuevo."""
        client = self._get_client()
        try:
            resp = await client.post(
                f"{self.base_url}/group/revokeInviteCode/{instance_name}?groupJid={group_jid}",
                headers=self.headers,
                timeout=15.0
            )
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
            return {"success": resp.status_code in [200, 201], "data": data}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def fetch_all_groups(self, instance_name: str, get_participants: bool = False) -> Dict[str, Any]:
        """Lista todos los grupos de WhatsApp en los que participa la instancia."""
        client = self._get_client()
        try:
            flag = "true" if get_participants else "false"
            resp = await client.get(
                f"{self.base_url}/group/fetchAllGroups/{instance_name}?getParticipants={flag}",
                headers=self.headers,
                timeout=20.0
            )
            if resp.status_code == 200:
                data = resp.json()
                return {"success": True, "groups": data if isinstance(data, list) else []}
            return {"success": False, "groups": [], "status_code": resp.status_code}
        except Exception as e:
            return {"success": False, "groups": [], "error": str(e)}

    async def get_group_participants(self, instance_name: str, group_jid: str) -> Dict[str, Any]:
        """Obtiene la lista en vivo de participantes y admins de un grupo de WhatsApp."""
        client = self._get_client()
        raw_participants: List[Dict[str, Any]] = []
        subject = ""
        try:
            resp = await client.get(
                f"{self.base_url}/group/findGroupInfos/{instance_name}?groupJid={group_jid}",
                headers=self.headers,
                timeout=15.0,
            )
            if resp.status_code == 200:
                info = resp.json()
                if isinstance(info, dict):
                    subject = info.get("subject") or ""
                    if isinstance(info.get("participants"), list):
                        raw_participants = info["participants"]
        except Exception:
            pass

        if not raw_participants:
            all_res = await self.fetch_all_groups(instance_name, get_participants=True)
            if all_res.get("success"):
                target = next(
                    (g for g in all_res.get("groups", []) if g.get("id") == group_jid or g.get("jid") == group_jid),
                    None,
                )
                if target:
                    subject = subject or target.get("subject") or ""
                    if isinstance(target.get("participants"), list):
                        raw_participants = target["participants"]
            elif not subject:
                return {"success": False, "participants": [], "error": all_res.get("error") or "No se pudo consultar el grupo"}

        normalized = []
        for p in raw_participants:
            if not isinstance(p, dict):
                continue
            raw_id = str(p.get("id") or p.get("jid") or "").strip()
            if not raw_id:
                continue
            is_lid = raw_id.endswith("@lid")
            # Buscar si Evolution API entrega el número real en phoneNumber / pn / jid alternativo
            alt_phone_raw = (
                p.get("phoneNumber")
                or p.get("pn")
                or (p.get("jid") if p.get("jid") and str(p.get("jid")).endswith("@s.whatsapp.net") else "")
                or (raw_id if not is_lid else "")
            )
            phone_part = str(alt_phone_raw).split("@")[0].split(":")[0]
            phone_digits = "".join(ch for ch in phone_part if ch.isdigit())
            lid_part = raw_id.split("@")[0].split(":")[0] if is_lid else ""
            admin_role = p.get("admin")  # 'superadmin' | 'admin' | None
            normalized.append({
                "id": raw_id,
                "phone": phone_digits,
                "lid": lid_part,
                "is_lid": is_lid and not bool(phone_digits),
                "admin": admin_role if admin_role in ("admin", "superadmin") else None,
                "name": str(p.get("name") or p.get("notify") or "").strip(),
            })

        return {"success": True, "subject": subject, "participants": normalized}

    async def update_group_participant(
        self,
        instance_name: str,
        group_jid: str,
        action: str,
        participants: List[str],
    ) -> Dict[str, Any]:
        """Agrega, elimina, promueve o degrada participantes ('add' | 'remove' | 'promote' | 'demote')."""
        if action not in ("add", "remove", "promote", "demote"):
            return {"success": False, "error": f"Acción inválida: {action}"}

        formatted = []
        for p in participants:
            val = str(p).strip()
            if not val:
                continue
            if "@" in val:
                formatted.append(val)
            else:
                clean = "".join(ch for ch in val if ch.isdigit())
                if clean:
                    formatted.append(f"{clean}@s.whatsapp.net")
        if not formatted:
            return {"success": False, "error": "Debes indicar al menos un número de teléfono válido."}

        client = self._get_client()
        url = f"{self.base_url}/group/updateParticipant/{instance_name}?groupJid={group_jid}"
        payload = {"action": action, "participants": formatted}
        try:
            resp = await client.post(url, json=payload, headers=self.headers, timeout=15.0)
            if resp.status_code in (404, 405):
                resp = await client.put(url, json=payload, headers=self.headers, timeout=15.0)
            data = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else resp.text
            if resp.status_code in (200, 201):
                return {"success": True, "data": data}
            err_msg = data.get("message") or data.get("error") if isinstance(data, dict) else str(data)
            return {"success": False, "status_code": resp.status_code, "error": err_msg or f"HTTP {resp.status_code}"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def set_webhook(self, instance_name: str, webhook_url: str, events: List[str] = None) -> Dict[str, Any]:
        """Registra el webhook en Evolution API para bidireccionalidad."""
        if events is None:
            events = ["MESSAGES_UPSERT", "CONNECTION_UPDATE", "MESSAGES_UPDATE"]
        payload = {
            "webhook": {
                "enabled": True,
                "url": webhook_url,
                "headers": {WEBHOOK_TOKEN_HEADER: build_webhook_token(self.api_key)},
                "webhookByEvents": False,
                "events": events
            }
        }
        client = self._get_client()
        try:
            resp = await client.post(
                f"{self.base_url}/webhook/set/{instance_name}",
                headers=self.headers,
                json=payload,
                timeout=15.0
            )
            return {"success": resp.status_code in [200, 201]}
        except Exception as e:
            return {"success": False, "error": str(e)}

    async def ensure_webhook_and_settings(self, instance_name: str, gateway_port: int = 8001) -> bool:
        """Garantiza automáticamente que una instancia de WhatsApp tenga su webhook y settings registrados."""
        clean = instance_name.strip()
        if not clean:
            return False
        import os
        gw_url = os.getenv("GATEWAY_INTERNAL_URL", f"http://host.docker.internal:{gateway_port}")
        webhook_url = f"{gw_url.rstrip('/')}/api/webhook/evolution"
        events = ["MESSAGES_UPSERT", "CONNECTION_UPDATE", "MESSAGES_UPDATE"]
        try:
            await self.set_webhook(clean, webhook_url, events)
            await self.set_settings(clean, {
                "rejectCall": False,
                "msgCall": "",
                "groupsIgnore": True,
                "alwaysOnline": False,
                "readMessages": False,
                "readStatus": False,
                "syncFullHistory": False
            })
            return True
        except Exception as e:
            print(f"[ENSURE-WEBHOOK] Error para '{clean}': {e}")
            return False
