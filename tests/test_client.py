import base64
import json
from xml.etree import ElementTree as ET

import pytest
import requests

from debbugs_graphql.client import BugNotFoundError, Client, DebbugsError

SOAP = "{http://schemas.xmlsoap.org/soap/envelope/}"
SOAP_ENCODING = "{http://schemas.xmlsoap.org/soap/encoding/}"
DEBBUGS = "{urn:Debbugs/SOAP}"


def soap_body(content):
    return f'<Envelope xmlns="{SOAP[1:-1]}"><Body>{content}</Body></Envelope>'.encode()


def test_request_and_response_shapes(mock_post, soap_response, capsys):
    post = mock_post(soap_response)
    client = Client()

    first, second = client.get_statuses([7, 42, 404])
    assert [first.bug_num, second.bug_num] == [42, 7]  # Legacy tracker order.
    assert first.subject == "Example fix: café & tea"
    assert first.done == ""
    assert first.tags == ["patch", "confirmed"]
    assert first.found_versions == ["example/1.2", "example/1.3"]
    assert first.fixed_versions == []
    assert first.fixed_date == [1700000001]
    assert first.log_modified == first.last_modified
    assert first.id == first.bug_num
    assert first.owner is first.summary is None
    assert json.loads(first.rest_attrs) == {"future_field": "metadata"}
    assert second.log_modified == 1700000250
    assert second.tags is None
    assert capsys.readouterr().out == ""

    assert post.call_count == 1
    args, kwargs = post.call_args
    assert args == (client.url,)
    assert kwargs["timeout"] == 15
    assert kwargs["headers"]["SOAPAction"] == "Debbugs/SOAP"
    envelope = ET.fromstring(kwargs["data"])
    array = envelope.find(f"{SOAP}Body/{DEBBUGS}get_status/{DEBBUGS}bugs")
    assert array is not None
    assert array.get(f"{SOAP_ENCODING}arrayType") == "xsd:int[3]"
    assert [bug.text for bug in array] == ["7", "42", "404"]


@pytest.mark.parametrize("prefix", ["xsd:", "xs:", ""])
def test_base64_values_are_decoded(prefix, mock_post, soap_response):
    def encoded(name, value):
        text = base64.b64encode(value).decode()
        return f'<{name} xsi:type="{prefix}base64Binary">{text}</{name}>'

    content = soap_response.decode()
    for plain, replacement in (
        (
            "<d:originator>Example Reporter</d:originator>",
            encoded("d:originator", "Zoë <zoe@example.test>".encode()),
        ),
        ('<d:owner xsi:nil="true" />', encoded("d:owner", b"caf\xe9")),
        (
            "<d:tags>patch  confirmed</d:tags>",
            encoded("d:tags", "patch café".encode()),
        ),
        ("<t:item>example/1.2</t:item>", encoded("t:item", "é/1.2".encode())),
        (
            "<t:future_field>metadata</t:future_field>",
            encoded("t:future_field", "métadata".encode()),
        ),
    ):
        assert plain in content
        content = content.replace(plain, replacement)
    mock_post(content.encode())

    status = Client().get_status(42)
    assert status.originator == "Zoë <zoe@example.test>"
    assert status.owner == "caf\N{REPLACEMENT CHARACTER}"
    assert status.tags == ["patch", "café"]
    assert status.found_versions == ["é/1.2", "example/1.3"]
    assert json.loads(status.rest_attrs) == {"future_field": "métadata"}


def with_base64_subject(content, text):
    plain = "<d:subject>Example fix: café &amp; tea</d:subject>"
    document = content.decode()
    assert plain in document
    encoded = f'<d:subject xsi:type="xsd:base64Binary">{text}</d:subject>'
    return document.replace(plain, encoded).encode()


def test_valid_base64_subject_is_decoded(mock_post, soap_response):
    mock_post(with_base64_subject(soap_response, "T0s="))
    assert Client().get_status(42).subject == "OK"


@pytest.mark.parametrize("text", ["A", "café", "!@#$"])
def test_invalid_base64_in_a_complete_status_is_an_error(
    text, mock_post, soap_response
):
    mock_post(with_base64_subject(soap_response, text))
    with pytest.raises(DebbugsError) as raised:
        Client().get_statuses([42])
    assert str(raised.value) == "Debbugs returned invalid bug status data"


