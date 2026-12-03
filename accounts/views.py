
from django.shortcuts import get_object_or_404
from django.contrib.auth import get_user_model
from django.contrib.auth import authenticate

from rest_framework.response import Response
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError

from .serializers import UserSerializer, TeamSerializer, CustomUserSerializer
from .permissions import IsAdmin

User = get_user_model()


@api_view(["POST"])
@permission_classes([IsAdmin])
def register(request):
    is_many = isinstance(request.data, list)
    serializer = UserSerializer(data=request.data, many=is_many)

    if not serializer.is_valid():
        return Response(
            {"success": False, "error": serializer.errors},
            status=status.HTTP_400_BAD_REQUEST,
        )

    serializer.save()

    return Response({
        "success": True,
        "message": "User Registered successfully",
    })


@api_view(["POST"])
def login(request):
    email = request.data.get("email")
    password = request.data.get("password")
    user = authenticate(request, username=email, password=password)

    if user is None:
        return Response(
            {"success": False, "error": "invalid Credentials"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user.token_version += 1
    user.token_verified = True
    user.save(update_fields=["token_version", "token_verified"])

    refresh = RefreshToken.for_user(user)
    refresh["token_verified"] = user.token_verified
    refresh["token_version"] = user.token_version

    return Response(
        {
            "success": True,
            "message": "User login Successfully",
            "access token": str(refresh.access_token),
            "refresh token": str(refresh),
        },
        status=status.HTTP_202_ACCEPTED,
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def profile(request):
    serializer = UserSerializer(request.user)

    return Response(
        {
            "success": True,
            "data": serializer.data,
        },
        status=status.HTTP_200_OK,
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def logout(request):
    refresh = request.data.get("refresh")

    if not refresh:
        return Response(
            {"success": False, "message": "Refresh token required"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        token = RefreshToken(refresh)

        if str(token.get("user_id")) != str(request.user.pk):
            return Response(
                {"success": False, "message": "Invalid refresh token"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if token.get("token_version") != request.user.token_version:
            return Response(
                {"success": False, "message": "Invalid or expired token"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        token.blacklist()

        request.user.token_version += 1
        request.user.token_verified = False
        request.user.save(update_fields=["token_version", "token_verified"])

        return Response(
            {"success": True, "message": "User successfully Logout"},
            status=status.HTTP_202_ACCEPTED,
        )

    except TokenError:
        return Response(
            {"success": False, "message": "Invalid or expired token"},
            status=status.HTTP_400_BAD_REQUEST,
        )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def team_view(request):
    if request.user.role == "ADMIN":
        data_list = User.objects.all()
    else:
        data_list = User.objects.filter(team=request.user.team)

    serializer = CustomUserSerializer(data_list, many=True)

    return Response({"success": True, "data": serializer.data})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def team_detail_view(request, reference_key):
    data = get_object_or_404(User, reference=reference_key)

    if data.team != request.user.team:
        return Response(
            {"success": False, "error": "data not found"},
            status=status.HTTP_404_NOT_FOUND,
        )

    serializer = UserSerializer(data)

    return Response(
        {"success": True, "data": serializer.data},
        status=status.HTTP_200_OK,
    )
