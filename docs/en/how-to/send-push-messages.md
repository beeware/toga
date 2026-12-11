# Sending push messages from your server

[`App.push`][toga.App.push] handles the app's side of push messages: registering with the platform, and receiving messages. Sending them is up to your own server. This guide covers what that server needs, with examples in Python. The same steps work in any language.

The server has three jobs:

1. Keep a list of the devices that have registered, and what each one wants to receive.
2. Choose which of those devices should get a message: all of them, or only some.
3. Send the message to each of those devices, through Apple Push Notification service (APNs) for iOS, or Firebase Cloud Messaging (FCM) for Android.

Your app also needs to be configured for push messages, as described in the notes of the [push messages reference](../reference/api/application/push.md).

## Get the keys

APNs and FCM only accept messages from a server that proves it's allowed to send to your app. You need a key for each platform:

- iOS: in your Apple developer account, under Certificates, Identifiers & Profiles, create a key with Apple Push Notifications service (APNs) enabled. Download its `.p8` file, and note the key's ID and your team ID. You also need your app's bundle ID.
- Android: in the Firebase console, open the project you created for your app's `google-services.json` file. Under Project settings > Service accounts, generate a new private key. This downloads a JSON file.

Anyone who has these files can send messages to your users. Keep them on your server. **Never include either file in your app.**

## Keep a list of devices

When the app registers, it sends its token to your server, along with the service the token is for, and anything the server needs to choose who gets each message. For example, an app that sends updates about a conference schedule might send the topics the user follows:

```python
import httpx
import toga
from toga.platform import current_platform


class MyApp(toga.App):
    ...

    async def on_running(self):
        token = await self.push.register()
        async with httpx.AsyncClient() as client:
            await client.post(
                "https://example.com/devices",
                json={
                    "service": "APNs" if current_platform == "iOS" else "FCM",
                    "token": token,
                    "topics": ["keynotes", "schedule-changes"],
                },
            )
```

This registers the app, then posts the token to the server. On iOS, Toga registers with APNs, and on Android, with FCM. Sending the service tells the server which one to send the device's messages through. The URL and the shape of the data are up to you; this example uses [httpx](https://www.python-httpx.org), which needs to be in your app's `requires`. Send the details again whenever they change, such as when the user follows another topic.

The server stores one record per token, in whatever database it uses. The app registers every time it starts, so the server sees the same token often. When it does, it updates the existing record rather than adding another one.

## Choose who gets a message

APNs sends a message to one device at a time, so the server chooses the devices from its own list. The examples in this guide do the same on Android, so both platforms work the same way.

To send a message to everyone, use every device. To send it to a subset, use only the devices that match. For example, with each device stored as an object with `service`, `token` and `topics` attributes:

```python
everyone = devices
keynote_followers = [device for device in devices if "keynotes" in device.topics]
```

## Send the message

### iOS

APNs requires HTTP/2, and a JSON Web Token (JWT) signed with your `.p8` key. This example uses [httpx](https://www.python-httpx.org) for HTTP/2, and [PyJWT](https://pyjwt.readthedocs.io) for the token:

```console
$ python -m pip install "httpx[http2]" "pyjwt[crypto]"
```

```python
import time

import httpx
import jwt

APNS_HOST = "https://api.sandbox.push.apple.com"
TEAM_ID = "ABCDE12345"
KEY_ID = "FGHIJ67890"
BUNDLE_ID = "com.example.myapp"

with open("AuthKey_FGHIJ67890.p8") as f:
    APNS_KEY = f.read()

apns = httpx.Client(http2=True)
apns_jwt = None
apns_jwt_time = 0


def apns_authorization():
    """The authorization header for APNs, with a JWT that's renewed every 40
    minutes."""
    global apns_jwt, apns_jwt_time
    if time.time() - apns_jwt_time > 40 * 60:
        apns_jwt_time = time.time()
        apns_jwt = jwt.encode(
            {"iss": TEAM_ID, "iat": int(apns_jwt_time)},
            APNS_KEY,
            algorithm="ES256",
            headers={"kid": KEY_ID},
        )
    return f"bearer {apns_jwt}"


def send_apns(token, title, body, data):
    """Send a message through APNs. Returns False if the token no longer
    works."""
    response = apns.post(
        f"{APNS_HOST}/3/device/{token}",
        headers={
            "authorization": apns_authorization(),
            "apns-topic": BUNDLE_ID,
            "apns-push-type": "alert",
        },
        json={"aps": {"alert": {"title": title, "body": body}}, **data},
    )
    return response.status_code != 410
```

`apns_authorization()` signs a new JWT every 40 minutes. APNs rejects a JWT that's more than an hour old, and also rejects new ones made more often than every 20 minutes, so the server can't sign a new one for every message. `send_apns()` posts the message to the device's token. The `aps` entry holds the notification, and the message's data goes beside it. A `410` status means the token no longer works, usually because the user deleted the app.

`APNS_HOST` depends on how the app was built. Use `https://api.sandbox.push.apple.com` for apps with the `development` entitlement, and `https://api.push.apple.com` for apps distributed through TestFlight or the App Store. A token from one doesn't work with the other; APNs answers with a `400` status and `BadDeviceToken`.

### Android

The [Firebase Admin SDK](https://firebase.google.com/docs/admin/setup) takes care of authorizing with your service account key. You need version 7.5.0 or later, which can send to the Firebase installation IDs that Toga uses as tokens on Android:

```console
$ python -m pip install "firebase-admin>=7.5.0"
```

```python
import firebase_admin
from firebase_admin import credentials, messaging

firebase_admin.initialize_app(credentials.Certificate("service-account.json"))


def send_fcm(fid, title, body, data):
    """Send a message through FCM. Returns False if the installation ID
    no longer works."""
    try:
        messaging.send(
            messaging.Message(
                fid=fid,
                notification=messaging.Notification(title=title, body=body),
                data=data,
            )
        )
    except messaging.UnregisteredError:
        return False
    return True
```

The installation ID goes in the message's `fid` field. `UnregisteredError` means the installation ID no longer works, usually because the user deleted the app.

### Putting it together

```python
def send(devices, title, body, data):
    for device in devices:
        if device.service == "APNs":
            works = send_apns(device.token, title, body, data)
        else:
            works = send_fcm(device.token, title, body, data)
        if not works:
            delete_device(device)


send(
    keynote_followers,
    "Keynote moved",
    "The keynote now starts at 10:00.",
    {"talk_id": "42"},
)
```

This sends the message to each device in turn, using the function for its service. `delete_device()` stands for removing the device from your server's list, so it isn't sent any more messages. When the message reaches the app, [`App.on_push()`][toga.App.on_push] receives it with `message.data` set to `{"talk_id": "42"}`.

## Notes

- FCM requires every value in a message's data to be a string. Use strings on iOS as well, so `message.data` is the same on both platforms.
- APNs and FCM limit a message, including its data, to 4096 bytes. To send more than that, send an ID in the data, and have the app fetch the rest from your server.
- These examples only handle tokens that no longer work. A real server also needs to handle other errors, such as network failures and rate limits, usually by trying again later.