@pytest.mark.parametrize(
    "content",
    [
        "private error detail",
        "<junk>private error detail</junk>",
        '<item xsi:nil="true" />private error detail',
        '<item xsi:nil="true" /><junk />',
    ],
)
def test_malformed_status_map_is_not_reported_as_missing_bugs(content, mock_post):
    mock_post(
        soap_body(
            '<get_statusResponse xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f"<return>{content}</return></get_statusResponse>"
        )
    )
    with pytest.raises(DebbugsError) as raised:
        Client().get_status_results([42])
    assert str(raised.value) == "Debbugs returned an invalid SOAP status map"


def test_single_status_selects_requested_number(mock_post, soap_response):
    mock_post(soap_response)
    client = Client()
    assert client.get_status(7).bug_num == 7
    with pytest.raises(BugNotFoundError, match="^No such bug$"):
        client.get_status(404)


def test_status_results_match_positions_in_one_request(mock_post, soap_response):
    post = mock_post(soap_response)
    numbers = [7, 404, 42, 7]
    results = Client().get_status_results(numbers)
    assert [item.bug_num if item else None for item in results] == [7, None, 42, 7]
    assert post.call_count == 1


def test_empty_input_does_not_call_tracker(mock_post):
    post = mock_post()
    assert Client().get_statuses([]) == []
    assert Client().get_status_results([]) == []
    post.assert_not_called()


def test_empty_upstream_result_is_not_a_protocol_error(mock_post):
    mock_post(soap_body("<get_statusResponse><return /></get_statusResponse>"))
    client = Client()
    assert client.get_statuses([42]) == []
    assert client.get_status_results([42]) == [None]
    with pytest.raises(BugNotFoundError, match="No such bug"):
        client.get_status(42)


@pytest.mark.parametrize("number", [0, -1, True, 1.5, "42", 2**31])
def test_invalid_bug_numbers_do_not_call_tracker(number, mock_post):
    post = mock_post()
    with pytest.raises(ValueError, match="positive 32-bit integers"):
        Client().get_statuses([number])
    post.assert_not_called()


@pytest.mark.parametrize(
    ("content", "code", "message"),
    [
        (b"private error detail", 503, "Debbugs returned HTTP 503"),
        (b"<not-closed>", 200, "Debbugs returned invalid XML"),
        (
            b'<?xml version="1.0" encoding="unknown-encoding"?><root />',
            200,
            "Debbugs returned invalid XML",
        ),
        (
            b'<?xml version="1.0" encoding="shift_jis"?><root />',
            200,
            "Debbugs returned invalid XML",
        ),
        (
            soap_body(
                "<get_statusResponse><return><item><key>42</key></item></return>"
                "</get_statusResponse>"
            ),
            200,
            "Debbugs returned an invalid SOAP status item",
        ),
        (b"<unrelated />", 200, "Debbugs returned an invalid SOAP envelope"),
        (
            soap_body("<unrelated/>"),
            200,
            "Debbugs returned an unexpected SOAP response",
        ),
        (
            soap_body("<Fault><faultstring>private error detail</faultstring></Fault>"),
            200,
            "Debbugs reported a SOAP fault",
        ),
        (
            soap_body(
                "<get_statusResponse><return><item><value><subject>private error detail"
                "</subject></value></item></return></get_statusResponse>"
            ),
            200,
            "Debbugs returned invalid bug status data",
        ),
    ],
)
def test_response_errors_are_specific_without_raw_details(
    content, code, message, mock_post
):
    mock_post(content, code=code)
    with pytest.raises(DebbugsError) as raised:
        Client().get_statuses([42])
    assert str(raised.value) == message


@pytest.mark.parametrize(
    ("exception", "message"),
    [
        (requests.Timeout("private error detail"), "Debbugs request timed out"),
        (requests.ConnectionError("private error detail"), "Could not reach Debbugs"),
    ],
)
def test_transport_errors_are_specific_without_raw_details(
    exception, message, mock_post
):
    mock_post(exception=exception)
    with pytest.raises(DebbugsError) as raised:
        Client().get_statuses([42])
    assert str(raised.value) == message
