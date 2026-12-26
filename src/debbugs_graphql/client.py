import base64
import binascii
import json
from typing import Any
from xml.etree import ElementTree as ET

import jinja2
import requests
from pydantic import ValidationError

from . import types

_SOAP = "{http://schemas.xmlsoap.org/soap/envelope/}"
_XSI = "{http://www.w3.org/2001/XMLSchema-instance}"
_REQUEST_TIMEOUT = 15
_MAX_BUG_NUMBER = 2**31 - 1
_LIST_FIELDS = {"fixed_versions", "found_versions", "tags", "fixed_date", "found_date"}
_REQUIRED_TEXT_FIELDS = {
    "done",
    "location",
    "msgid",
    "originator",
    "package",
    "pending",
    "severity",
    "source",
    "subject",
}

_STATUS_REQUEST = jinja2.Environment(autoescape=True).from_string("""\
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    soapenc:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"
    xmlns:xsd="http://www.w3.org/2001/XMLSchema"
    xmlns:ns3="urn:Debbugs/SOAP/TYPES"
    xmlns:ns1="urn:Debbugs/SOAP"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:soapenc="http://schemas.xmlsoap.org/soap/encoding/"
>
<soap:Body>
<ns1:get_status>
<ns1:bugs xsi:type="soapenc:Array" soapenc:arrayType="xsd:int[{{ bugnumbers | length }}]">
{% for bugnumber in bugnumbers %}
<ns1:bugs xsi:type="xsd:int">{{ bugnumber }}</ns1:bugs>
{%- endfor %}
</ns1:bugs>
</ns1:get_status>
</soap:Body>
</soap:Envelope>
""")


class DebbugsError(Exception):
    """An error while requesting status from the Debbugs SOAP service."""


class BugNotFoundError(DebbugsError):
    """The Debbugs SOAP service did not return a requested bug."""


def _is_nil(element: ET.Element) -> bool:
    return element.get(f"{_XSI}nil") in ("true", "1")


def _text(element: ET.Element) -> str | None:
    """Return element text, decoding the base64 Debbugs uses for non-ASCII strings."""
    xsi_type = element.get(f"{_XSI}type", "").rsplit(":", 1)[-1]
    if xsi_type == "base64Binary" and element.text:
        compact = "".join(element.text.split())
        return base64.b64decode(compact, validate=True).decode(
            "utf-8", errors="replace"
        )
    return element.text


def _map_items(status_response: ET.Element) -> list[ET.Element]:
    """Return the status map items, rejecting any other content in the map."""
    items = []
    for status_map in status_response:
        content = [status_map.text, *(item.tail for item in status_map)]
        if any(text and text.strip() for text in content) or any(
            item.tag.rsplit("}", 1)[-1] != "item" for item in status_map
        ):
            raise DebbugsError("Debbugs returned an invalid SOAP status map")
        items.extend(status_map)
    return items


def _decode_status(element: ET.Element) -> types.Status:
    fields: dict[str, Any] = {}
    extra: dict[str, str | None] = {}
    for field in element:
        name = field.tag.rsplit("}", 1)[-1]
        nil = _is_nil(field)
        value = None if nil else _text(field)
        if name not in types.Status.model_fields or name == "rest_attrs":
            extra[name] = value
        elif nil:
            fields[name] = "" if name in _REQUIRED_TEXT_FIELDS else None
        elif name in _LIST_FIELDS:
            if len(field):
                fields[name] = [
                    text
                    for item in field
                    if not _is_nil(item) and (text := (_text(item) or "").strip())
                ]
            else:
                fields[name] = (value or "").split()
        elif name in _REQUIRED_TEXT_FIELDS:
            fields[name] = value or ""
        else:
            fields[name] = value

    # Derive legacy fields only when the tracker does not supply a value.
    for legacy, current in (("id", "bug_num"), ("log_modified", "last_modified")):
        if fields.get(legacy) in (None, "") and current in fields:
            fields[legacy] = fields[current]

    return types.Status(**fields, rest_attrs=json.dumps(extra))


class Client:
    def __init__(self):
        self.url = "https://debbugs.gnu.org/cgi/soap.cgi"
        self.headers = {
            "content-type": "text/xml; charset=utf-8",
            "SOAPAction": "Debbugs/SOAP",
        }

    def get_status(self, bugnumber: int) -> types.Status:
        for status in self.get_statuses([bugnumber]):
            if status.bug_num == bugnumber:
                return status
        raise BugNotFoundError("No such bug")

    def get_statuses(self, bugnumbers: list[int]) -> list[types.Status]:
        """Return available statuses in tracker response order."""
        if any(
            type(number) is not int or not 1 <= number <= _MAX_BUG_NUMBER
            for number in bugnumbers
        ):
            raise ValueError("Bug numbers must be positive 32-bit integers")
        if not bugnumbers:
            return []

        payload = _STATUS_REQUEST.render(bugnumbers=bugnumbers)
        try:
            response = requests.post(
                self.url, data=payload, headers=self.headers, timeout=_REQUEST_TIMEOUT
            )
        except requests.Timeout:
            raise DebbugsError("Debbugs request timed out") from None
        except requests.RequestException:
            raise DebbugsError("Could not reach Debbugs") from None

        if not response.ok:
            raise DebbugsError(f"Debbugs returned HTTP {response.status_code}")

        try:
            root = ET.fromstring(response.content)
        except (ET.ParseError, LookupError, ValueError):
            raise DebbugsError("Debbugs returned invalid XML") from None

        body = root.find(f"{_SOAP}Body") if root.tag == f"{_SOAP}Envelope" else None
        if body is None:
            raise DebbugsError("Debbugs returned an invalid SOAP envelope")
        if body.find(f"{_SOAP}Fault") is not None:
            raise DebbugsError("Debbugs reported a SOAP fault")
        status_response = body.find("{*}get_statusResponse")
        if status_response is None:
            raise DebbugsError("Debbugs returned an unexpected SOAP response")

        # An empty map means no matches. Malformed content is a protocol error.
        statuses = []
        try:
            for item in _map_items(status_response):
                if _is_nil(item):
                    continue
                value = item.find("{*}value")
                if value is None:
                    raise DebbugsError("Debbugs returned an invalid SOAP status item")
                if not _is_nil(value):
                    statuses.append(_decode_status(value))
        except (ValidationError, binascii.Error, ValueError):
            raise DebbugsError("Debbugs returned invalid bug status data") from None
        return statuses

    def get_status_results(self, bugnumbers: list[int]) -> list[types.Status | None]:
        """Return one result per requested number, preserving order and duplicates."""
        by_number = {status.bug_num: status for status in self.get_statuses(bugnumbers)}
        return [by_number.get(number) for number in bugnumbers]


client = Client()
