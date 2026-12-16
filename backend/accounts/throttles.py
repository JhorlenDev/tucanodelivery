import hashlib

from rest_framework.throttling import SimpleRateThrottle


class LoginAddressThrottle(SimpleRateThrottle):
    """Teto de tentativas por endereço, para conter a varredura de várias contas."""

    scope = "login_address"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class LoginAccountThrottle(SimpleRateThrottle):
    """Teto de tentativas de um endereço contra uma mesma conta.

    A chave inclui o endereço para que ninguém consiga bloquear um funcionário
    apenas errando a senha dele a partir de outro dispositivo.
    """

    scope = "login_account"

    def get_cache_key(self, request, view):
        data = request.data if hasattr(request.data, "get") else {}
        # O serializer de login remove espaços nas pontas; a chave faz o mesmo.
        username = str(data.get("username", "")).strip()
        digest = hashlib.sha256(f"{self.get_ident(request)}|{username}".encode()).hexdigest()
        return self.cache_format % {"scope": self.scope, "ident": digest}


class PasswordThrottle(SimpleRateThrottle):
    """Impede adivinhar a senha atual a partir de uma sessão aberta."""

    scope = "password_change"

    def get_cache_key(self, request, view):
        return self.cache_format % {"scope": self.scope, "ident": request.user.pk}
