
"""Send notifications to a Cisco WebEx room."""

import os
import requests
from dotenv import load_dotenv

load_dotenv()

WEBEX_API_URL = "https://webexapis.com/v1/messages"


def send_notification(message: str) -> bool:
    """Send a notification message to the WebEx room."""

    token = os.getenv("WEBEX_TOKEN")
    room_id = os.getenv("WEBEX_ROOM_ID")

    if not token or not room_id:
        print("[WebEx] Missing WEBEX_TOKEN or WEBEX_ROOM_ID.")
        return False

    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }

    payload = {
        "roomId": room_id,
        "markdown": message,
    }

    try:
        response = requests.post(
            WEBEX_API_URL,
            headers=headers,
            json=payload,
            timeout=15,
        )

        response.raise_for_status()

        print("[WebEx] Notification sent successfully!")
        return True

    except requests.exceptions.HTTPError as error:
        print(f"[WebEx] API error: {error}")
        return False

    except requests.exceptions.RequestException as error:
        print(f"[WebEx] Connection error: {error}")
        return False
