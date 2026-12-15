"""Audit M1 : IP réelle derrière les proxys de Render, sans croire les entrées fournies par le client."""

from django.test import override_settings

from shared.infrastructure.client_ip import client_ip

PROXY = {"REMOTE_ADDR": "10.0.0.7"}


@override_settings(TRUSTED_PROXY_HOPS=0)
def test_without_proxy_remote_addr_is_used() -> None:
    assert client_ip({**PROXY, "HTTP_X_FORWARDED_FOR": "1.2.3.4"}) == "10.0.0.7"


@override_settings(TRUSTED_PROXY_HOPS=2)
def test_render_chain_gives_client_ip() -> None:
    assert client_ip({**PROXY, "HTTP_X_FORWARDED_FOR": "99.61.165.29, 104.22.17.40"}) == "99.61.165.29"


@override_settings(TRUSTED_PROXY_HOPS=2)
def test_spoofed_entries_on_the_left_are_ignored() -> None:
    meta = {**PROXY, "HTTP_X_FORWARDED_FOR": "6.6.6.6, 99.61.165.29, 104.22.17.40"}
    assert client_ip(meta) == "99.61.165.29"


@override_settings(TRUSTED_PROXY_HOPS=2)
def test_garbage_falls_back_to_remote_addr() -> None:
    assert client_ip({**PROXY, "HTTP_X_FORWARDED_FOR": "pas-une-ip, 104.22.17.40"}) == "10.0.0.7"
    assert client_ip(PROXY) == "10.0.0.7"
