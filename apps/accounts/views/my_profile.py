from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Student
from apps.accounts.permissions import IsStudent
from apps.accounts.serializers import MyProfileSerializer, MyProfileUpdateSerializer
from apps.accounts.use_cases.update_my_profile import update_my_profile


def _profile(user):
    student = Student.objects.select_related("user", "course").get(pk=user.pk)
    return Response(MyProfileSerializer(student).data)


class MyProfileView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        return _profile(request.user)

    def patch(self, request):
        serializer = MyProfileUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        update_my_profile(actor=request.user, **serializer.validated_data)
        return _profile(request.user)
