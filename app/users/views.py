from rest_framework import mixins
from rest_framework.viewsets import GenericViewSet
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.views import APIView
from rest_framework.response import Response

from rest_framework import status
from django.core.mail import send_mail
from django.contrib.auth import get_user_model
from app.users.models import PasswordResetCode
from app.users.serializers import RequestResetSerializer, VerifyCodeSerializer, SetNewPasswordSerializer

from app.users.models import User, TelegramLinkCode
from app.users.serializers import RegisterSerializers, UserProfileSerializers, TokenObtainPairSerializer

class RegisterAPI(mixins.CreateModelMixin, GenericViewSet):
    queryset = User.objects.all()
    serializer_class = RegisterSerializers

class ProfileAPI(mixins.RetrieveModelMixin, GenericViewSet):
    queryset = User.objects.all()
    serializer_class = UserProfileSerializers
    permission_classes = [IsAuthenticated,]

class TelegramLinkCodeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        obj, _ = TelegramLinkCode.objects.get_or_create(user=request.user)

        obj.code = TelegramLinkCode.generate_code()
        obj.is_user = False
        obj.save(update_fields=["code", "is_user"])

        return Response({"code": obj.code})

class CustomToken(TokenObtainPairView):
    serializer_class = TokenObtainPairSerializer


User = get_user_model()


class RequestPasswordResetView(APIView):
    def post(self, request):
        serializer = RequestResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data['email']

        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return Response({"detail": "User not found"}, status=404)

        code = PasswordResetCode.generate_code()

        PasswordResetCode.objects.create(user=user, code=code)

        send_mail(
            subject="Password reset code",
            message=f"Your verification code is: {code}",
            from_email=None,
            recipient_list=[email],
        )

        return Response({"detail": "Code sent"})


class VerifyCodeView(APIView):
    def post(self, request):
        serializer = VerifyCodeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data['email']
        code = serializer.validated_data['code']

        try:
            user = User.objects.get(email=email)
            reset_obj = PasswordResetCode.objects.filter(
                user=user,
                code=code,
                is_verified=False
            ).latest('created_at')
        except:
            return Response({"detail": "Invalid code"}, status=400)

        if reset_obj.is_expired():
            return Response({"detail": "Code expired"}, status=400)

        reset_obj.is_verified = True
        reset_obj.save()

        return Response({"detail": "Code verified"})


class SetNewPasswordView(APIView):
    def post(self, request):
        serializer = SetNewPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data['email']
        password = serializer.validated_data['password']

        try:
            user = User.objects.get(email=email)
            reset_obj = PasswordResetCode.objects.filter(
                user=user,
                is_verified=True
            ).latest('created_at')
        except:
            return Response({"detail": "Verification required"}, status=400)

        user.set_password(password)
        user.save()

        reset_obj.delete()

        return Response({"detail": "Password updated successfully"})