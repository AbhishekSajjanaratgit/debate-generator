from django.db import IntegrityError, transaction
from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import RetrieveAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from config.schema import errors

from .models import User
from .serializers import LogoutSerializer, RegisterSerializer, UserSerializer
from .services import logout


@extend_schema(tags=["Authentication"])
class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_scope = "auth"

    @extend_schema(
        summary="Create an account",
        request=RegisterSerializer,
        responses={201: UserSerializer, **errors(400, 429)},
        examples=[
            OpenApiExample(
                "New user",
                value={"email": "asha@example.com", "name": "Asha", "password": "correct-horse-9"},
                request_only=True,
            )
        ],
    )
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                user = User.objects.create_user(**serializer.validated_data)
        except IntegrityError as exc:
            message = "An account with this email already exixts."
            raise ValidationError({"email": [message]}) from exc

        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["Authentication"], summary="Log in and get tokens")
class LoginView(TokenObtainPairView):
    throttle_scope = "auth"


@extend_schema(tags=["Authentication"], summary="Swap a refresh token for new tokens")
class RefreshView(TokenRefreshView):
    throttle_scope = "auth"


@extend_schema(tags=["Authentication"])
class LogoutView(APIView):
    @extend_schema(
        summary="Log out",
        request=LogoutSerializer,
        responses={204: None, **errors(400, 401)},
    )
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        logout(request.user, serializer.validated_data["refresh"])
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(
    tags=["Authentication"],
    summary="Get your profile",
    responses={200: UserSerializer, **errors(401)},
)
class ProfileView(RetrieveAPIView):
    serializer_class = UserSerializer

    def get_object(self):
        return self.request.user
