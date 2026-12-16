import io
import json
import socket
import ssl
from urllib.error import URLError
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from vocab_desk.translator import translate, TranslationError


@patch("vocab_desk.translator.urlopen")
class TranslatorTests(unittest.TestCase):
    def test_success(self, request):
        data = {"responseStatus": 200, "responseData": {"translatedText": " 你&amp;我 "}}
        request.return_value = io.BytesIO(json.dumps(data).encode())
        self.assertEqual(translate(" tú & yo ", "es"), "你&我")
        url = request.call_args.args[0].full_url
        self.assertIn("langpair=es%7Czh-CN", url)
        self.assertEqual(parse_qs(urlsplit(url).query), {"q": ["tú & yo"], "langpair": ["es|zh-CN"]})
        self.assertEqual(request.call_args.kwargs, {"timeout": 12})

    def test_errors(self, request):
        for response in [b"?", b"null", b'{"responseStatus":429}',
                         b'{"responseStatus":403}', b'{"responseStatus":200,"responseData":null}',
                         b'{"responseStatus":200,"responseData":{"translatedText":" &nbsp; "}}']:
            with self.subTest(response=response), self.assertRaises(TranslationError):
                request.return_value = io.BytesIO(response)
                translate("hola", "es")

    def test_timeout(self, request):
        request.side_effect = TimeoutError
        with self.assertRaisesRegex(TranslationError, "超时"):
            translate("desk", "en")
        request.assert_called_once()

    def test_connection_errors(self, request):
        for reason, message in [(FileNotFoundError(), "组件缺失"),
                                (TimeoutError(), "超时"), (socket.gaierror(), "域名"),
                                (ssl.SSLCertVerificationError(), "证书")]:
            with self.subTest(message=message), self.assertRaisesRegex(TranslationError, message):
                request.side_effect = URLError(reason)
                translate("revolt", "en")

    def test_proxy_unavailable(self, request):
        request.side_effect = URLError(ConnectionRefusedError())
        with patch("vocab_desk.translator.getproxies", return_value={"https": "http://localhost"}), \
             patch("vocab_desk.translator.proxy_bypass", return_value=False), \
             self.assertRaisesRegex(TranslationError, "代理"):
            translate("revolt", "en")
        request.assert_called_once()

    def test_byte_limit(self, request):
        with self.assertRaisesRegex(TranslationError, "500"):
            translate("字" * 167, "ja")
        request.assert_not_called()
