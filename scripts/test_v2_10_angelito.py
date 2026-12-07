import os
import requests
import json
from dotenv import load_dotenv

load_dotenv()

base = "http://localhost:8001"
headers_api = {"Authorization": f"Bearer {os.environ['VINZER_API_KEY']}"}
headers_adm = {"X-Evo-Admin-Key": os.environ["VINZER_ADMIN_KEY"]}

print("=== 1. Test GET /v1/templates (Catálogo V2.10) ===")
r_tpl = requests.get(f"{base}/v1/templates", headers=headers_api)
assert r_tpl.status_code == 200, f"Error {r_tpl.status_code}: {r_tpl.text}"
tpl_data = r_tpl.json()
set_ids = [s["set_id"] for s in tpl_data["template_sets"]]
print("Juegos disponibles:", set_ids)
assert "clasico_v1" in set_ids
assert "angelito_v1" in set_ids
print("✓ Catálogo de plantillas V2.10 verificado con éxito.")

print("\n=== 2. Test GET /v1/channels/active (Número para botón wa.me) ===")
r_chan = requests.get(f"{base}/v1/channels/active", headers=headers_api)
assert r_chan.status_code == 200, f"Error {r_chan.status_code}: {r_chan.text}"
chan_data = r_chan.json()
print("Canal activo:", chan_data)
assert chan_data["success"] is True
assert chan_data["state"] == "open"
assert chan_data["status"] == "connected"
assert "phone" in chan_data
print("✓ Canal activo para wa.me verificado con éxito (state='open' y status='connected').")

print("\n=== 3. Test POST /v1/templates/preview con El Angelito V1 (Asistente 'Moon' y espaciado) ===")
# Preview welcome con nombre Moon y validación de línea en blanco tras Total
r_prev_w = requests.post(f"{base}/v1/templates/preview", json={
    "template": "welcome",
    "template_set": "angelito_v1",
    "variables": {
        "family_name": "Constanza",
        "pet_name": "Duki",
        "tenant_name": "Crematorio Garritas",
        "summary_lines": ["Plan Despedida Íntima", "Ánfora de Cerámica Blanca", "Relicario Huellita"],
        "total": "$185.000",
        "tracking_url": "https://track.vinzer.cl/garritas/track/duki/tok_123",
        "support_phone": "+56 9 8239 5940"
    }
}, headers=headers_api)
assert r_prev_w.status_code == 200, f"Error {r_prev_w.status_code}: {r_prev_w.text}"
prev_w_text = r_prev_w.json()["rendered_text"]
print("--- Preview 'welcome' (Asistente por defecto Moon) ---\n" + prev_w_text)
assert "🕊️ Hola Constanza, soy Moon" in prev_w_text
assert "• Plan Despedida Íntima" in prev_w_text
assert "Total: $185.000\n\nTe avisaré por aquí" in prev_w_text
assert "+56 9 8239 5940" in prev_w_text
print("✓ Respaldo 'Moon' y línea en blanco tras 'Total' verificados.")

# Preview step_update
r_prev_s = requests.post(f"{base}/v1/templates/preview", json={
    "template": "step_update",
    "template_set": "angelito_v1",
    "variables": {
        "assistant_name": "Lucero",
        "family_name": "Constanza",
        "pet_name": "Duki",
        "tenant_name": "Crematorio Garritas",
        "step_name": "Horno Crematorio",
        "tracking_url": "https://track.vinzer.cl/garritas/track/duki/tok_123"
    }
}, headers=headers_api)
assert r_prev_s.status_code == 200
prev_s_text = r_prev_s.json()["rendered_text"]
print("\n--- Preview 'step_update' (El Angelito) ---\n" + prev_s_text)
assert "🕊️ Constanza, te cuento que Duki pasó a la etapa «Horno Crematorio»" in prev_s_text
assert "— Lucero, de Crematorio Garritas" in prev_s_text

# Preview finish
r_prev_f = requests.post(f"{base}/v1/templates/preview", json={
    "template": "finish",
    "template_set": "angelito_v1",
    "variables": {
        "assistant_name": "Lucero",
        "family_name": "Constanza",
        "pet_name": "Duki",
        "tenant_name": "Crematorio Garritas"
    }
}, headers=headers_api)
assert r_prev_f.status_code == 200
prev_f_text = r_prev_f.json()["rendered_text"]
print("\n--- Preview 'finish' (El Angelito) ---\n" + prev_f_text)
assert "el servicio de Duki llegó a su fase final" in prev_f_text

print("✓ Vistas previas de todas las claves de El Angelito verificadas.")

print("\n=== 4. Test POST /v1/contacts/{phone}/opt-in (Reactivación) ===")
r_optin = requests.post(f"{base}/v1/contacts/56912345678/opt-in", json={
    "account_code": "acc_53aacb6e0f413f0d",
    "reason": "family_activation",
    "inbound_message_id": "in_test_01"
}, headers=headers_api)
assert r_optin.status_code == 200, f"Error {r_optin.status_code}: {r_optin.text}"
print("Opt-In response:", r_optin.json())
assert r_optin.json()["status"] == "opted_in"
print("✓ Reactivación Opt-In para la cuenta de Vinzer Pet verificada.")

