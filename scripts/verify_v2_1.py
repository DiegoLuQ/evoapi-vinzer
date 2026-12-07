import os
import hmac
import hashlib
import time
import requests
import json
from dotenv import load_dotenv

load_dotenv(override=True)

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8001")
API_KEY = os.getenv("VINZER_API_KEY", "")
ADMIN_KEY = os.getenv("VINZER_ADMIN_KEY", "")
HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json"
}

WEBHOOK_HEADERS = {
    "X-Evo-Webhook-Token": hmac.new(
        os.environ["EVOLUTION_API_KEY"].encode(), b"evolution-webhook", hashlib.sha256
    ).hexdigest()
}

def run_tests():
    print("--- 1. Test Auth & Health ---")
    r_no_auth = requests.get(f"{BASE_URL}/v1/health")
    assert r_no_auth.status_code == 401, f"Expected 401, got {r_no_auth.status_code}"
    print("✓ Auth check passed (401 without Bearer)")

    r_health = requests.get(f"{BASE_URL}/v1/health", headers=HEADERS)
    assert r_health.status_code == 200, f"Expected 200, got {r_health.status_code}: {r_health.text}"
    health_data = r_health.json()
    assert health_data.get("status") == "ok"
    print(f"✓ Health check passed: {health_data}")

    print("\n--- 2. Test Create Account with V2.3 fields ---")
    acc_payload = {
        "external_ref": "ext_tenant_v21_99",
        "tenant_name": "Crematorio Test V2.3",
        "channel_mode": "shared_pro",
        "channel_name": "vinzer_pro_shared",
        "tenant_phone": "56988887777",
        "fallback_to_shared": True
    }
    r_acc = requests.post(f"{BASE_URL}/v1/accounts", headers=HEADERS, json=acc_payload)
    assert r_acc.status_code in [200, 201], f"Create account failed: {r_acc.text}"
    acc_data = r_acc.json()["account"]
    acc_code = acc_data["account_code"]
    assert acc_data["fallback_to_shared"] is True
    print(f"✓ Account created/upserted: {acc_code} (fallback_to_shared: {acc_data['fallback_to_shared']})")

    print("\n--- 3. Test PATCH Account Suspend & 423 account_suspended ---")
    r_patch = requests.patch(
        f"{BASE_URL}/v1/accounts/{acc_code}",
        headers=HEADERS,
        json={"status": "suspended"}
    )
    assert r_patch.status_code == 200, f"Patch failed: {r_patch.text}"
    assert r_patch.json()["account"]["status"] == "suspended"
    print("✓ Account status set to suspended")

    r_msg_susp = requests.post(
        f"{BASE_URL}/v1/messages",
        headers=HEADERS,
        json={"account_code": acc_code, "to": "56912345678", "message": "Hola prueba"}
    )
    assert r_msg_susp.status_code == 423
    assert r_msg_susp.json().get("error_code") == "account_suspended"
    print("✓ Rejection on suspended account verified (423 account_suspended)")

    print("\n--- 4. Test PATCH Account Reactivate ---")
    r_reactivate = requests.patch(
        f"{BASE_URL}/v1/accounts/{acc_code}",
        headers=HEADERS,
        json={"status": "active"}
    )
    assert r_reactivate.status_code == 200
    assert r_reactivate.json()["account"]["status"] == "active"
    print("✓ Account reactivated to active")

    print("\n--- 5. Test Strict Phone Format (11 digits 569XXXXXXXX) ---")
    for bad in ["569123", "+56912345678", "56812345678", "569123456789"]:
        r_bad = requests.post(
            f"{BASE_URL}/v1/messages",
            headers=HEADERS,
            json={"account_code": acc_code, "to": bad, "message": "Hola"}
        )
        assert r_bad.status_code == 422
        assert r_bad.json().get("error_code") == "invalid_number"
    print("✓ Strict phone format validation passed (422 invalid_number)")

    print("\n--- 6. Test Freeform text on shared_pro (template_required_in_shared_pro) ---")
    r_free_pro = requests.post(
        f"{BASE_URL}/v1/messages",
        headers=HEADERS,
        json={"account_code": acc_code, "to": "56999990001", "message": "Texto libre no permitido en PRO"}
    )
    assert r_free_pro.status_code == 422
    assert r_free_pro.json().get("error_code") == "template_required"
    print("✓ Plan PRO template policy verified (422 template_required)")

    print("\n--- 7. Test Message with Sober step_update Template ---")
    tmpl_payload = {
        "account_code": acc_code,
        "to": "56999990001",
        "template": "step_update",
        "variables": {
            "client_name": "Constanza",
            "tenant_name": "Crematorio San Roque",
            "pet_name": "Bobby",
            "step_name": "Traslado y Recogida",
            "tracking_url": "https://track.vinzer.cl/t/abc123"
        },
        "include_opt_out_footer": True,
        "metadata": {
            "order_id": "ord_8841",
            "step_code": "step_pickup",
            "send_now": True
        }
    }
    r_tmpl = requests.post(f"{BASE_URL}/v1/messages", headers=HEADERS, json=tmpl_payload)
    assert r_tmpl.status_code == 202, f"Expected 202, got {r_tmpl.status_code}: {r_tmpl.text}"
    tmpl_data = r_tmpl.json()
    assert tmpl_data.get("status") == "queued"
    print(f"✓ Message queued successfully (202): {tmpl_data['message_id']}")

    print("\n--- 8. Test Account Stats (with inbound & deferred) ---")
    r_stats = requests.get(f"{BASE_URL}/v1/accounts/{acc_code}/stats", headers=HEADERS)
    assert r_stats.status_code == 200
    stats = r_stats.json()["stats"]
    assert "deferred" in stats and "inbound" in stats
    print(f"✓ Stats verified: {stats}")

    print("\n--- 9. Test Channel State ---")
    r_chan = requests.get(f"{BASE_URL}/v1/accounts/{acc_code}/channel", headers=HEADERS)
    assert r_chan.status_code == 200
    print(f"✓ Channel info verified: status={r_chan.json().get('status')}")

    print("\n--- 10. Test Inbound wa.me Subscription Code ---")
    inbound_wame_payload = {
        "event": "messages.upsert",
        "instance": "sandbox_wsp",
        "data": {
            "key": {"remoteJid": "56987654321@s.whatsapp.net", "fromMe": False, "id": "WAME_MSG_TEST_002"},
            "message": {"conversation": "Hola, quiero recibir notificaciones de seguimiento. Código: AB12CD, para mi mascota Duki"}
        }
    }
    r_wame = requests.post(f"{BASE_URL}/api/webhook/evolution", headers=WEBHOOK_HEADERS, json=inbound_wame_payload)
    assert r_wame.status_code == 200
    wame_res = r_wame.json()
    assert wame_res.get("action") == "contact_subscribed"
    assert wame_res.get("subscription_code") == "AB12CD"
    print(f"✓ wa.me Subscription detected: code={wame_res.get('subscription_code')}")

    print("\n--- 11. Test False Positive Protection ('no más que agradecerles') ---")
    fp_payload = {
        "event": "messages.upsert",
        "instance": "sandbox_wsp",
        "data": {
            "key": {"remoteJid": "56987654321@s.whatsapp.net", "fromMe": False, "id": "FP_MSG_TEST_001"},
            "message": {"conversation": "no más que agradecerles por todo"}
        }
    }
    r_fp = requests.post(f"{BASE_URL}/api/webhook/evolution", headers=WEBHOOK_HEADERS, json=fp_payload)
    assert r_fp.status_code == 200
    assert r_fp.json().get("action") != "contact_opted_out", "False positive triggered opt-out!"
    print("✓ False positive protection verified ('no más que agradecerles' did NOT opt-out)")

    print("\n--- 12. Test Final Phase 'is_final: true' & Reopen by Account ---")
    dynamic_order_id = f"ord_duki_final_{int(time.time())}"
    final_payload = {
        "account_code": acc_code,
        "to": "56987654321",
        "template": "step_update",
        "variables": {
            "client_name": "Constanza",
            "tenant_name": "Crematorio San Roque",
            "pet_name": "Duki",
            "step_name": "Entrega de Cenizas",
            "tracking_url": "https://track.vinzer.cl/t/final_01"
        },
        "metadata": {
            "order_id": dynamic_order_id,
            "is_final": True,
            "send_now": True
        }
    }
    r_final = requests.post(f"{BASE_URL}/v1/messages", headers=HEADERS, json=final_payload)
    assert r_final.status_code == 202
    print(f"✓ Final step 'is_final: true' queued (202): {r_final.json()['message_id']}")

    r_blocked = requests.post(
        f"{BASE_URL}/v1/messages",
        headers=HEADERS,
        json={
            "account_code": acc_code,
            "to": "56987654321",
            "template": "step_update",
            "variables": {
                "client_name": "Constanza",
                "tenant_name": "Crematorio San Roque",
                "pet_name": "Duki",
                "step_name": "Extra",
                "tracking_url": "https://track.vinzer.cl/t/final_01"
            },
            "metadata": {"order_id": dynamic_order_id}
        }
    )
    assert r_blocked.status_code == 409
    assert r_blocked.json().get("error_code") == "order_completed"
    print("✓ Rejection verified (409 order_completed)")

    r_reopen = requests.delete(f"{BASE_URL}/v1/accounts/{acc_code}/orders/{dynamic_order_id}/completion", headers=HEADERS)
    assert r_reopen.status_code == 200, f"Reopen failed: {r_reopen.text}"
    assert r_reopen.json().get("status") == "reopened"
    print(f"✓ Order reopened via DELETE /v1/accounts/{acc_code}/orders/{dynamic_order_id}/completion")

    r_after = requests.post(
        f"{BASE_URL}/v1/messages",
        headers=HEADERS,
        json={
            "account_code": acc_code,
            "to": "56987654321",
            "template": "step_update",
            "variables": {
                "client_name": "Constanza",
                "tenant_name": "Crematorio San Roque",
                "pet_name": "Duki",
                "step_name": "Paso Corregido",
                "tracking_url": "https://track.vinzer.cl/t/final_01"
            },
            "metadata": {"order_id": dynamic_order_id, "send_now": True}
        }
    )
    assert r_after.status_code == 202
    print("✓ Message accepted after reopening (202)")

    print("\n--- 13. Test ULTRA Fallback Forces step_update Template ---")
    r_ultra_acc = requests.post(
        f"{BASE_URL}/v1/accounts",
        headers=HEADERS,
        json={
            "external_ref": "ext_ultra_fb_test",
            "tenant_name": "Crematorio Ultra Fallback",
            "channel_mode": "dedicated_ultra",
            "channel_name": "nonexistent_disconnected_chip",
            "fallback_to_shared": True
        }
    )
    assert r_ultra_acc.status_code in [200, 201]
    ultra_code = r_ultra_acc.json()["account"]["account_code"]
    r_fb_msg = requests.post(
        f"{BASE_URL}/v1/messages",
        headers=HEADERS,
        json={
            "account_code": ultra_code,
            "to": "56987654321",
            "message": "Texto libre del operador ULTRA que NO debe salir por PRO",
            "variables": {
                "pet_name": "Max",
                "step_name": "Ingreso",
                "tracking_url": "https://track.vinzer.cl/t/max"
            },
            "metadata": {"order_id": "ord_ultra_fb_1", "send_now": True}
        }
    )
    assert r_fb_msg.status_code == 202, f"Fallback failed: {r_fb_msg.text}"
    fb_res = r_fb_msg.json()
    assert fb_res["channel_used"] == "shared_pro"
    r_check_msg = requests.get(f"{BASE_URL}/v1/messages/{fb_res['message_id']}", headers=HEADERS)
    assert r_check_msg.json()["message"]["template_name"] == "step_update"
    print("✓ ULTRA->PRO fallback verified: channel_used='shared_pro', forced template='step_update'")

    print("\n--- 14. Test Events Recovery Endpoint GET /v1/events with Cursor ---")
    r_events = requests.get(f"{BASE_URL}/v1/events?limit=2", headers=HEADERS)
    assert r_events.status_code == 200
    ev_data = r_events.json()
    assert ev_data["count"] >= 1
    assert "next_cursor" in ev_data and "has_more" in ev_data
    if ev_data["next_cursor"]:
        r_ev2 = requests.get(f"{BASE_URL}/v1/events?limit=2&cursor={ev_data['next_cursor']}", headers=HEADERS)
        assert r_ev2.status_code == 200
    print(f"✓ Events recovery cursor pagination verified: count={ev_data['count']}, has_more={ev_data['has_more']}")

    print("\n--- 15. Test Sandbox Mode + {event_time} Auto-Extract ---")
    sb_phone = f"5699{int(time.time())%10000000:07d}"
    sb_headers = dict(HEADERS)
    sb_headers["X-Sandbox-Mode"] = "true"
    r_sb = requests.post(
        f"{BASE_URL}/v1/messages",
        headers=sb_headers,
        json={
            "account_code": acc_code,
            "to": sb_phone,
            "template": "step_update",
            "variables": {
                "pet_name": "Luna",
                "step_name": "Horno",
                "tracking_url": "https://track.vinzer.cl/t/luna"
            },
            "metadata": {
                "order_id": "ord_sb_1",
                "event_at": "2026-11-23T23:15:00-03:00",
                "send_now": True
            }
        }
    )
    assert r_sb.status_code == 202
    sb_json = r_sb.json()
    assert sb_json.get("sandbox") is True
    r_sb_get = requests.get(f"{BASE_URL}/v1/messages/{sb_json['message_id']}", headers=HEADERS)
    assert "23:15 hrs)" in r_sb_get.json()["message"]["rendered_text"]
    print(f"✓ Sandbox mode & automatic {{event_time}} verified: {r_sb_get.json()['message']['rendered_text']}")

    print("\n--- 16. Test Sandbox Inbound & 409 contact_opted_out ---")
    r_inb = requests.post(
        f"{BASE_URL}/v1/sandbox/simulate-inbound",
        headers=HEADERS,
        json={"phone": sb_phone, "text": "BAJA"}
    )
    assert r_inb.status_code == 200
    assert r_inb.json().get("action") == "contact_opted_out"

    r_409_opt = requests.post(
        f"{BASE_URL}/v1/messages",
        headers=sb_headers,
        json={
            "account_code": acc_code,
            "to": sb_phone,
            "template": "step_update",
            "variables": {
                "pet_name": "Luna",
                "step_name": "Enfriamiento",
                "tracking_url": "https://track.vinzer.cl/t/luna"
            },
            "metadata": {"order_id": "ord_sb_1", "send_now": True}
        }
    )
    assert r_409_opt.status_code == 409
    assert r_409_opt.json().get("error_code") == "contact_opted_out"
    print("✓ Immediate 409 contact_opted_out verified after BAJA")

    print("\n--- 16B. Test Sandbox Quoted Inbound Routing ---")
    r_quoted = requests.post(
        f"{BASE_URL}/v1/sandbox/simulate-inbound",
        headers=HEADERS,
        json={"phone": sb_phone, "text": "Gracias!", "quoted_message_id": sb_json["message_id"]}
    )
    assert r_quoted.status_code == 200
    assert r_quoted.json()["routing"]["routing"] == "quoted"
    print("✓ Sandbox quoted inbound routing verified")

    print("\n--- 17. Test SuperAdmin Shared Channel Failover Switch ---")
    # Verificar que la API_KEY normal NO puede ejecutar switch de SuperAdmin (403)
    r_forbidden = requests.post(
        f"{BASE_URL}/v1/admin/shared-channel/switch",
        headers=HEADERS,
        json={"target_instance": "vinzer_pro_backup"}
    )
    assert r_forbidden.status_code == 403

    admin_headers = {
        "X-Evo-Admin-Key": ADMIN_KEY,
        "Content-Type": "application/json"
    }
    r_sw1 = requests.post(
        f"{BASE_URL}/v1/admin/shared-channel/switch",
        headers=admin_headers,
        json={"target_instance": "vinzer_pro_backup"}
    )
    assert r_sw1.status_code == 200
    assert r_sw1.json().get("active_shared_channel") == "vinzer_pro_backup"
    r_sw2 = requests.post(
        f"{BASE_URL}/v1/admin/shared-channel/switch",
        headers=admin_headers,
        json={"target_instance": "sandbox_wsp"}
    )
    assert r_sw2.status_code == 200
    print("✓ SuperAdmin hot-standby shared channel switch verified")

    print("\n--- 18. Test Ley 21.719 Data Deletion via POST body (Admin Key + Hash Suppression Preserved) ---")
    r_del_contact = requests.post(
        f"{BASE_URL}/v1/contacts/delete-data",
        headers=admin_headers,
        json={"phone": "56900001111"}
    )
    assert r_del_contact.status_code == 200
    assert r_del_contact.json().get("suppression_list_preserved") is True

    # Verificar que la baja se mantiene tras borrar los datos del contacto (lista de supresión con hash)
    r_still_opt_out = requests.post(
        f"{BASE_URL}/v1/messages",
        headers=sb_headers,
        json={
            "account_code": acc_code,
            "to": "56900001111",
            "template": "step_update",
            "variables": {"pet_name": "Luna", "step_name": "Extra", "tracking_url": "https://track.vinzer.cl/t/luna"},
            "send_now": True,
            "metadata": {"order_id": "ord_sb_2"}
        }
    )
    assert r_still_opt_out.status_code == 409
    assert r_still_opt_out.json().get("error_code") == "contact_opted_out"

    r_del_acc = requests.delete(f"{BASE_URL}/v1/accounts/{ultra_code}", headers=admin_headers)
    assert r_del_acc.status_code == 200
    print("✓ Ley 21.719 POST deletion (X-Evo-Admin-Key) & suppression list preservation verified")

    print("\n--- 19. Test V2.9.1 Preview Endpoint + Idempotency Conflict + Metadata Preservation ---")
    r_prev = requests.post(
        f"{BASE_URL}/v1/templates/preview",
        headers=HEADERS,
        json={
            "template": "step_update",
            "account_code": acc_code,
            "variables": {
                "pet_name": "Duki",
                "step_name": "Horno Crematorio",
                "tracking_url": "https://track.vinzer.cl/san-roque/track/duki/ab12cd34"
            },
            "event_at": "2020-11-20T23:15:00-03:00",
            "timezone": "America/Santiago",
            "include_opt_out_footer": True
        }
    )
    assert r_prev.status_code == 200, f"Preview failed: {r_prev.text}"
    assert "(20-nov 23:15 hrs)" in r_prev.json()["rendered_text"]
    print("✓ Template preview with cross-day date ('20-nov 23:15 hrs') verified")

    idem_headers = dict(sb_headers)
    idem_headers["Idempotency-Key"] = f"idem_v291_{int(time.time())}"
    r_id1 = requests.post(
        f"{BASE_URL}/v1/messages",
        headers=idem_headers,
        json={
            "account_code": acc_code,
            "to": "56900002222",
            "template": "step_update",
            "variables": {"pet_name": "Toby", "step_name": "Ingreso", "tracking_url": "https://track.vinzer.cl/san-roque/track/toby/xyz987"},
            "send_now": True,
            "metadata": {"order_id": "ord_idem_1", "notice_id": 5531, "event_at": "2026-11-24T16:30:00-03:00"}
        }
    )
    assert r_id1.status_code == 202
    assert r_id1.json()["metadata"].get("notice_id") == 5531

    # Misma clave + distinto payload -> 422 idempotency_conflict
    r_id_conflict = requests.post(
        f"{BASE_URL}/v1/messages",
        headers=idem_headers,
        json={
            "account_code": acc_code,
            "to": "56900002222",
            "template": "step_update",
            "variables": {"pet_name": "Toby", "step_name": "Horno", "tracking_url": "https://track.vinzer.cl/san-roque/track/toby/xyz987"},
            "send_now": True,
            "metadata": {"order_id": "ord_idem_1", "notice_id": 5531}
        }
    )
    assert r_id_conflict.status_code == 422
    assert r_id_conflict.json().get("error_code") == "idempotency_conflict"
    print("✓ Idempotency conflict (422) & full metadata preservation (notice_id=5531) verified")

    print("\n==========================================")
    print("ALL 20 INTEGRATION TESTS PASSED SUCCESSFULLY!")
    print("==========================================")

if __name__ == "__main__":
    run_tests()
