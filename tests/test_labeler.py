import json
from unittest.mock import MagicMock

import labeler

class DummyResponse:
    def __init__(self, content):
        # mimic API shape used by labeler.classify_sample
        msg = MagicMock()
        msg.content = content
        choice = MagicMock(message=msg)
        self.choices = [choice]

def make_client_with_response(text):
    client = MagicMock()
    client.chat.completions.create.return_value = DummyResponse(text)
    return client

def test_extract_json_happy():
    s = 'Intro {"label":"YES","confidence":"HIGH","rules_triggered":[],"reasoning":"ok"} trailing'
    result = labeler.extract_json(s)
    assert result["label"] == "YES"
    assert result["confidence"] == "HIGH"

def test_extract_json_no_json():
    s = 'no json here'
    try:
        labeler.extract_json(s)
        assert False, "Expected ValueError"
    except ValueError:
        pass

def test_classify_sample_happy():
    template = '{{"guidelines":"{guidelines}","topic":"{topic}","text":"{text}"}}'
    client = make_client_with_response('{"label":"OK","confidence":"HIGH","rules_triggered":[],"reasoning":"fine"}')
    result = labeler.classify_sample(client, template, "guidelines", "topic", "hello")
    assert result["label"] == "OK"
    assert "raw_response" in result

def test_classify_sample_parse_error():
    template = '{{"guidelines":"{guidelines}","topic":"{topic}","text":"{text}"}}'
    client = make_client_with_response('not a json')
    res = labeler.classify_sample(client, template, "g", "t", "x", retries=0)
    assert res["label"] == "ERROR"

def test_classify_sample_parse_error_preserves_raw():
    template = '{{"guidelines":"{guidelines}","topic":"{topic}","text":"{text}"}}'
    client = make_client_with_response('not a json')
    res = labeler.classify_sample(client, template, "g", "t", "x", retries=0)
    assert res["raw_response"] == "not a json"

def test_extract_json_nested_braces():
    s = '{"label":"APPROVED","confidence":"HIGH","rules_triggered":[],"reasoning":"Use {braces} here"}'
    result = labeler.extract_json(s)
    assert result["label"] == "APPROVED"
    assert "{braces}" in result["reasoning"]

def test_sanitize_strips_control_chars():
    assert labeler.sanitize_sample_text("hello\x00world") == "helloworld"
    assert labeler.sanitize_sample_text("keep\nnewlines\ttabs") == "keep\nnewlines\ttabs"

def test_sanitize_truncates_long_text():
    long = "a" * 3000
    result = labeler.sanitize_sample_text(long)
    assert len(result) <= labeler.MAX_SAMPLE_CHARS + len(" [TRUNCATED]")
    assert result.endswith("[TRUNCATED]")

def test_extract_json_missing_required_fields():
    s = '{"label":"APPROVED"}'
    try:
        labeler.extract_json(s)
        assert False, "Expected ValueError"
    except ValueError as e:
        assert "missing fields" in str(e)