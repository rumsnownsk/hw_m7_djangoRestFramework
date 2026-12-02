from rest_framework.serializers import ModelSerializer

from lms.models import Course, Lesson
from users.serializer_short import UserIdNameSerializer


class CourseShortSerializer(ModelSerializer):
    owner = UserIdNameSerializer(read_only=True)

    class Meta:
        model = Course
        fields = [
            "id",
            "title",
            # "description",
            "owner",
        ]


class LessonShortSerializer(ModelSerializer):
    class Meta:
        model = Lesson
        fields = ("id", "title", "description", "video_url")
