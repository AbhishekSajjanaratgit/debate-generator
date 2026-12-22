from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from config.schema import errors

from .models import Category, Origin
from .serializers import (
    CategorySerializer,
    CustomTopicSerializer,
    SuggestionRequestSerializer,
    TopicSerializer,
)
from .services import create_suggestions, save_topic


@extend_schema(tags=["Topics"])
class CategoryListView(APIView):
    @extend_schema(
        summary="List topic categories",
        responses={200: CategorySerializer(many=True), **errors(401)},
    )
    def get(self, request):
        return Response([{"value": value, "label": label} for value, label in Category.choices])


@extend_schema(tags=["Topics"])
class SuggestionView(APIView):
    throttle_scope = "topic_suggestions"

    @extend_schema(
        summary="Suggest topics with AI",
        request=SuggestionRequestSerializer,
        responses={201: TopicSerializer(many=True), **errors(400, 401, 429, 502, 503)},
        examples=[
            OpenApiExample(
                "Education", value={"category": "EDUCATION", "count": 5}, request_only=True
            )
        ],
    )
    def post(self, request):
        serializer = SuggestionRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        topics = create_suggestions(request.user, **serializer.validated_data)
        return Response(TopicSerializer(topics, many=True).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["Topics"])
class CustomTopicView(APIView):
    @extend_schema(
        summary="Save your own topic",
        description="Returns 200 with the existing topic if you already saved this title.",
        request=CustomTopicSerializer,
        responses={200: TopicSerializer, 201: TopicSerializer, **errors(400, 401)},
        examples=[
            OpenApiExample(
                "Homework",
                value={"title": "Homework should be banned", "category": "EDUCATION"},
                request_only=True,
            )
        ],
    )
    def post(self, request):
        serializer = CustomTopicSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        topic, created = save_topic(request.user, origin=Origin.CUSTOM, **serializer.validated_data)
        code = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(TopicSerializer(topic).data, status=code)
