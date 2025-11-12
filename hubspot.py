# hubspot.py

import json
import secrets
import base64
import asyncio
from fastapi import Request, HTTPException
from fastapi.responses import HTMLResponse
import httpx
import requests

from integrations.integration_item import IntegrationItem
from redis_client import add_key_value_redis, get_value_redis, delete_key_redis

# hubspot OAuth credentials
CLIENT_ID = "0e0519a9-20e4-40a6-b078-7c3578641e91"
CLIENT_SECRET = "96b249c0-a21e-4804-88eb-8cbf31a80d89"
REDIRECT_URI = "http://localhost:8000/integrations/hubspot/oauth2callback"

AUTH_URL = (
    f"https://app.hubspot.com/oauth/authorize"
    f"?client_id={CLIENT_ID}"
    f"&redirect_uri={REDIRECT_URI}"
    f"&scope=crm.objects.contacts.read%20crm.objects.deals.read%20crm.schemas.contacts.read"
)

TOKEN_URL = "https://api.hubapi.com/oauth/v1/token"

# Encode client_id and client_secret
encoded_client_id_secret = base64.b64encode(f"{CLIENT_ID}:{CLIENT_SECRET}".encode()).decode()


async def authorize_hubspot(user_id, org_id):
    """Step 1: Generate the hubspot authorization URL."""
    state_data = {
        "state": secrets.token_urlsafe(32),
        "user_id": user_id,
        "org_id": org_id,
    }
    encoded_state = json.dumps(state_data)
    await add_key_value_redis(f"hubspot_state:{org_id}:{user_id}", encoded_state, expire=600)

    return f"{AUTH_URL}&state={encoded_state}"


async def oauth2callback_hubspot(request: Request):
    """Step 2: Handle hubspot OAuth2 callback and exchange code for tokens."""
    if request.query_params.get("error"):
        raise HTTPException(status_code=400, detail=request.query_params.get("error"))

    code = request.query_params.get("code")
    encoded_state = request.query_params.get("state")
    state_data = json.loads(encoded_state)
    original_state = state_data.get("state")
    user_id = state_data.get("user_id")
    org_id = state_data.get("org_id")

    saved_state = await get_value_redis(f"hubspot_state:{org_id}:{user_id}")
    if not saved_state or original_state != json.loads(saved_state).get("state"):
        raise HTTPException(status_code=400, detail="State does not match.")

    async with httpx.AsyncClient() as client:
        response, _ = await asyncio.gather(
            client.post(
                TOKEN_URL,
                data={
                    "grant_type": "authorization_code",
                    "client_id": CLIENT_ID,
                    "client_secret": CLIENT_SECRET,
                    "redirect_uri": REDIRECT_URI,
                    "code": code,
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            ),
            delete_key_redis(f"hubspot_state:{org_id}:{user_id}"),
        )

    await add_key_value_redis(
        f"hubspot_credentials:{org_id}:{user_id}",
        json.dumps(response.json()),
        expire=600,
    )

    close_window_script = """
    <html>
        <script>window.close();</script>
    </html>
    """
    return HTMLResponse(content=close_window_script)


async def get_hubspot_credentials(user_id, org_id):
    """Step 3: Retrieve stored hubspot credentials."""
    credentials = await get_value_redis(f"hubspot_credentials:{org_id}:{user_id}")
    if not credentials:
        raise HTTPException(status_code=400, detail="No credentials found.")
    credentials = json.loads(credentials)
    await delete_key_redis(f"hubspot_credentials:{org_id}:{user_id}")
    return credentials


async def create_integration_item_metadata_object(response_json):
    """Step 4: Convert hubspot API response into IntegrationItem."""
    return IntegrationItem(
        id=response_json.get("id"),
        name=response_json.get("properties", {}).get("firstname", "Unknown")
        + " "
        + response_json.get("properties", {}).get("lastname", ""),
        type="Contact",
        creation_time=response_json.get("createdAt"),
        last_modified_time=response_json.get("updatedAt"),
    )


async def get_items_hubspot(credentials):
    """Step 5: Fetch items (like contacts) from hubspot."""
    credentials = json.loads(credentials)
    access_token = credentials.get("access_token")

    headers = {"Authorization": f"Bearer {access_token}"}
    url = "https://api.hubapi.com/crm/v3/objects/contacts"

    response = requests.get(url, headers=headers)
    if response.status_code != 200:
        raise HTTPException(status_code=400, detail="Failed to fetch hubspot contacts.")

    results = response.json().get("results", [])
    list_of_integration_item_metadata = []

    for contact in results:
        list_of_integration_item_metadata.append(
            await create_integration_item_metadata_object(contact)
        )

    print(f"list_of_integration_item_metadata: {list_of_integration_item_metadata}")
    return list_of_integration_item_metadata
