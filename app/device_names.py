"""
Turns a browser's "User-Agent" text into a short device name, like "iPhone" or "Windows PC".

web_app.py saves this name with each save of the shared board, so people can
see which device shared it. The name is only a guess for display.
"""

# Checked in this order: the first match wins. iPhone and Android texts also
# contain words like "Mac OS" or "Linux", so they must come first.
DEVICE_NAMES_BY_USER_AGENT_WORD = [
    ("iPhone", "iPhone"),
    ("iPad", "iPad"),
    ("Android", "Android"),
    ("CrOS", "Chromebook"),
    ("Windows", "Windows PC"),
    ("Macintosh", "Mac"),
    ("Linux", "Linux PC"),
]
UNKNOWN_DEVICE_NAME = "Unknown device"
THIS_COMPUTER_NAME = "This computer"


def describe_device(user_agent: str) -> str:
    for word, device_name in DEVICE_NAMES_BY_USER_AGENT_WORD:
        if word in user_agent:
            return device_name
    return UNKNOWN_DEVICE_NAME
