from rest_framework import serializers

from .models import Category, Topic


class TopicSerializer(serializers.ModelSerializer):
    class Meta:
        model = Topic
        fields = ["id", "title", "category", "origin", "created_at"]


class CustomTopicSerializer(serializers.Serializer):
    title = serializers.CharField(min_length=10, max_length=300)
    category = serializers.ChoiceField(choices=Category.choices, required=False, default="")


class SuggestionRequestSerializer(serializers.Serializer):
    category = serializers.ChoiceField(choices=Category.choices)
    count = serializers.IntegerField(min_value=3, max_value=10, default=5)


class CategorySerializer(serializers.Serializer):
    value = serializers.CharField()
    label = serializers.CharField()
