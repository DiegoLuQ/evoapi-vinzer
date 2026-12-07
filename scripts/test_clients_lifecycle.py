import urllib.request
import json

def req(url, data=None, headers=None, method='GET'):
    h = headers or {}
    body = json.dumps(data).encode('utf-8') if data else None
    if body:
        h['Content-Type'] = 'application/json'
    r = urllib.request.Request(url, data=body, headers=h, method=method)
    try:
        with urllib.request.urlopen(r) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())

print('1. Testing GET /api/ui/clients...')
status, clients = req('http://localhost:8001/api/ui/clients')
print('Status:', status, 'Total clients in DB:', len(clients))
vinzer = clients[0]
print('Seeded Vinzer client_code:', vinzer['client_code'], 'category:', vinzer['category'])

print('\n2. Testing POST /api/ui/clients (Creating new platform in DB)...')
new_client_payload = {
    'name': 'Clínica Veterinaria Los Alerces',
    'category': 'veterinarias',
    'assigned_channel': 'vet_alerces_instance',
    'assigned_number': '+56977889900',
    'webhook_url': 'http://localhost:8000/api/vet/webhook'
}
status, created = req('http://localhost:8001/api/ui/clients', data=new_client_payload, method='POST')
print('Status:', status, 'Created client:', created['client']['client_code'])
new_code = created['client']['client_code']
new_api_key = created['client']['api_key']
print('Generated new API Key:', new_api_key)

print('\n3. Testing request with NEW client API Key...')
preview_payload = {
    'template': 'step_update',
    'variables': {
        'client_name': 'Carlos',
        'pet_name': 'Max',
        'step_name': 'Control Veterinario',
        'tracking_url': 'https://app.vinzer.cl/t/123'
    }
}
status, prev_resp = req(
    'http://localhost:8001/v1/templates/preview',
    data=preview_payload,
    headers={'Authorization': f'Bearer {new_api_key}'},
    method='POST'
)
print('Status with new client API Key:', status, 'Rendered text snippet:', prev_resp.get('rendered_text', '')[:40])

print('\n4. Testing suspending client via PATCH /v1/system/clients/{code}/status...')
admin_key = vinzer['admin_key']
status, susp_resp = req(
    f'http://localhost:8001/v1/system/clients/{new_code}/status',
    data={'status': 'suspended'},
    headers={'X-Evo-Admin-Key': admin_key},
    method='PATCH'
)
print('Status change response:', status, susp_resp)

print('\n5. Testing request while suspended (expecting 403 client_suspended)...')
status, blocked_resp = req(
    'http://localhost:8001/v1/templates/preview',
    data=preview_payload,
    headers={'Authorization': f'Bearer {new_api_key}'},
    method='POST'
)
print('Status while suspended:', status, 'Response:', blocked_resp)
assert status == 403, "Debe ser 403 Forbidden cuando está suspendido"

print('\n6. Testing reactivating client...')
status, react_resp = req(
    f'http://localhost:8001/v1/system/clients/{new_code}/status',
    data={'status': 'active'},
    headers={'X-Evo-Admin-Key': admin_key},
    method='PATCH'
)
print('Status change response:', status, react_resp)

status, ok_resp = req(
    'http://localhost:8001/v1/templates/preview',
    data=preview_payload,
    headers={'Authorization': f'Bearer {new_api_key}'},
    method='POST'
)
print('Status after reactivation:', status, 'Success!')
assert status == 200, "Debe ser 200 OK tras reactivación"

print('\n>>> TODOS LOS TESTS DE PLATAFORMAS Y API KEYS EN BD PASARON EXITOSAMENTE <<<')
