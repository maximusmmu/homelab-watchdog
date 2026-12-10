"""The words of every alert, kept in one file so they are easy to find, read
and change.

Every alert answers three questions for someone who is not a security
specialist:
    what_happened   the facts, in plain words
    why_it_matters  why anyone would care
    what_to_do      a concrete next step

detect.py decides *when* to raise an alert; this file decides *what it says*.
Each function returns the alert's text fields, ready to store.
"""


def port_scan(source, port_count, seconds):
    return {
        "kind": "port_scan",
        "severity": "High",
        "title": f"Port scan from {source}",
        "what_happened": (
            f"One host tried {port_count} different ports on this machine "
            f"in {seconds} seconds."
        ),
        "why_it_matters": (
            "That is how an attacker maps a machine before picking a target — "
            "they are looking for a service to attack."
        ),
        "what_to_do": (
            "Check whether you started this scan yourself. If not, and this "
            "address is unfamiliar, consider blocking it at your firewall."
        ),
    }


def new_device(address):
    return {
        "kind": "new_device",
        "severity": "Medium",
        "title": f"New device on your network: {address}",
        "what_happened": (
            f"A device this machine has never seen before, at {address}, "
            "connected on your home network."
        ),
        "why_it_matters": (
            "Usually it is something harmless: a guest's phone, a new gadget, or "
            "one of your devices that was given a new address. But an unfamiliar "
            "device can also be someone using your network without permission."
        ),
        "what_to_do": (
            "If you recognise it, give it a name in the Your network tab. If you "
            "don't, find it in your router's list of connected devices, and change "
            "your Wi-Fi password if you can't account for it."
        ),
    }