print("\n=== 5. Test POST /v1/sandbox/simulate-inbound (Mensaje Entrante) ===")
r_sim = requests.post(f"{base}/v1/sandbox/simulate-inbound", json={
    "from": "56912345678",
    "text": "Hola, soy Constanza. Registré a Duki con Crematorio Garritas. Código VZ-7K3M9",
    "push_name": "Constanza",
    "channel": "sandbox_wsp",
    "account_code": "acc_53aacb6e0f413f0d"
}, headers=headers_api)
assert r_sim.status_code == 200, f"Error {r_sim.status_code}: {r_sim.text}"
print("Simulated Inbound response:", r_sim.json())
assert r_sim.json()["event_type"] == "message.inbound"
assert "message_id" in r_sim.json()["data"]
sim_msg_id = r_sim.json()["data"]["message_id"]
print(f"✓ Simulación de mensaje entrante de la familia verificada (message_id en data: {sim_msg_id}).")

print("\n=== 6. Test POST /v1/messages con 'welcome' de El Angelito (Moon) y reply_to ===")
r_msg = requests.post(f"{base}/v1/messages", json={
    "account_code": "acc_53aacb6e0f413f0d",
    "to": "56912345678",
    "template": "welcome",
    "template_set": "angelito_v1",
    "reply_to": sim_msg_id,
    "send_now": True,
    "variables": {
        "assistant_name": "Moon",
        "family_name": "Constanza",
        "pet_name": "Duki",
        "summary_lines": ["Plan Despedida Íntima", "Ánfora de Cerámica Blanca"],
        "total": "$185.000",
        "tracking_url": "https://track.vinzer.cl/t/duki_live"
    },
    "metadata": {
        "order_id": "ord_duki_welcome_01",
        "notice_id": 9921
    }
}, headers=headers_api)
assert r_msg.status_code == 202, f"Error {r_msg.status_code}: {r_msg.text}"
msg_data = r_msg.json()
print("Mensaje encolado:", msg_data)
assert msg_data["status"] == "queued"
assert "message_id" in msg_data
print("✓ Mensaje de bienvenida de El Angelito con reply_to encolado con éxito (202 Accepted).")

print("\n=== 7. Test Bloqueante 1: Claves idénticas en clasico_v1 y 422 template_not_found ===")
# Verificar que clasico_v1 tiene las 6 claves
keys_req = ["welcome", "step_update", "finish", "code_invalid", "auto_reply", "opt_out_confirm"]
for k in keys_req:
    r_chk = requests.post(f"{base}/v1/templates/preview", json={
        "template": k,
        "template_set": "clasico_v1",
        "variables": {
            "pet_name": "Bobby",
            "step_name": "Horno",
            "support_phone": "+56 9 8239 5940",
            "tracking_url": "https://track.vinzer.cl/t/bobby"
        }
    }, headers=headers_api)
    assert r_chk.status_code == 200, f"Clave {k} falló en clasico_v1: {r_chk.text}"
    assert "char_count" in r_chk.json()
print("✓ Todas las 6 claves en clasico_v1 verificadas con éxito.")

# Probar clave inexistente -> 422 template_not_found
r_notfound = requests.post(f"{base}/v1/templates/preview", json={
    "template": "clave_fantasma_xyz",
    "template_set": "clasico_v1",
    "variables": {"pet_name": "Bobby"}
}, headers=headers_api)
assert r_notfound.status_code == 422, f"Esperado 422 pero fue {r_notfound.status_code}"
assert r_notfound.json().get("error_code") == "template_not_found"
print(f"✓ Rechazo de clave inexistente verificado (422 template_not_found): {r_notfound.json()}")

print("\n=== 8. Test Bloqueante 3: Variable {total} y {summary_lines} (con y sin total) ===")
# Preview sin total
r_no_tot = requests.post(f"{base}/v1/templates/preview", json={
    "template": "welcome",
    "template_set": "angelito_v1",
    "variables": {
        "assistant_name": "Lucero",
        "family_name": "Constanza",
        "pet_name": "Duki",
        "tenant_name": "Crematorio Garritas",
        "summary_lines": ["Plan Despedida Íntima"],
        "tracking_url": "https://track.vinzer.cl/t/duki_live"
    }
}, headers=headers_api)
assert r_no_tot.status_code == 200
t_no_tot = r_no_tot.json()["rendered_text"]
assert "Total:" not in t_no_tot
assert "{total}" not in t_no_tot
assert "None" not in t_no_tot
print("✓ Limpieza limpia sin variable total verificada:")
print(t_no_tot)

print("\n=== 9. Test Bloqueante 4: Opt-In requiere account_code (422) y previously_opted_out ===")
# Sin account_code -> 422
r_no_acc = requests.post(f"{base}/v1/contacts/56912345678/opt-in", json={
    "reason": "missing_account_test"
}, headers=headers_api)
assert r_no_acc.status_code == 422
assert r_no_acc.json().get("error_code") == "account_code_required"
print("✓ Rechazo de opt-in sin account_code verificado (422 account_code_required).")

# Con account_code -> 200 y previously_opted_out
r_acc_ok = requests.post(f"{base}/v1/contacts/56912345678/opt-in", json={
    "account_code": "acc_53aacb6e0f413f0d",
    "reason": "test_activation"
}, headers=headers_api)
assert r_acc_ok.status_code == 200
assert "previously_opted_out" in r_acc_ok.json()
assert r_acc_ok.json()["account_code"] == "acc_53aacb6e0f413f0d"
print("✓ Opt-In con account_code y previously_opted_out verificado:", r_acc_ok.json())

print("\n=======================================================")
print("TODAS LAS PRUEBAS V2.10 (EL ANGELITO) PASARON CON ÉXITO!")
print("=======================================================")
