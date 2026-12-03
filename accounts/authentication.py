
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed


class CustomAuthentication(JWTAuthentication):
    def get_user(self, validated_token):
        user = super().get_user(validated_token)

        token_verified = validated_token.get("token_verified")
        token_version = validated_token.get("token_version")

        if token_verified is None or token_verified != user.token_verified:
            raise AuthenticationFailed("Access Token Revoked")

        if token_version is None or token_version != user.token_version:
            raise AuthenticationFailed("Access Token Revoked")

        return user
